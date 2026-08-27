#!/usr/bin/env python3
"""
R036 (repaired) and R039-R041: is the canopy-mortality association a LAND QUALITY confound?

R035-R038 refuted the infrastructure-proximity story but turned up something sharper: the
positive cover effect lives entirely in paddocks FAR from the operational core (RR 1.34) and is
absent -- if anything protective -- in paddocks adjacent to it (RR 0.94). The natural reading is
that distance is a marker for country that was never cleared or improved: rough, timbered back
paddocks that are both more treed and harder on stock, versus improved near country where trees
are deliberately planted shelter.

`CROP_TYPE` tests that directly. It is farmer-entered and, in this cohort, separates unimproved
native pasture from sown species by name. The classifier below is deliberately CONSERVATIVE:
anything ambiguous ("perennial grasses", "pasture 2", numeric codes) goes to `unknown` rather
than being guessed into a class, the same philosophy the crop-type work in this repo already uses.
"""
import json
import re
from pathlib import Path
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

sys.path.insert(0, str(Path(__file__).parent))
from run_mortality_models import COV, fit

DATA = Path("output/experiment/data")

UNIMPROVED = r"natural grass|native grass|naturali[sz]ed|native pasture|bush|timber|scrub|unimproved"
IMPROVED = (r"ryegrass|rye\b|phalaris|clover|lucerne|cocksfoot|fescue|brome|chicory|plantain|"
            r"oats|wheat|barley|canola|millet|sorghum|improved|sown|tall wheat|prairie|"
            r"cereal|vetch|medic|serradella|kikuyu|paspalum|couch")


def classify(s):
    t = str(s).lower().strip()
    if t in ("nan", "", "none"):
        return "unknown"
    if re.search(UNIMPROVED, t):
        return "unimproved"
    if re.search(IMPROVED, t):
        return "improved"
    return "unknown"


def term(model, name):
    b, se = model.params[name], model.bse[name]
    return {"RR": float(np.exp(b)), "lo": float(np.exp(b - 1.96 * se)),
            "hi": float(np.exp(b + 1.96 * se)), "p": float(model.pvalues[name])}


def main():
    g = gpd.read_file(DATA / "features.gpkg", layer="paddocks")
    dist = pd.read_csv(DATA / "infrastructure_distance.csv")[
        ["PADDOCK_ID", "dist_infra_m", "dist_core_m"]]
    g = g.merge(dist, on="PADDOCK_ID", how="left")
    g["log_dist_infra"] = np.log1p(g["dist_infra_m"])
    g["pasture"] = g["CROP_TYPE"].map(classify)
    out = {}

    A = g[g["in_analysis"]].copy()
    out["pasture_class_counts"] = {k: int(v) for k, v in A["pasture"].value_counts().items()}

    # ---- R036 (repaired): mortality vs distance to infrastructure.
    # run_mortality_models.fit() only reports the cover term, so this is refitted here directly.
    Ad = A[A["dist_infra_m"].notna()].copy()
    Ad["_off"] = np.log(Ad["animal_days"].clip(lower=1))
    keep = Ad.groupby("property")["deaths_head"].transform("sum") > 0
    Ad = Ad[keep]
    p0 = smf.glm("deaths_head ~ log_dist_infra + log_area + C(species) + C(property)", data=Ad,
                 family=sm.families.Poisson(), offset=Ad["_off"]).fit()
    from run_mortality_models import estimate_alpha
    al = estimate_alpha(Ad["deaths_head"].values, p0.fittedvalues.values)
    m36 = smf.glm("deaths_head ~ log_dist_infra + log_area + C(species) + C(property)", data=Ad,
                  family=sm.families.NegativeBinomial(alpha=al), offset=Ad["_off"]).fit(
                  cov_type="cluster", cov_kwds={"groups": Ad["property"]})
    out["R036_mortality_vs_distance"] = {
        **term(m36, "log_dist_infra"), "n": int(m36.nobs),
        "interpretation": "RR per e-fold increase in distance to nearest yard/laneway/pen"}

    # ---- R039: is unimproved country more treed?
    K = A[A["pasture"] != "unknown"].copy()
    K["cover_pp"] = K["cover"] * 100
    K["unimproved"] = (K["pasture"] == "unimproved").astype(int)
    m39 = smf.ols("cover_pp ~ unimproved + log_area + C(property)", data=K).fit(
        cov_type="cluster", cov_kwds={"groups": K["property"]})
    out["R039_cover_by_pasture"] = {
        "extra_cover_pp_if_unimproved": float(m39.params["unimproved"]),
        "ci": [float(m39.conf_int().loc["unimproved", 0]), float(m39.conf_int().loc["unimproved", 1])],
        "p": float(m39.pvalues["unimproved"]), "n": int(m39.nobs),
        "median_cover_pp_unimproved": float(K.loc[K.unimproved == 1, "cover_pp"].median()),
        "median_cover_pp_improved": float(K.loc[K.unimproved == 0, "cover_pp"].median())}

    # ---- R040: does pasture class absorb the cover effect?
    rows = []
    for lab, rhs, d in [
        ("baseline (known-pasture subsample)", f"{COV} + log_area + C(species)", K),
        ("+ pasture improvement class", f"{COV} + log_area + C(species) + C(pasture)", K),
        ("+ pasture class + distance", f"{COV} + log_area + C(species) + C(pasture) + log_dist_infra",
         K[K.dist_infra_m.notna()]),
    ]:
        r = fit(d, rhs, family="nb", label=lab)
        if r:
            rows.append({"spec": lab, "n": r[0]["n"], "RR": r[0]["RR"], "lo": r[0]["RR_lo"],
                         "hi": r[0]["RR_hi"], "p": r[0]["p"]})
    out["R040_absorption"] = rows

    # ---- R041: cover effect within each pasture class
    strat = []
    for cls in ("unimproved", "improved"):
        sub = A[A["pasture"] == cls]
        r = fit(sub, f"{COV} + log_area + C(species)", family="nb", label=cls)
        if r:
            strat.append({"pasture": cls, "n": r[0]["n"], "n_properties": r[0]["n_groups"],
                          "RR": r[0]["RR"], "lo": r[0]["RR_lo"], "hi": r[0]["RR_hi"],
                          "p": r[0]["p"]})
    out["R041_stratified_by_pasture"] = strat

    # joint: pasture class AND distance stratum together, to see which one carries it
    if len(A[A.dist_infra_m.notna()]):
        Aj = A[A.dist_infra_m.notna()].copy()
        Aj["far"] = (Aj["dist_infra_m"] > Aj["dist_infra_m"].median()).astype(int)
        joint = []
        for cls in ("unimproved", "improved"):
            for far in (0, 1):
                sub = Aj[(Aj["pasture"] == cls) & (Aj["far"] == far)]
                r = fit(sub, f"{COV} + log_area", family="nb", label="")
                if r:
                    joint.append({"pasture": cls, "far_from_infrastructure": bool(far),
                                  "n": r[0]["n"], "RR": r[0]["RR"], "lo": r[0]["RR_lo"],
                                  "hi": r[0]["RR_hi"], "p": r[0]["p"]})
        out["R041b_joint_strata"] = joint

    g[["PADDOCK_ID", "pasture", "CROP_TYPE"]].to_csv(DATA / "pasture_class.csv", index=False)
    (DATA / "confound_test_landquality.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
