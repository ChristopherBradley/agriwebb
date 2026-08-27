#!/usr/bin/env python3
"""
R074-R077: does the wrong-signed chill x cover interaction survive point-exact SILO weather?

WHY. B6 (R042, R071) used BARRA-C2 at 4 km resolution, nearest-neighbour-matched to paddock
centroids -- a real spatial mismatch for temperature and rainfall, which both vary over shorter
distances than wind does. `PADDOCK_SOURCE.AW_PADDOCKS_CLIMATE` is SILO, already interpolated to
each paddock's exact point, no grid matching needed at all. It does NOT carry wind speed (checked
directly: FARM_ID, PADDOCK_ID, DATE, DAILY_RAIN, MAX_TEMP, MIN_TEMP, RH_TMIN, RH_TMAX -- no wind
column), so the chill index is built BLENDED: SILO min temperature and rain (point-exact) with
BARRA wind (still the only source available). This isolates whether the grid mismatch itself was
contributing to the wrong sign, without losing the wind term the index needs.

R074  compares SILO tmin/rain against the BARRA-matched values on the same paddock-days, to
      quantify how large the grid mismatch actually was.
R075  re-runs the primary interaction (R071's spec: real at-risk pool) with the blended index.
R076-R077  sheep-only / cattle-only on the blended index.
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from statsmodels.discrete.conditional_models import ConditionalLogit

DATA = Path("output/experiment/data")
RAW = Path("/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb")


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
    # The pull (like paddock_load_histories before it) has no farm filter -- 21.8 GB, 120M rows
    # nationally. A plain pd.read_csv would try to hold that fully in memory on the login node,
    # which is exactly what killed the first PADDOCK_LOAD_HISTORIES attempt. Only the paddocks
    # already in the case-crossover panel are needed, so filter in chunks before concatenating --
    # same fix as build_monthly_exposure.py's filtered_load_histories.
    panel_pids = set(pd.read_parquet(
        DATA / "casecrossover_panel_v2_trueatrisk.parquet", columns=["PADDOCK_ID"])["PADDOCK_ID"])
    keep = []
    for chunk in pd.read_csv(RAW / "aw_paddocks_climate_2026-08-26.csv", chunksize=1_000_000,
                             usecols=["PADDOCK_ID", "DATE", "DAILY_RAIN", "MIN_TEMP"]):
        c = chunk[chunk["PADDOCK_ID"].isin(panel_pids)]
        if len(c):
            keep.append(c)
    silo = pd.concat(keep, ignore_index=True)
    silo["DATE"] = pd.to_datetime(silo["DATE"])
    silo = silo.rename(columns={"DATE": "date"})
    silo["tmin_silo"] = silo["MIN_TEMP"]
    silo["rain_silo"] = silo["DAILY_RAIN"]
    out["silo_rows"] = int(len(silo))
    out["silo_paddocks"] = int(silo["PADDOCK_ID"].nunique())

    # ---- R074: how big was the grid mismatch, on paddock-days both sources cover?
    panel = pd.read_parquet(DATA / "casecrossover_panel_v2_trueatrisk.parquet")
    cmp = panel[["PADDOCK_ID", "date"]].drop_duplicates().merge(
        silo[["PADDOCK_ID", "date", "tmin_silo", "rain_silo"]], on=["PADDOCK_ID", "date"], how="inner")
    barra = pd.read_parquet(DATA / "barra_paddock_daily.parquet")
    barra["date"] = pd.to_datetime(barra["date"])
    cmp = cmp.merge(barra[["PADDOCK_ID", "date", "tmin_C", "rain_mm"]], on=["PADDOCK_ID", "date"],
                    how="inner")
    out["R074_grid_mismatch"] = {
        "n_paddock_days_compared": int(len(cmp)),
        "tmin_mean_abs_diff_C": float((cmp["tmin_silo"] - cmp["tmin_C"]).abs().mean()),
        "tmin_corr": float(cmp["tmin_silo"].corr(cmp["tmin_C"])),
        "rain_mean_abs_diff_mm": float((cmp["rain_silo"] - cmp["rain_mm"]).abs().mean()),
        "rain_corr": float(cmp["rain_silo"].corr(cmp["rain_mm"])),
    }

    # ---- build the blended index on the real-at-risk panel
    panel = panel.merge(silo[["PADDOCK_ID", "date", "tmin_silo", "rain_silo"]],
                        on=["PADDOCK_ID", "date"], how="left")
    out["panel_rows_total"] = int(len(panel))
    out["panel_rows_with_silo"] = int(panel["tmin_silo"].notna().sum())
    panel = panel.dropna(subset=["tmin_silo", "rain_silo"]).copy()

    # recover BARRA wind for the same rows (chill's third term; SILO has none)
    panel = panel.merge(barra[["PADDOCK_ID", "date", "wind_ms"]], on=["PADDOCK_ID", "date"],
                        how="left")
    panel = panel.dropna(subset=["wind_ms"])

    for c in ("tmin_silo", "rain_silo", "wind_ms"):
        panel[f"{c}_3d"] = panel.sort_values("date").groupby("PADDOCK_ID")[c].transform(
            lambda s: s.rolling(3, min_periods=1).mean())
    panel["chill_silo"] = ((11.7 + 3.1 * np.sqrt(panel["wind_ms_3d"].clip(lower=0)))
                           * (40.0 - panel["tmin_silo_3d"])
                           + 418.0 * (1.0 - np.exp(-0.04 * panel["rain_silo_3d"].clip(lower=0))))

    ok = panel.groupby("stratum")["case"].agg(["sum", "count"])
    good = ok[(ok["sum"] == 1) & (ok["count"] >= 2)].index
    panel = panel[panel["stratum"].isin(good)].copy()
    panel["paddock_code"] = panel["PADDOCK_ID"].astype("category").cat.codes
    out["blended_analysis_strata"] = int(panel["stratum"].nunique())

    panel["chill_z"] = (panel["chill_silo"] - panel["chill_silo"].mean()) / panel["chill_silo"].std()
    panel["cover_c"] = panel["cover_pp10"] - panel["cover_pp10"].mean()
    panel["chill_x_cover"] = panel["chill_z"] * panel["cover_c"]

    out["R075_blended_silo_barra_wind"] = clogit(panel, ["chill_z", "chill_x_cover"])

    for tag, sub in (("R076_sheep_only", panel[panel["species_pure"] == "Sheep"]),
                     ("R077_cattle_only", panel[panel["species_pure"] == "Cattle"])):
        s = sub[sub.groupby("stratum")["case"].transform("sum") == 1]
        if s["stratum"].nunique() >= 30:
            out[tag] = {"strata": int(s["stratum"].nunique()), **clogit(s, ["chill_z", "chill_x_cover"])}
        else:
            out[tag] = {"skipped": f"only {s['stratum'].nunique()} strata"}

    (DATA / "b6_silo_chill_results.json").write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
