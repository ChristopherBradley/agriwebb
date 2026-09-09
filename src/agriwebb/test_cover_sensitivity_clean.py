#!/usr/bin/env python3
"""
Recommendation 3, run on the CORRECTED data: does the wrong-signed cover-mortality association
survive the 2026-09-07 dedup fix and the new exclusion cascade?

The earlier sensitivity check (DEATH_DATA_QUALITY_AUDIT.md, 1.222 -> 1.204) used the archived
analysis table's own death counts, i.e. the OLD RECORD_ID-deduped attribution. This re-runs it
against build_paddock_deaths.py's corrected output at four levels of cleaning, so the question
"does data quality explain the association?" is answered on the fixed numbers rather than the
broken ones.

WHAT IS AND ISN'T NEW HERE. Only the death counts and the paddock sample change. Exposure
(`animal_days`) and `cover_pp10` are taken unchanged from the archived analysis table -- this is a
sensitivity check on the outcome and sample, not a re-derivation of Stage 1. The model is an
approximate reproduction of Stage 1's spec (NB GLM, log(animal_days) offset, log-area and
log-stocking controls), not the published fit itself, so read the DIFFERENCES across rows rather
than any single row's absolute value.

    qsub pbs_scripts/test_cover_sensitivity_clean.pbs
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

DERIVED = Path("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb")
ARCHIVE = Path("output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data")
OUT = Path("output/data-scoping")


def fit(d, deaths_col, label, rows):
    d = d.dropna(subset=["cover_pp10", deaths_col, "animal_days", "area_ha"])
    d = d[(d["animal_days"] > 0) & (d["area_ha"] > 0)]
    if len(d) < 100:
        rows.append({"sample": label, "n": len(d), "note": "too few paddocks to fit"})
        return
    area = d["area_ha"].clip(lower=0.1)
    X = sm.add_constant(pd.DataFrame({
        "cover_pp10": d["cover_pp10"].values,
        "log_area": np.log(area).values,
        "log_stocking": np.log((d["animal_days"] / area).clip(lower=1e-3)).values,
    }, index=d.index))
    m = sm.GLM(d[deaths_col], X, family=sm.families.NegativeBinomial(alpha=1.0),
               offset=np.log(d["animal_days"])).fit()
    rows.append({
        "sample": label, "n": int(len(d)), "deaths_head": float(d[deaths_col].sum()),
        "coef": float(m.params["cover_pp10"]), "p": float(m.pvalues["cover_pp10"]),
        "RR_per_10pp": float(np.exp(m.params["cover_pp10"])),
    })
    r = rows[-1]
    print(f"{label:44s} n={r['n']:5d}  deaths={r['deaths_head']:8.0f}  "
          f"RR/10pp={r['RR_per_10pp']:.3f}  p={r['p']:.3g}", flush=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    at = pd.read_parquet(ARCHIVE / "analysis_table.parquet",
                         columns=["ENCRYPTED_PADDOCK_ID", "cover_pp10", "animal_days", "area_ha",
                                  "deaths_head", "in_analysis"])
    at["PID"] = at["ENCRYPTED_PADDOCK_ID"].str.lower()
    at = at.rename(columns={"deaths_head": "deaths_head_archive"})

    new = pd.read_csv(DERIVED / "deaths_per_paddock_2026-09-07_SENSITIVE.csv")
    new["PID"] = new["ENCRYPTED_PADDOCK_ID"].astype(str).str.lower()
    keep = ["PID", "deaths_head", "deaths_head_clean", "analysis_ready", "paddock_excluded",
            "qualifying_farm"]
    d = at.merge(new[keep], on="PID", how="left")
    for c in ("deaths_head", "deaths_head_clean"):
        d[c] = d[c].fillna(0)
    for c in ("analysis_ready", "paddock_excluded", "qualifying_farm"):
        d[c] = d[c].fillna(False).astype(bool)
    assert len(d) > 5000, f"join collapsed to {len(d)} rows"
    print(f"joined {len(d):,} paddocks; in_analysis {int(d['in_analysis'].sum()):,}\n", flush=True)

    rows = []
    ia = d[d["in_analysis"]]
    fit(ia, "deaths_head_archive", "1. archive counts (old RECORD_ID dedup)", rows)
    fit(ia, "deaths_head", "2. corrected counts (pair key)", rows)
    fit(ia, "deaths_head_clean", "3. + record-level exclusions", rows)
    fit(ia[~ia["paddock_excluded"]], "deaths_head_clean", "4. + paddock exclusions", rows)
    fit(ia[~ia["paddock_excluded"] & ia["qualifying_farm"]], "deaths_head_clean",
        "5. + qualifying farms (analysis-ready)", rows)

    with open(OUT / "cover_sensitivity_clean_2026-09-07.json", "w") as f:
        json.dump({"rows": rows,
                   "caveat": "exposure and cover_pp10 unchanged from the archived analysis table; "
                             "approximate reproduction of Stage 1's spec, read differences not levels"},
                  f, indent=2)
    print(f"\n-> {OUT}/cover_sensitivity_clean_2026-09-07.json")


if __name__ == "__main__":
    main()
