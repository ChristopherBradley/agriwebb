#!/usr/bin/env python3
"""
R057-R060: re-run B6 now that the entry lag is measurable.

WHAT CHANGED. The re-pull established that `OBSERVATION_DATE` is a DISCOVERY date, not an entry
date (`CREATION_DATE` is the entry date and differs in 100% of records). So B6's outcome is not
office habits, as Stage 2 concluded -- it is the day the farmer FOUND the animal. The remaining
bias is the unknown delay between death and discovery, and the concern is that this delay grows
with canopy cover: a carcass under trees takes longer to find.

Two things are now testable that were not before:

  R057  Does the entry lag itself vary with canopy cover? A direct probe of whether treed
        paddocks are handled differently at all.
  R058-R060  Re-run the case-crossover restricted to PROMPTLY ENTERED records (lag <= 2 days).
        These are deaths the farmer was on top of -- actively managing, checking often -- so the
        discovery delay should be shortest and any true weather signal least attenuated. If the
        wrong-signed `chill x cover` interaction is a discovery-delay artefact, it should shrink
        toward 1 here. If it does not, the artefact story is wrong too.

Note what this cannot do: there is no true death date anywhere in the schema, so no specification
recovers one. This narrows the bias; it does not remove it.
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.discrete.conditional_models import ConditionalLogit

RAW = Path("/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb")
DATA = Path("output/experiment/data")
ATTR = ("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb/"
        "deaths_attributed_mob_2026-08-26_SENSITIVE.csv")
PROMPT_DAYS = 2


def clogit(df, terms):
    X = df[terms].astype(float)
    m = ConditionalLogit(df["case"].values, X, groups=df["stratum"].values)
    res = m.fit(disp=0)
    try:
        res = m.fit(disp=0, cov_type="cluster", cov_kwds={"groups": df["paddock_code"].values})
    except Exception:
        pass
    pr = np.asarray(res.params, float); se = np.asarray(res.bse, float)
    pv = np.asarray(res.pvalues, float)
    return {t: {"OR": float(np.exp(pr[i])), "lo": float(np.exp(pr[i] - 1.96 * se[i])),
                "hi": float(np.exp(pr[i] + 1.96 * se[i])), "p": float(pv[i])}
            for i, t in enumerate(terms)}


def main():
    out = {}
    # new date columns, joined onto the existing paddock attribution by RECORD_ID
    nd = pd.read_csv(RAW / "death_records_mob_alldates_2026-08-26.csv",
                     usecols=["RECORD_ID", "OBSERVATION_DATE", "CREATION_DATE"],
                     parse_dates=["OBSERVATION_DATE", "CREATION_DATE"])
    # DEATH_RECORD_MOB fans out ~2.1x in the view: 1,029,275 rows for 484,256 distinct
    # RECORD_IDs, exact duplicates (same observation and creation timestamps). Deduplicate before
    # any join, or every downstream merge multiplies. The already-attributed CSV was deduplicated
    # upstream, so Stage 1/2 results are unaffected -- but LIVESTOCK_DEATHS.md's headline
    # "32,976 mob records / 207,555 head" is inflated ~2x by this and should be corrected.
    nd = nd.drop_duplicates("RECORD_ID")
    nd["lag_days"] = (nd["CREATION_DATE"] - nd["OBSERVATION_DATE"]).dt.total_seconds() / 86400
    att = pd.read_csv(ATTR, usecols=["RECORD_ID", "PADDOCK_ID", "HEAD_COUNT", "D"],
                      parse_dates=["D"])
    att = att.merge(nd[["RECORD_ID", "lag_days"]], on="RECORD_ID", how="left")
    out["attributed_records"] = int(len(att))
    out["with_lag"] = int(att["lag_days"].notna().sum())
    out["prompt_records"] = int((att["lag_days"] <= PROMPT_DAYS).sum())

    g = gpd.read_file(DATA / "features.gpkg", layer="paddocks")
    att = att.merge(g[["PADDOCK_ID", "cover", "area_ha", "property", "species_pure"]],
                    on="PADDOCK_ID", how="left")
    A = att.dropna(subset=["lag_days", "cover"]).copy()

    # ---- R057: does entry lag vary with canopy cover?
    A["cover_pp10"] = A["cover"] * 10
    A["log_lag"] = np.log1p(A["lag_days"].clip(lower=0))
    m = smf.ols("log_lag ~ cover_pp10 + np.log(area_ha) + C(property)", data=A).fit(
        cov_type="cluster", cov_kwds={"groups": A["property"]})
    out["R057_lag_vs_cover"] = {
        "beta_log_lag_per_10pp": float(m.params["cover_pp10"]),
        "ci": [float(m.conf_int().loc["cover_pp10", 0]), float(m.conf_int().loc["cover_pp10", 1])],
        "p": float(m.pvalues["cover_pp10"]), "n": int(m.nobs),
        "median_lag_low_cover": float(A.loc[A.cover <= A.cover.median(), "lag_days"].median()),
        "median_lag_high_cover": float(A.loc[A.cover > A.cover.median(), "lag_days"].median()),
        "interpretation": "positive beta = deaths in treed paddocks are entered later"}

    # ---- R058-R060: case-crossover restricted to promptly entered records
    panel = pd.read_parquet(DATA / "casecrossover_panel.parquet")
    lag = att[["RECORD_ID", "lag_days"]].rename(columns={"RECORD_ID": "stratum"})
    panel = panel.merge(lag, on="stratum", how="left")
    out["panel_strata_total"] = int(panel["stratum"].nunique())

    for tag, sub, lab in (
            ("R058_prompt_le2d", panel[panel["lag_days"] <= 2], "entry lag <= 2 days"),
            ("R059_prompt_le7d", panel[panel["lag_days"] <= 7], "entry lag <= 7 days"),
            ("R060_backfilled_gt30d", panel[panel["lag_days"] > 30], "entry lag > 30 days")):
        s = sub[sub.groupby("stratum")["case"].transform("sum") == 1].copy()
        if s["stratum"].nunique() < 50:
            out[tag] = {"skipped": f"only {s['stratum'].nunique()} strata", "label": lab}
            continue
        s["chill_z"] = (s["chill_3d"] - s["chill_3d"].mean()) / s["chill_3d"].std()
        s["cover_c"] = s["cover_pp10"] - s["cover_pp10"].mean()
        s["chill_x_cover"] = s["chill_z"] * s["cover_c"]
        out[tag] = {"label": lab, "strata": int(s["stratum"].nunique()),
                    "rows": int(len(s)), **clogit(s, ["chill_z", "chill_x_cover"])}
        print(f"{tag} ({lab}): {out[tag]['strata']} strata", flush=True)

    (DATA / "b6_rerun_results.json").write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
