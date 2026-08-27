#!/usr/bin/env python3
"""
R067-R070: rebuild B6's at-risk set from the real occupancy panel, and refine the seasonal
predation/lambing test (R061-R066) with species-specific monthly exposure instead of the annual
approximation.

WHAT THIS REPLACES

  B6's at-risk set (Stage 2/3)   currently the UNION OF DEATH-RECORD SPANS at each paddock --
                                  conditioned on a death having happened there, because
                                  PADDOCK_LOAD_HISTORIES was not on gadi when B6 was designed.
                                  This rebuilds it from the real occupancy panel.

  R061-R066's offset             currently `animal_days` split /2 across two "seasons" of unequal
  (test_predation_lambing.py)     length, assuming flat stocking. This replaces it with the true
                                  monthly, SPECIES-SPECIFIC head-days from
                                  ANIMAL_LOAD_PER_PADDOCK_DAILY, which also sidesteps the
                                  MAIN_SPECIES mislabelling of the 1,397 mixed paddocks that Stage 1
                                  flagged (LIVESTOCK_DEATHS.md).

BOTH SOURCE FILES ARE NATIONAL, UNFILTERED BY FARM. `paddock_load_histories_<date>.csv` in
particular is the entire AgriWebb table (a farm-scope bug in the pull script -- WHERE cannot be
pushed down for these views anyway per LIVESTOCK_DEATHS.md, so the fix is to filter locally, which
is what every other script in this pipeline already does). Both are read in chunks and filtered to
the beta paddock set before anything is held fully in memory, mirroring
`attribute_deaths_to_paddocks.py`'s existing pattern.
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from run_mortality_models import COV, fit

RAW = Path("/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb")
DATA = Path("output/experiment/data")
TODAY = "2026-08-26"
CHUNK = 500_000


def filtered_load_histories(paddock_ids):
    """Stream the national occupancy table, keeping only beta paddocks. Mirrors
    attribute_deaths_to_paddocks.py's `with_geom` filter, applied per-chunk instead of after a
    full load, since the source file is now the unfiltered national table (~tens of GB)."""
    path = RAW / f"paddock_load_histories_{TODAY}.csv"
    keep = []
    for chunk in pd.read_csv(path, chunksize=CHUNK,
                             usecols=["PADDOCK_ID", "LIVESTOCK_ID", "START_DATE", "END_DATE",
                                      "HEAD_COUNT", "DAY_COUNT"]):
        c = chunk[chunk["PADDOCK_ID"].isin(paddock_ids)]
        if len(c):
            keep.append(c)
    return pd.concat(keep, ignore_index=True) if keep else pd.DataFrame()


def filtered_animal_load(paddock_ids):
    path = RAW / f"animal_load_per_paddock_daily_{TODAY}.csv"
    if not path.exists():
        return None
    keep = []
    for chunk in pd.read_csv(path, chunksize=CHUNK,
                             usecols=["PADDOCK_ID", "SPECIES", "OBSERVATION_TIMESTAMP", "HEAD"]):
        c = chunk[chunk["PADDOCK_ID"].isin(paddock_ids)].copy()
        if len(c):
            keep.append(c)
    return pd.concat(keep, ignore_index=True) if keep else pd.DataFrame()


def main():
    out = {}
    g = gpd.read_file(DATA / "features.gpkg", layer="paddocks")
    A = g[g["in_analysis"]].copy()
    pid_all = set(g["PADDOCK_ID"])

    # ================= R067-R068: rebuild B6's at-risk set from real occupancy =================
    lh_path = RAW / f"paddock_load_histories_{TODAY}.csv"
    if lh_path.exists():
        lh = filtered_load_histories(pid_all)
        for c in ("START_DATE", "END_DATE"):
            lh[c] = pd.to_datetime(lh[c].str.slice(0, 19))
        lh["S"] = lh["START_DATE"].dt.normalize()
        lh["E"] = lh["END_DATE"].dt.normalize().fillna(pd.Timestamp("2099-01-01"))
        lh["E"] = lh["E"].clip(upper=pd.Timestamp("2026-03-31"))   # BARRA coverage limit
        out["load_histories_beta_rows"] = int(len(lh))
        out["load_histories_beta_paddocks"] = int(lh["PADDOCK_ID"].nunique())

        # real at-risk day set per paddock, vs the death-span-union proxy B6 used
        real_atrisk = {}
        for pidv, sub in lh.groupby("PADDOCK_ID"):
            days = set()
            for s, e in zip(sub["S"], sub["E"]):
                n = (e - s).days
                if 0 <= n <= 3000:
                    days.update(pd.date_range(s, e, freq="D"))
            real_atrisk[pidv] = days

        old_panel = pd.read_parquet(DATA / "casecrossover_panel.parquet")
        old_days_per_paddock = old_panel.groupby("PADDOCK_ID")["date"].nunique()
        new_days_per_paddock = pd.Series({k: len(v) for k, v in real_atrisk.items()})
        cmp_df = pd.DataFrame({"proxy_days": old_days_per_paddock,
                               "real_days": new_days_per_paddock}).dropna()
        out["atrisk_comparison"] = {
            "n_paddocks_compared": int(len(cmp_df)),
            "median_proxy_days": float(cmp_df["proxy_days"].median()),
            "median_real_days": float(cmp_df["real_days"].median()),
            "corr": float(cmp_df["proxy_days"].corr(cmp_df["real_days"])),
        }
        pd.Series({k: sorted(v) for k, v in real_atrisk.items()}, name="days").to_pickle(
            DATA / "real_atrisk_days.pkl")
        print("R067-R068 at-risk comparison:", json.dumps(out["atrisk_comparison"], indent=2),
              flush=True)
    else:
        out["load_histories_missing"] = True
        print("paddock_load_histories not found -- skipping R067-R068", flush=True)

    # ================= R069-R070: monthly species-specific exposure for the season test =======
    al = filtered_animal_load(pid_all)
    if al is not None and len(al):
        # Mixed +10:00/+11:00 daylight-saving offsets break pd.to_datetime outright ("Mixed
        # timezones detected"), and parsing with utc=True shifts the wall-clock time and
        # silently costs a day (the exact trap LIVESTOCK_DEATHS.md documents for
        # PADDOCK_LOAD_HISTORIES). Strip the offset instead of converting it, same fix.
        al["OBSERVATION_TIMESTAMP"] = pd.to_datetime(al["OBSERVATION_TIMESTAMP"].str.slice(0, 19))
        al["month"] = al["OBSERVATION_TIMESTAMP"].dt.month
        al["species_norm"] = al["SPECIES"].str.title().where(
            al["SPECIES"].str.lower().isin(["sheep", "cattle"]), "Other")
        out["animal_load_rows"] = int(len(al))
        out["animal_load_paddocks"] = int(al["PADDOCK_ID"].nunique())

        LAMBING_MONTHS = {7, 8, 9, 10, 11}
        al["is_lambing_season"] = al["month"].isin(LAMBING_MONTHS)
        exp = (al.groupby(["PADDOCK_ID", "is_lambing_season"])["HEAD"].sum()
              .unstack(fill_value=0))
        exp.columns = ["animal_days_other_true", "animal_days_lambing_true"]
        exp = exp.reset_index()

        d = pd.read_csv("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb/"
                        "deaths_attributed_mob_2026-08-26_SENSITIVE.csv", parse_dates=["D"])
        d = d[d["PADDOCK_ID"].isin(A["PADDOCK_ID"])].copy()
        d["is_lambing_season"] = d["D"].dt.month.isin(LAMBING_MONTHS)
        deaths_split = (d.groupby(["PADDOCK_ID", "is_lambing_season"])["HEAD_COUNT"].sum()
                       .unstack(fill_value=0))
        deaths_split.columns = ["deaths_other_true", "deaths_lambing_true"]

        M = A.merge(exp, on="PADDOCK_ID", how="left").merge(
            deaths_split, on="PADDOCK_ID", how="left")
        for c in ["animal_days_other_true", "animal_days_lambing_true",
                 "deaths_other_true", "deaths_lambing_true"]:
            M[c] = M[c].fillna(0)
        out["true_monthly_exposure_coverage"] = float(
            (M["animal_days_lambing_true"] + M["animal_days_other_true"] > 0).mean())

        rows = []
        for rid, lab, outc, offcol in [
            ("R069", "lambing season, TRUE monthly exposure",
             "deaths_lambing_true", "animal_days_lambing_true"),
            ("R070", "other months, TRUE monthly exposure",
             "deaths_other_true", "animal_days_other_true"),
        ]:
            d2 = M[M[offcol] > 0].copy()
            d2["animal_days"] = d2[offcol]     # fit() reads this column name for the offset
            r = fit(d2, f"{COV} + log_area + C(species)", family="nb", outcome=outc, label=lab)
            if r:
                rows.append({"run": rid, "label": lab, "n": r[0]["n"], "RR": r[0]["RR"],
                            "lo": r[0]["RR_lo"], "hi": r[0]["RR_hi"], "p": r[0]["p"]})
        out["R069_R070_true_monthly_exposure"] = rows
        M.drop(columns="geometry", errors="ignore").to_parquet(
            DATA / "monthly_exposure_table.parquet", index=False)
        print("R069-R070:", json.dumps(rows, indent=2), flush=True)
    else:
        out["animal_load_missing"] = True
        print("animal_load_per_paddock_daily not found -- skipping R069-R070", flush=True)

    (DATA / "monthly_exposure_results.json").write_text(json.dumps(out, indent=2, default=str))
    print("\nwrote", DATA / "monthly_exposure_results.json")


if __name__ == "__main__":
    main()
