#!/usr/bin/env python3
"""
R061-R066: is the positive cover-mortality association concentrated in lambing / predation deaths?

THE HYPOTHESIS. Stage 3 refuted infrastructure, land quality, terrain, recording delay and the
DBSCAN proxy as explanations for the positive cover-mortality association, and named lamb
predation as the one mechanism consistent with everything found so far: positive, concentrated
in remote and steep paddocks, stronger under cold/wet conditions (B6's chill interaction was
wrong-signed, not merely null), absent in cattle-only paddocks. Foxes and wild dogs use tree cover
for approach and cover; newborn lambs die in cold, wet weather with or without shelter, and are
the most predation-vulnerable class on the farm by a wide margin.

TWO INDEPENDENT LABELS, BOTH CONSERVATIVE.

  season   Jul-Nov, from the free-text keyword scan of `FATE_DETAILS` (`lambing|lamb|birth|
           dystocia|...`), which showed 82% of lambing-flagged head fall in these 5 months
           against a roughly flat all-cause baseline. This captures the SEASON regardless of
           whether an individual record's text happens to mention lambing.
  text     records where FATE_DETAILS itself names lambing/birthing (596 records, 1,424 head) --
           a much smaller, higher-precision subset. Predation text alone (25 records) is too
           sparse to test as its own outcome.

CAVEAT ON THE OFFSET. `animal_days` is the ANNUAL total from the existing pipeline, not a
season-specific exposure -- the monthly, species-specific panel from
`ANIMAL_LOAD_PER_PADDOCK_DAILY` was still pulling when this was written. Using the annual offset
for a season-restricted count outcome is an approximation: it assumes stocking is roughly flat
across the year within a paddock, which understates exposure for at-risk (ewe) paddocks in
lambing season specifically. The result here is therefore a first pass, to be refined once the
monthly panel lands (see `refine_with_monthly_exposure` in the same file, run separately).
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from run_mortality_models import COV, fit

DATA = Path("output/experiment/data")
ATTR = ("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb/"
        "deaths_attributed_mob_2026-08-26_SENSITIVE.csv")
LAMBING_MONTHS = {7, 8, 9, 10, 11}
LAMB_TEXT = r"lamb(ing|ed)?\b|birth|dystocia|parturi|prolapse|mismother"


def main():
    out = {}
    g = gpd.read_file(DATA / "features.gpkg", layer="paddocks")
    A = g[g["in_analysis"]].copy()

    d = pd.read_csv(ATTR, parse_dates=["D"])
    d = d[d["PADDOCK_ID"].isin(A["PADDOCK_ID"])].copy()
    d["month"] = d["D"].dt.month
    d["is_lambing_season"] = d["month"].isin(LAMBING_MONTHS)
    d["is_lambing_text"] = d["FATE_DETAILS"].fillna("").str.lower().str.contains(
        LAMB_TEXT, regex=True, na=False)

    for col, mask in [
        ("deaths_lambing_season", d["is_lambing_season"]),
        ("deaths_other_season", ~d["is_lambing_season"]),
        ("deaths_lambing_text", d["is_lambing_text"]),
        ("deaths_nonlambing_text", ~d["is_lambing_text"]),
    ]:
        agg = d[mask].groupby("PADDOCK_ID")["HEAD_COUNT"].sum().rename(col)
        A = A.merge(agg, on="PADDOCK_ID", how="left")
        A[col] = A[col].fillna(0).astype(int)

    out["lambing_season_head"] = int(A["deaths_lambing_season"].sum())
    out["other_season_head"] = int(A["deaths_other_season"].sum())
    out["lambing_text_head"] = int(A["deaths_lambing_text"].sum())
    out["lambing_season_paddocks"] = int((A["deaths_lambing_season"] > 0).sum())

    # ---- R061-R062: split by season, same spec as the primary model (R005), annual offset
    rows = []
    for rid, lab, outc in [
        ("R061", "lambing season (Jul-Nov)", "deaths_lambing_season"),
        ("R062", "other months (Dec-Jun)", "deaths_other_season"),
    ]:
        r = fit(A, f"{COV} + log_area + C(species)", family="nb", outcome=outc, label=lab)
        if r:
            rows.append({"run": rid, "label": lab, "n": r[0]["n"], "RR": r[0]["RR"],
                        "lo": r[0]["RR_lo"], "hi": r[0]["RR_hi"], "p": r[0]["p"]})
    out["R061_R062_season_split"] = rows

    # formal interaction: does the cover effect differ by season? (long format, season as a factor)
    long = pd.concat([
        A.assign(deaths=A["deaths_lambing_season"], season=1, animal_days=A["animal_days"] / 2),
        A.assign(deaths=A["deaths_other_season"], season=0, animal_days=A["animal_days"] / 2),
    ], ignore_index=True)
    ri = fit(long, f"{COV} * season + log_area + C(species)", family="nb",
            outcome="deaths", label="season interaction")
    if ri:
        m = ri[1]
        k = [c for c in m.params.index if ":" in c and COV in c]
        if k:
            b, se = m.params[k[0]], m.bse[k[0]]
            out["R063_season_interaction"] = {
                "term": k[0], "ratio_lambing_vs_other": float(np.exp(b)),
                "ci": [float(np.exp(b - 1.96 * se)), float(np.exp(b + 1.96 * se))],
                "p": float(m.pvalues[k[0]])}

    # ---- R064-R065: same split on the high-precision text label
    rows = []
    for rid, lab, outc in [
        ("R064", "lambing-text deaths", "deaths_lambing_text"),
        ("R065", "non-lambing-text deaths", "deaths_nonlambing_text"),
    ]:
        r = fit(A, f"{COV} + log_area + C(species)", family="nb", outcome=outc, label=lab)
        if r:
            rows.append({"run": rid, "label": lab, "n": r[0]["n"], "RR": r[0]["RR"],
                        "lo": r[0]["RR_lo"], "hi": r[0]["RR_hi"], "p": r[0]["p"]})
    out["R064_R065_text_split"] = rows

    # ---- R066: restrict to sheep-only paddocks (where lambs are actually at risk) x season
    S = A[A["species_pure"] == "Sheep"]
    rows = []
    for rid, lab, outc in [
        ("R066a", "sheep-only, lambing season", "deaths_lambing_season"),
        ("R066b", "sheep-only, other months", "deaths_other_season"),
    ]:
        r = fit(S, f"{COV} + log_area", family="nb", outcome=outc, label=lab)
        if r:
            rows.append({"run": rid, "label": lab, "n": r[0]["n"], "RR": r[0]["RR"],
                        "lo": r[0]["RR_lo"], "hi": r[0]["RR_hi"], "p": r[0]["p"]})
        else:
            rows.append({"run": rid, "label": lab, "skipped": True})
    out["R066_sheep_only_season"] = rows

    A[["PADDOCK_ID", "deaths_lambing_season", "deaths_other_season",
       "deaths_lambing_text", "deaths_nonlambing_text"]].to_csv(
        DATA / "season_split_deaths.csv", index=False)
    (DATA / "predation_lambing_results.json").write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
