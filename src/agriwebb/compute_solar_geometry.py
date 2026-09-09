#!/usr/bin/env python3
"""
Shadow-distance experiment, Phase B geometry step. For every downloaded Sentinel-2 scene
(output/../sentinel2/{PADDOCK_ID}.nc), computes the sun's elevation and azimuth at that paddock's
centroid and the scene's acquisition timestamp (S2 timestamps from the DEA datacube are UTC).
Used downstream to predict each scene's shadow length (canopy_height / tan(elevation)) and
direction (azimuth + 180 deg) per pixel, and to split scenes into low-sun/high-sun subsets for the
seasonal-rotation diagnostic (does the low-EVI zone near canopy lengthen/rotate the way a real cast
shadow should, or stay fixed the way a microclimate effect would).

One row per (paddock, scene); output is small (~200 paddocks x a few hundred scenes each).

Run in the shelterbelts conda env (needs geopandas/pandas + astral, installed 2026-08-31):
  conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
  python3 src/agriwebb/compute_solar_geometry.py
"""
import os
from datetime import timezone

import geopandas as gpd
import pandas as pd
import xarray as xr
from astral import Observer
from astral.sun import azimuth, elevation

S2_DIR = "/scratch/xe2/cb8590/agriwebb_shadow_pilot/sentinel2"
GPKG = "output/experiment/data/shadow_pilot_paddocks.gpkg"
OUT = "output/experiment/data/shadow_pilot_solar_geometry.parquet"


def main():
    gdf = gpd.read_file(GPKG)
    centroids = {row["PADDOCK_ID"]: (row.geometry.centroid.y, row.geometry.centroid.x)
                 for _, row in gdf.iterrows()}

    rows = []
    n_files, n_scenes = 0, 0
    for fname in sorted(os.listdir(S2_DIR)):
        if not fname.endswith(".nc"):
            continue
        paddock_id = fname[:-3]
        if paddock_id not in centroids:
            continue
        lat, lon = centroids[paddock_id]
        obs = Observer(latitude=lat, longitude=lon)

        ds = xr.open_dataset(os.path.join(S2_DIR, fname))
        times = pd.to_datetime(ds["time"].values)
        for t in times:
            t_utc = t.to_pydatetime().replace(tzinfo=timezone.utc)
            el = elevation(obs, t_utc)
            az = azimuth(obs, t_utc)
            rows.append({
                "PADDOCK_ID": paddock_id, "time": t, "lat": lat, "lon": lon,
                "solar_elevation_deg": el, "solar_azimuth_deg": az,
                "shadow_direction_deg": (az + 180) % 360,
            })
            n_scenes += 1
        ds.close()
        n_files += 1

    df = pd.DataFrame(rows)
    df.to_parquet(OUT, index=False)
    print(f"{n_files} paddocks, {n_scenes} scenes -> {OUT}", flush=True)
    print(df["solar_elevation_deg"].describe(), flush=True)
    print(f"\nElevation range by month (deg):")
    df["month"] = pd.to_datetime(df["time"]).dt.month
    print(df.groupby("month")["solar_elevation_deg"].agg(["min", "median", "max"]), flush=True)


if __name__ == "__main__":
    main()
