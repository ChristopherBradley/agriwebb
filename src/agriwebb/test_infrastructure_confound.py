#!/usr/bin/env python3
"""
R035-R038: is the canopy-mortality association infrastructure proximity in disguise?

THE HYPOTHESIS UNDER TEST. EXPERIMENT_RESULT.md section 7 names one candidate for what the
negative control exposed: yards, laneways and homestead paddocks are BOTH more treed (windbreaks,
garden remnants, shelter planted where people live) AND where sick or at-risk stock get moved and
where deaths are most reliably noticed. If that is the confounder, three things must hold:

  R035  canopy cover falls with distance from infrastructure          (the trees leg)
  R036  mortality rate falls with distance from infrastructure        (the deaths leg)
  R037  adding distance to the primary model shrinks the cover effect (the confounding itself)
  R038  the cover effect is weaker in paddocks far from infrastructure than near it

Distance is measured to the nearest NON-GRAZING paddock on the same property -- yards, feedlots,
pens, laneways. That is the best available proxy for the operational core of a farm: it is where
stock are handled, and in this dataset it is drawn by the farmer rather than inferred.

A confound test can fail in a way that MATTERS: if distance does not absorb the effect, this
particular story is wrong and the confounder is something else. Both outcomes are reported.
"""
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

import sys
sys.path.insert(0, str(Path(__file__).parent))
from run_mortality_models import COV, estimate_alpha, fit, MODEL_COLS

DATA = Path("output/experiment/data")
EQUAL_AREA = "EPSG:3577"
INFRA = ["Yard", "Feedlot", "Pen", "Laneway"]


def main():
    g = gpd.read_file(DATA / "features.gpkg", layer="paddocks").to_crs(EQUAL_AREA)
    out = {}

    # ---- distance to the nearest infrastructure paddock ON THE SAME PROPERTY.
    # Cross-property distance would be meaningless -- another farm's yards are not where these
    # animals get handled.
    infra = g[g["PASTURE_STATE"].isin(INFRA)].copy()
    out["infrastructure_paddocks"] = int(len(infra))
    out["properties_with_infrastructure"] = int(infra["property"].nunique())
    out["properties_total"] = int(g["property"].nunique())

    g["dist_infra_m"] = np.nan
    for prop, sub in g.groupby("property"):
        inf = infra[infra["property"] == prop]
        if len(inf) == 0:
            continue
        union = inf.geometry.union_all()
        g.loc[sub.index, "dist_infra_m"] = sub.geometry.distance(union).values

    # Distance to the property's own centroid -- a second, independent proxy for "operational core"
    # that does not depend on a yard having been drawn.
    cent = g.dissolve("property").geometry.centroid
    g["dist_core_m"] = [row.geometry.distance(cent.loc[row.property]) for row in g.itertuples()]

    g["log_dist_infra"] = np.log1p(g["dist_infra_m"])
    g["log_dist_core"] = np.log1p(g["dist_core_m"])

    A = g[g["in_analysis"] & g["dist_infra_m"].notna()].copy()
    out["analysis_n_with_distance"] = int(len(A))
    out["analysis_n_without_distance"] = int((g["in_analysis"] & g["dist_infra_m"].isna()).sum())
    out["dist_infra_m_quantiles"] = {q: float(A["dist_infra_m"].quantile(q))
                                     for q in (0.1, 0.25, 0.5, 0.75, 0.9)}

    # ---- R035: does canopy cover fall with distance from infrastructure?
    # OLS with property FE and cluster-robust SE; cover in percentage points.
    A["cover_pp"] = A["cover"] * 100
    m35 = smf.ols("cover_pp ~ log_dist_infra + log_area + C(property)", data=A).fit(
        cov_type="cluster", cov_kwds={"groups": A["property"]})
    out["R035_cover_vs_distance"] = {
        "beta_pp_per_log_m": float(m35.params["log_dist_infra"]),
        "ci": [float(m35.conf_int().loc["log_dist_infra", 0]),
               float(m35.conf_int().loc["log_dist_infra", 1])],
        "p": float(m35.pvalues["log_dist_infra"]), "n": int(m35.nobs),
        "interpretation": "negative beta = paddocks further from yards are LESS treed (supports the story)",
    }
    m35c = smf.ols("cover_pp ~ log_dist_core + log_area + C(property)", data=A).fit(
        cov_type="cluster", cov_kwds={"groups": A["property"]})
    out["R035b_cover_vs_core_distance"] = {
        "beta_pp_per_log_m": float(m35c.params["log_dist_core"]),
        "p": float(m35c.pvalues["log_dist_core"]), "n": int(m35c.nobs)}

    # ---- R036: does mortality fall with distance from infrastructure?
    r36 = fit(A, "log_dist_infra + log_area + C(species)", family="nb", label="R036")
    if r36:
        m = r36[1]
        out["R036_mortality_vs_distance"] = {
            "RR_per_e_fold_distance": float(np.exp(m.params["log_dist_infra"])),
            "ci": [float(np.exp(m.params["log_dist_infra"] - 1.96 * m.bse["log_dist_infra"])),
                   float(np.exp(m.params["log_dist_infra"] + 1.96 * m.bse["log_dist_infra"]))],
            "p": float(m.pvalues["log_dist_infra"]), "n": int(m.nobs),
            "interpretation": "RR < 1 = fewer deaths further from yards (supports the story)"}

    # ---- R037: does distance absorb the cover effect?
    rows = []
    for lab, rhs in [
        ("baseline (= R005 spec, distance subsample)", f"{COV} + log_area + C(species)"),
        ("+ log distance to infrastructure", f"{COV} + log_area + C(species) + log_dist_infra"),
        ("+ log distance to property core", f"{COV} + log_area + C(species) + log_dist_core"),
        ("+ both distances", f"{COV} + log_area + C(species) + log_dist_infra + log_dist_core"),
    ]:
        r = fit(A, rhs, family="nb", label=lab)
        if r:
            rows.append({"spec": lab, "n": r[0]["n"], "RR": r[0]["RR"],
                         "lo": r[0]["RR_lo"], "hi": r[0]["RR_hi"], "p": r[0]["p"]})
    out["R037_absorption"] = rows

    # ---- R038: is the cover effect weaker far from infrastructure?
    med = A["dist_infra_m"].median()
    strat = []
    for lab, sub in (("near (<= median distance)", A[A.dist_infra_m <= med]),
                     ("far (> median distance)", A[A.dist_infra_m > med])):
        r = fit(sub, f"{COV} + log_area + C(species)", family="nb", label=lab)
        if r:
            strat.append({"stratum": lab, "median_dist_m": float(sub.dist_infra_m.median()),
                          "n": r[0]["n"], "RR": r[0]["RR"], "lo": r[0]["RR_lo"],
                          "hi": r[0]["RR_hi"], "p": r[0]["p"]})
    out["R038_stratified"] = strat

    # formal interaction
    A["far"] = (A["dist_infra_m"] > med).astype(int)
    ri = fit(A, f"{COV} * far + log_area + C(species)", family="nb", label="interaction")
    if ri:
        m = ri[1]
        k = [c for c in m.params.index if ":" in c and COV in c]
        if k:
            out["R038_interaction"] = {"term": k[0], "coef": float(m.params[k[0]]),
                                       "p": float(m.pvalues[k[0]]),
                                       "RR_ratio_far_vs_near": float(np.exp(m.params[k[0]]))}

    A_out = A[["PADDOCK_ID", "dist_infra_m", "dist_core_m", "cover", "deaths_head",
               "animal_days", "property"]]
    A_out.to_csv(DATA / "infrastructure_distance.csv", index=False)
    (DATA / "confound_test.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
