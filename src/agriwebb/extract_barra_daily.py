#!/usr/bin/env python3
"""
Extract BARRA-C2 daily weather at paddock centroids for the cold-stress event analysis (B6/R042).

WHY THIS IS POSSIBLE AT ALL. LIVESTOCK_DEATHS.md assumed the weather for this framing would have
to come from SILO via Snowflake, which blocks on an interactive Duo push. BARRA-C2 is on gadi at
/g/data/ob53 -- 4 km, daily, 1979-2026 -- so the whole framing runs locally with no auth.

Variables (the three the Nixon-Smith sheep chill index needs):
    tasmin   daily minimum near-surface air temperature   [K]   -> degC
    sfcWind  daily mean near-surface wind speed           [m/s]
    pr       daily precipitation flux                     [kg/m2/s] -> mm/day

One monthly file per variable, ~40 MB each. Points are pulled with a single vectorised
nearest-neighbour selection per file rather than one lookup per paddock, which is the difference
between ~13 minutes and several hours.

    python3 extract_barra_daily.py --start 2021-01 --end 2026-03
"""
import argparse
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import xarray as xr

BARRA = Path("/g/data/ob53/BARRA2/output/reanalysis/AUST-04/BOM/ERA5/historical/hres/"
             "BARRA-C2/v1/day")
VARS = ("tasmin", "sfcWind", "pr")
DATA = Path("output/experiment/data")


def month_range(start, end):
    return [d.strftime("%Y%m") for d in pd.date_range(f"{start}-01", f"{end}-01", freq="MS")]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--start", default="2021-01")
    p.add_argument("--end", default="2026-03")
    p.add_argument("--out", default=str(DATA / "barra_paddock_daily.parquet"))
    args = p.parse_args()

    g = gpd.read_file(DATA / "features.gpkg", layer="paddocks")
    # Only paddocks that ever recorded a death can contribute a case-crossover stratum.
    mob = pd.read_csv("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb/"
                      "deaths_attributed_mob_2026-08-26_SENSITIVE.csv", usecols=["PADDOCK_ID"])
    g = g[g["PADDOCK_ID"].isin(set(mob["PADDOCK_ID"]))].copy()
    cen = g.to_crs("EPSG:4326").geometry.centroid
    pid = g["PADDOCK_ID"].values
    lat = xr.DataArray(cen.y.values, dims="p")
    lon = xr.DataArray(cen.x.values, dims="p")
    print(f"{len(pid)} paddocks with deaths; {args.start}..{args.end}", flush=True)

    frames = []
    months = month_range(args.start, args.end)
    for i, ym in enumerate(months, 1):
        cols = {}
        for v in VARS:
            f = (BARRA / v / "latest" /
                 f"{v}_AUST-04_ERA5_historical_hres_BOM_BARRA-C2_v1_day_{ym}-{ym}.nc")
            if not f.exists():
                print(f"  MISSING {f.name}", flush=True)
                continue
            with xr.open_dataset(f) as ds:
                sel = ds[v].sel(lat=lat, lon=lon, method="nearest").load()
                cols[v] = sel
        if "tasmin" not in cols:
            continue
        t = pd.to_datetime(cols["tasmin"]["time"].values).normalize()
        n_t, n_p = len(t), len(pid)
        d = pd.DataFrame({
            "PADDOCK_ID": np.repeat(pid, n_t),
            "date": np.tile(t.values, n_p),
        })
        for v, arr in cols.items():
            a = arr.transpose("p", "time").values.astype("float32")
            d[v] = a.reshape(-1)
        frames.append(d)
        if i % 12 == 0 or i == len(months):
            print(f"  {i}/{len(months)} months", flush=True)

    out = pd.concat(frames, ignore_index=True)
    out["tmin_C"] = out["tasmin"] - 273.15
    out["rain_mm"] = out["pr"] * 86400.0
    out["wind_ms"] = out["sfcWind"]
    # Nixon-Smith sheep chill index (kJ/m2/h): the standard Australian cold-stress metric,
    # combining still-air heat loss, wind, and the extra loss from a wet fleece.
    out["chill"] = ((11.7 + 3.1 * np.sqrt(out["wind_ms"].clip(lower=0)))
                    * (40.0 - out["tmin_C"])
                    + 418.0 * (1.0 - np.exp(-0.04 * out["rain_mm"].clip(lower=0))))
    out = out[["PADDOCK_ID", "date", "tmin_C", "wind_ms", "rain_mm", "chill"]]
    out.to_parquet(args.out, index=False)
    print(f"\nwrote {args.out}  rows={len(out):,}")
    print(out[["tmin_C", "wind_ms", "rain_mm", "chill"]].describe().to_string())


if __name__ == "__main__":
    main()
