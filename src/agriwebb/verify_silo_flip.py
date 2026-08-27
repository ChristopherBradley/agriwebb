#!/usr/bin/env python3
"""Isolate whether R075's sign flip is a measurement effect (better weather) or a selection
effect (different, smaller subset of strata) -- fit BARRA-only and SILO-blended chill on the
exact same 935-strata subset, plus a component decomposition."""
import json
import numpy as np
import pandas as pd
from statsmodels.discrete.conditional_models import ConditionalLogit

RAW = "/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb/"
DATA = "output/experiment/data/"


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
    panel = pd.read_parquet(DATA + "casecrossover_panel_v2_trueatrisk.parquet")
    panel_pids = set(panel.PADDOCK_ID)
    keep = []
    for chunk in pd.read_csv(RAW + "aw_paddocks_climate_2026-08-26.csv", chunksize=1_000_000,
                             usecols=["PADDOCK_ID", "DATE", "DAILY_RAIN", "MIN_TEMP"]):
        c = chunk[chunk.PADDOCK_ID.isin(panel_pids)]
        if len(c):
            keep.append(c)
    print(f"silo chunks kept: {len(keep)}", flush=True)
    silo = pd.concat(keep, ignore_index=True)
    silo["date"] = pd.to_datetime(silo["DATE"])
    silo["tmin_silo"] = silo["MIN_TEMP"]; silo["rain_silo"] = silo["DAILY_RAIN"]

    barra = pd.read_parquet(DATA + "barra_paddock_daily.parquet")
    barra["date"] = pd.to_datetime(barra["date"])

    panel = panel.merge(silo[["PADDOCK_ID", "date", "tmin_silo", "rain_silo"]],
                        on=["PADDOCK_ID", "date"], how="left")
    panel = panel.merge(barra[["PADDOCK_ID", "date", "wind_ms"]], on=["PADDOCK_ID", "date"],
                        how="left")
    sub = panel.dropna(subset=["tmin_silo", "rain_silo", "wind_ms"]).copy()
    print(f"rows with all three: {len(sub)}", flush=True)

    for c in ("tmin_silo", "rain_silo", "wind_ms"):
        sub[f"{c}_3d"] = sub.sort_values("date").groupby("PADDOCK_ID")[c].transform(
            lambda s: s.rolling(3, min_periods=1).mean())
    sub["chill_blend"] = ((11.7 + 3.1 * np.sqrt(sub.wind_ms_3d.clip(lower=0)))
                          * (40.0 - sub.tmin_silo_3d)
                          + 418.0 * (1.0 - np.exp(-0.04 * sub.rain_silo_3d.clip(lower=0))))

    ok = sub.groupby("stratum")["case"].agg(["sum", "count"])
    good = ok[(ok["sum"] == 1) & (ok["count"] >= 2)].index
    sub = sub[sub.stratum.isin(good)].copy()
    sub["paddock_code"] = sub.PADDOCK_ID.astype("category").cat.codes
    out["matched_subset_strata"] = int(sub.stratum.nunique())
    print(f"matched-subset strata: {sub.stratum.nunique()}", flush=True)

    sub["cover_c"] = sub.cover_pp10 - sub.cover_pp10.mean()
    sub["chill_z_barra"] = (sub.chill_3d - sub.chill_3d.mean()) / sub.chill_3d.std()
    sub["chill_x_cover_barra"] = sub.chill_z_barra * sub.cover_c
    out["same_subset_BARRA_chill"] = clogit(sub, ["chill_z_barra", "chill_x_cover_barra"])

    sub["chill_z_blend"] = (sub.chill_blend - sub.chill_blend.mean()) / sub.chill_blend.std()
    sub["chill_x_cover_blend"] = sub.chill_z_blend * sub.cover_c
    out["same_subset_blended_chill"] = clogit(sub, ["chill_z_blend", "chill_x_cover_blend"])

    for c in ["tmin_silo_3d", "rain_silo_3d", "wind_ms_3d"]:
        sub[f"{c}_z"] = (sub[c] - sub[c].mean()) / sub[c].std()
        sub[f"{c}_x"] = sub[f"{c}_z"] * sub.cover_c
    out["component_decomposition"] = clogit(
        sub, ["tmin_silo_3d_z", "rain_silo_3d_z", "wind_ms_3d_z",
             "tmin_silo_3d_x", "rain_silo_3d_x", "wind_ms_3d_x"])

    g = pd.read_parquet(DATA + "analysis_table_v2.parquet", columns=["PADDOCK_ID", "property"])
    sub2 = sub.merge(g, on="PADDOCK_ID", how="left")
    out["n_properties"] = int(sub2.property.nunique())
    out["n_paddocks"] = int(sub2.PADDOCK_ID.nunique())

    with open(DATA + "verify_silo_flip_results.json", "w") as f:
        json.dump(out, f, indent=2, default=str)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
