#!/usr/bin/env python3
"""
R071-R073: re-run B6's case-crossover with the REAL at-risk pool instead of the death-span-union
proxy.

WHAT CHANGED. R067-R068 (build_monthly_exposure.py) compared the two at-risk definitions on the
1,791 paddocks where both exist: median 21 proxy days vs median 882 real days -- the proxy
undercounted the true stocked period by ~42x, because it could only ever see days already
adjacent to a death. That does not just shrink the control pool; it could SYSTEMATICALLY bias
which days are available as controls, since the death-span union skews toward periods close to
other deaths.

WHAT STAYS THE SAME. The stratification logic is identical to `run_coldstress_casecrossover.py`:
one stratum per death record, controls are days the SAME paddock was at risk in the SAME calendar
month and year, excluding +/-3 days around the case (and any other death day at that paddock).
Only the SOURCE of the at-risk day set changes -- real occupancy instead of reconstructed spans --
so a same-month/year restriction still caps the controls per case to a sane number even though the
underlying pool is much larger.

Coverage is capped by `real_atrisk_days.pkl`, which only covers the 1,791 paddocks that appear in
both the death-attribution pipeline AND ANIMAL_LOAD_PER_PADDOCK_DAILY/PADDOCK_LOAD_HISTORIES --
smaller than B6's original 1,791-paddock analysis panel was drawn from 2,333 death-recording
paddocks, so this is a real (documented) sample restriction, not a silent one.
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from statsmodels.discrete.conditional_models import ConditionalLogit

DATA = Path("output/experiment/data")
MOB = ("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb/"
       "deaths_attributed_mob_2026-08-26_SENSITIVE.csv")
WIN = ("2021-01-01", "2026-03-31")
EXCL = 3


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
    real_atrisk = pd.read_pickle(DATA / "real_atrisk_days.pkl")
    real_atrisk = {k: set(pd.to_datetime(v)) for k, v in real_atrisk.items()}
    out["paddocks_with_real_atrisk"] = len(real_atrisk)

    d = pd.read_csv(MOB, parse_dates=["D"])
    d = d[(d["D"] >= WIN[0]) & (d["D"] <= WIN[1])]
    d = d[d["PADDOCK_ID"].isin(real_atrisk)]
    deathdays = d.groupby("PADDOCK_ID")["D"].apply(set).to_dict()
    out["death_records_in_scope"] = int(len(d))

    rows = []
    for r in d.itertuples():
        pool = real_atrisk.get(r.PADDOCK_ID, set()) - deathdays.get(r.PADDOCK_ID, set())
        ctl = [x for x in pool
               if x.year == r.D.year and x.month == r.D.month and abs((x - r.D).days) > EXCL]
        if not ctl:
            continue
        rows.append({"stratum": r.RECORD_ID, "PADDOCK_ID": r.PADDOCK_ID, "date": r.D,
                     "case": 1, "head": r.HEAD_COUNT})
        for c in ctl:
            rows.append({"stratum": r.RECORD_ID, "PADDOCK_ID": r.PADDOCK_ID, "date": c,
                         "case": 0, "head": r.HEAD_COUNT})
    panel = pd.DataFrame(rows)
    out["strata_built"] = int(panel["stratum"].nunique())
    out["controls_per_case_median"] = float(
        panel[panel.case == 0].groupby("stratum").size().median())
    out["controls_per_case_p90"] = float(
        panel[panel.case == 0].groupby("stratum").size().quantile(0.9))

    w = pd.read_parquet(DATA / "barra_paddock_daily.parquet")
    w["date"] = pd.to_datetime(w["date"])
    w = w.sort_values(["PADDOCK_ID", "date"])
    w["chill_3d"] = w.groupby("PADDOCK_ID")["chill"].transform(
        lambda s: s.rolling(3, min_periods=1).mean())
    panel = panel.merge(w[["PADDOCK_ID", "date", "chill_3d"]], on=["PADDOCK_ID", "date"],
                        how="left")

    g = gpd.read_file(DATA / "features.gpkg", layer="paddocks")
    panel = panel.merge(g[["PADDOCK_ID", "cover", "species_pure"]], on="PADDOCK_ID", how="left")
    panel = panel.dropna(subset=["chill_3d", "cover"])

    ok = panel.groupby("stratum")["case"].agg(["sum", "count"])
    good = ok[(ok["sum"] == 1) & (ok["count"] >= 2)].index
    panel = panel[panel["stratum"].isin(good)].copy()
    panel["paddock_code"] = panel["PADDOCK_ID"].astype("category").cat.codes

    out["analysis_strata"] = int(panel["stratum"].nunique())
    out["analysis_paddocks"] = int(panel["PADDOCK_ID"].nunique())
    out["head_covered"] = int(panel.loc[panel["case"] == 1, "head"].sum())
    out["controls_per_case_median_final"] = float(
        panel[panel.case == 0].groupby("stratum").size().median())

    panel["chill_z"] = (panel["chill_3d"] - panel["chill_3d"].mean()) / panel["chill_3d"].std()
    panel["cover_pp10"] = panel["cover"] * 10
    panel["cover_c"] = panel["cover_pp10"] - panel["cover_pp10"].mean()
    panel["chill_x_cover"] = panel["chill_z"] * panel["cover_c"]

    out["R071_primary_true_atrisk"] = clogit(panel, ["chill_z", "chill_x_cover"])

    for tag, sub in (("R072_sheep_only", panel[panel["species_pure"] == "Sheep"]),
                     ("R073_cattle_only", panel[panel["species_pure"] == "Cattle"])):
        s = sub[sub.groupby("stratum")["case"].transform("sum") == 1]
        if s["stratum"].nunique() >= 30:
            out[tag] = {"strata": int(s["stratum"].nunique()), **clogit(s, ["chill_z", "chill_x_cover"])}
        else:
            out[tag] = {"skipped": f"only {s['stratum'].nunique()} strata"}

    panel.to_parquet(DATA / "casecrossover_panel_v2_trueatrisk.parquet", index=False)
    (DATA / "b6_true_atrisk_results.json").write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
