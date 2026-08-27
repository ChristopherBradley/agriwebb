#!/usr/bin/env python3
"""
R051-R056: replace the two biggest assumptions in Stage 1 with real data.

Both were forced by files that were missing from gadi and have now been pulled:

  R051-R052  TRUE FARM IDENTITY. Every Stage 1 fixed-effect model grouped paddocks by DBSCAN
             clusters because `farm_id` was null for the 4,685 paddocks with no deaths. The
             clusters validated well (homogeneity 0.945) but were still a proxy.
             `PADDOCK_SOURCE.BETA_PADDOCKS` carries FARM_ID for every paddock. If the headline
             rate ratio moves under true farm FE, the Stage 1 result was partly an artefact of
             the proxy; if it does not, the proxy is vindicated.

  R053-R056  TERRAIN. Stage 2 killed the infrastructure and land-quality explanations and left
             within-paddock terrain as the last named candidate -- trees marking gullies, ridges
             and rough country where stock are cast, bogged or lost. It said this would need a
             DEM. `PADDOCK_SOURCE.BETA_PADDOCK_TERRAIN` already publishes zonal terrain per
             paddock: mean slope, steep fraction, relief, elevation, heat-load index, and a
             convergence measure. This is the test Stage 2 asked for.

The prediction if terrain is the confounder: cover rises with slope/relief, mortality rises with
slope/relief, and adding terrain shrinks the cover coefficient toward 1.
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

sys.path.insert(0, str(Path(__file__).parent))
from run_mortality_models import COV, fit, estimate_alpha

RAW = Path("/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb")
DATA = Path("output/experiment/data")
TERRAIN = ["ZS_SLOPE_MEAN", "ZS_STEEP_FRAC", "ZS_RELIEF", "ZS_ELEV_MEAN", "ZS_HLI", "ZS_CONCENTR"]


def main():
    out = {}
    g = gpd.read_file(DATA / "features.gpkg", layer="paddocks")

    # ---- true farm id (joins on the encrypted paddock id, 6792/6792)
    bp = pd.read_csv(RAW / "beta_paddocks_2026-08-26.csv",
                     usecols=["ENCRYPTED_PADDOCK_ID", "ENCRYPTED_FARM_ID"])
    bp = bp.dropna(subset=["ENCRYPTED_PADDOCK_ID"]).drop_duplicates("ENCRYPTED_PADDOCK_ID")
    g = g.merge(bp.rename(columns={"ENCRYPTED_PADDOCK_ID": "PADDOCK_ID",
                                   "ENCRYPTED_FARM_ID": "true_farm"}), on="PADDOCK_ID", how="left")
    out["true_farm_coverage"] = float(g["true_farm"].notna().mean())
    out["n_true_farms"] = int(g["true_farm"].nunique())

    # ---- terrain (joins on the RAW uuid, not the encrypted id)
    t = pd.read_csv(RAW / "beta_paddock_terrain_2026-08-26.csv")
    t = t.dropna(subset=["PADDOCK_ID"]).drop_duplicates("PADDOCK_ID")
    g = g.merge(t[["PADDOCK_ID"] + TERRAIN].rename(columns={"PADDOCK_ID": "PADDOCK_UUID"}),
                on="PADDOCK_UUID", how="left")
    out["terrain_coverage"] = float(g[TERRAIN[0]].notna().mean())

    A = g[g["in_analysis"]].copy()
    A["log_relief"] = np.log1p(A["ZS_RELIEF"])
    A["log_slope"] = np.log1p(A["ZS_SLOPE_MEAN"])
    out["analysis_n"] = int(len(A))
    out["analysis_n_with_terrain"] = int(A[TERRAIN[0]].notna().sum())

    # ---- R051/R052: does the headline survive TRUE farm fixed effects?
    rows = []
    for lab, grp in [("DBSCAN property cluster 3 km (Stage 1)", "property"),
                     ("TRUE farm id", "true_farm")]:
        d = A[A[grp].notna()]
        r = fit(d, f"{COV} + log_area + C(species)", family="nb", group=grp, label=lab)
        if r:
            rows.append({"grouping": lab, "n": r[0]["n"], "n_groups": r[0]["n_groups"],
                         "RR": r[0]["RR"], "lo": r[0]["RR_lo"], "hi": r[0]["RR_hi"],
                         "p": r[0]["p"]})
    out["R051_true_farm_fe"] = rows

    # agreement between the proxy and the truth, now measurable on the WHOLE frame
    from sklearn.metrics import adjusted_rand_score, completeness_score, homogeneity_score
    k = g[g["true_farm"].notna()]
    out["R052_cluster_vs_true_farm_allpaddocks"] = {
        "n": int(len(k)),
        "ARI": float(adjusted_rand_score(k["true_farm"], k["property"])),
        "homogeneity": float(homogeneity_score(k["true_farm"], k["property"])),
        "completeness": float(completeness_score(k["true_farm"], k["property"]))}

    # ---- R053: is cover higher on rough country?
    T = A[A[TERRAIN[0]].notna()].copy()
    T["cover_pp"] = T["cover"] * 100
    m = smf.ols("cover_pp ~ log_slope + log_relief + ZS_HLI + log_area + C(true_farm)",
                data=T[T.true_farm.notna()]).fit(
        cov_type="cluster", cov_kwds={"groups": T[T.true_farm.notna()]["true_farm"]})
    out["R053_cover_vs_terrain"] = {
        v: {"beta_pp": float(m.params[v]), "p": float(m.pvalues[v])}
        for v in ("log_slope", "log_relief", "ZS_HLI") if v in m.params.index}
    out["R053_n"] = int(m.nobs)

    # ---- R054: is mortality higher on rough country?
    d = T[T.true_farm.notna()].copy()
    d["_off"] = np.log(d["animal_days"].clip(lower=1))
    d = d[d.groupby("true_farm")["deaths_head"].transform("sum") > 0]
    f = "deaths_head ~ log_slope + log_relief + ZS_HLI + log_area + C(species) + C(true_farm)"
    p0 = smf.glm(f, data=d, family=sm.families.Poisson(), offset=d["_off"]).fit()
    al = estimate_alpha(d["deaths_head"].values, p0.fittedvalues.values)
    m54 = smf.glm(f, data=d, family=sm.families.NegativeBinomial(alpha=al),
                  offset=d["_off"]).fit(cov_type="cluster", cov_kwds={"groups": d["true_farm"]})
    out["R054_mortality_vs_terrain"] = {
        v: {"RR": float(np.exp(m54.params[v])),
            "lo": float(np.exp(m54.params[v] - 1.96 * m54.bse[v])),
            "hi": float(np.exp(m54.params[v] + 1.96 * m54.bse[v])),
            "p": float(m54.pvalues[v])}
        for v in ("log_slope", "log_relief", "ZS_HLI") if v in m54.params.index}

    # ---- R055: does terrain absorb the cover effect?
    rows = []
    for lab, rhs in [
        ("baseline (terrain subsample, true farm FE)", f"{COV} + log_area + C(species)"),
        ("+ mean slope", f"{COV} + log_area + C(species) + log_slope"),
        ("+ slope + relief", f"{COV} + log_area + C(species) + log_slope + log_relief"),
        ("+ slope + relief + steep frac + HLI + convergence",
         f"{COV} + log_area + C(species) + log_slope + log_relief + ZS_STEEP_FRAC + ZS_HLI + ZS_CONCENTR"),
    ]:
        r = fit(T[T.true_farm.notna()], rhs, family="nb", group="true_farm", label=lab)
        if r:
            rows.append({"spec": lab, "n": r[0]["n"], "RR": r[0]["RR"], "lo": r[0]["RR_lo"],
                         "hi": r[0]["RR_hi"], "p": r[0]["p"]})
    out["R055_terrain_absorption"] = rows

    # ---- R056: cover effect within flat vs steep paddocks
    med = T["ZS_SLOPE_MEAN"].median()
    strat = []
    for lab, sub in (("flat (slope <= median)", T[T.ZS_SLOPE_MEAN <= med]),
                     ("steep (slope > median)", T[T.ZS_SLOPE_MEAN > med])):
        r = fit(sub[sub.true_farm.notna()], f"{COV} + log_area + C(species)", family="nb",
                group="true_farm", label=lab)
        if r:
            strat.append({"stratum": lab, "median_slope_deg": float(sub.ZS_SLOPE_MEAN.median()),
                          "n": r[0]["n"], "RR": r[0]["RR"], "lo": r[0]["RR_lo"],
                          "hi": r[0]["RR_hi"], "p": r[0]["p"]})
    out["R056_slope_strata"] = strat

    g.drop(columns="geometry").to_parquet(DATA / "analysis_table_v2.parquet", index=False)
    (DATA / "terrain_truefarm_results.json").write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
