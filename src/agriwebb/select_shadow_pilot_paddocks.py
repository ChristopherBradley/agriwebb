#!/usr/bin/env python3
"""
Idea N follow-up (2026-08-31): selects a pilot set of paddocks for the tree-shadow-distance
Sentinel-2 experiment. Picks paddocks that are actually informative for measuring "how far a
shadow reaches": moderate canopy cover (some tree edge, not all-forest or bare), low relief (avoid
confounding cast tree-shadow with topographic shadow), and a moderate size (small enough to keep
the per-paddock Sentinel-2 pull cheap, large enough to have real non-canopy area at multiple
distance bins).

Reuses two datasets already built for the B0.4 contamination follow-up:
- output/experiment/data/paddock_canopy_distance_zones.parquet (pct_canopy, from GCH v2)
- output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/analysis_table_v2.parquet
  (ZS_SLOPE_MEAN, ZS_RELIEF, from BETA_PADDOCK_TERRAIN)
"""
import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.wkt import loads as wkt_loads

BETA_RECORDS = "/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_records_2026-08-26.csv"
CANOPY_ZONES = "output/experiment/data/paddock_canopy_distance_zones.parquet"
TERRAIN = "output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/analysis_table_v2.parquet"
OUT = "output/experiment/data/shadow_pilot_paddocks.gpkg"
OUT_CSV = "output/experiment/data/shadow_pilot_paddocks.csv"

N_TARGET = 30
PCT_CANOPY_MIN, PCT_CANOPY_MAX = 3.0, 40.0
AREA_HA_MIN, AREA_HA_MAX = 2.0, 30.0
SLOPE_MAX_PCTILE = 0.5  # keep only the flatter half of candidates


def main():
    beta = pd.read_csv(BETA_RECORDS).dropna(subset=["WKT"]).copy()
    beta["PADDOCK_ID"] = beta["ENCRYPTED_PADDOCK_ID"].str.lower()

    canopy = pd.read_parquet(CANOPY_ZONES)
    canopy["PADDOCK_ID"] = canopy["PADDOCK_ID"].str.lower()

    terrain = pd.read_parquet(TERRAIN)[["PADDOCK_ID", "ZS_SLOPE_MEAN", "ZS_RELIEF"]].copy()
    terrain["PADDOCK_ID"] = terrain["PADDOCK_ID"].str.lower()

    df = beta.merge(canopy, on="PADDOCK_ID", how="inner").merge(terrain, on="PADDOCK_ID", how="inner")
    print(f"After joining beta+canopy+terrain: {len(df)} paddocks", flush=True)

    df["geometry"] = df["WKT"].apply(wkt_loads)
    gdf = gpd.GeoDataFrame(df, geometry="geometry", crs="EPSG:4326")
    gdf_3577 = gdf.to_crs("EPSG:3577")
    gdf["area_ha"] = gdf_3577.geometry.area / 10_000

    cand = gdf[
        (gdf["pct_canopy"] >= PCT_CANOPY_MIN) & (gdf["pct_canopy"] <= PCT_CANOPY_MAX) &
        (gdf["area_ha"] >= AREA_HA_MIN) & (gdf["area_ha"] <= AREA_HA_MAX) &
        gdf["ZS_SLOPE_MEAN"].notna()
    ].copy()
    print(f"After canopy%/area filters: {len(cand)} candidates", flush=True)

    slope_cutoff = cand["ZS_SLOPE_MEAN"].quantile(SLOPE_MAX_PCTILE)
    cand = cand[cand["ZS_SLOPE_MEAN"] <= slope_cutoff].copy()
    print(f"After keeping flatter half (slope <= {slope_cutoff:.3f}): {len(cand)} candidates", flush=True)

    if len(cand) < N_TARGET:
        raise SystemExit(f"Only {len(cand)} candidates survive filters, need {N_TARGET} -- loosen thresholds")

    # Spread across properties rather than clustering on a few farms: cap at most 1 paddock's
    # worth of oversampling per property by taking a stratified sample proportional to sqrt(count)
    # so no single large property dominates the pilot.
    rng = np.random.default_rng(0)
    cand["FARM_ID"] = cand["FARM_ID"].fillna("unknown")
    counts = cand.groupby("FARM_ID").size()
    weight = np.sqrt(counts)
    per_farm_quota = (weight / weight.sum() * N_TARGET).round().astype(int).clip(lower=1)

    picked = []
    for farm_id, quota in per_farm_quota.items():
        sub = cand[cand["FARM_ID"] == farm_id]
        n = min(quota, len(sub))
        picked.append(sub.sample(n=n, random_state=0))
    picked = pd.concat(picked)
    if len(picked) > N_TARGET:
        picked = picked.sample(n=N_TARGET, random_state=0)
    elif len(picked) < N_TARGET:
        remaining = cand[~cand["PADDOCK_ID"].isin(picked["PADDOCK_ID"])]
        picked = pd.concat([picked, remaining.sample(n=N_TARGET - len(picked), random_state=0)])

    print(f"\nSelected {len(picked)} pilot paddocks from {picked['FARM_ID'].nunique()} properties")
    print(picked[["pct_canopy", "area_ha", "ZS_SLOPE_MEAN", "ZS_RELIEF"]].describe())

    picked_out = picked[["PADDOCK_ID", "FARM_ID", "pct_canopy", "area_ha", "ZS_SLOPE_MEAN",
                          "ZS_RELIEF", "LATITUDE", "LONGITUDE", "geometry"]].copy()
    picked_gdf = gpd.GeoDataFrame(picked_out, geometry="geometry", crs="EPSG:4326")
    picked_gdf.to_file(OUT, driver="GPKG")
    picked_gdf.drop(columns="geometry").to_csv(OUT_CSV, index=False)
    print(f"\nWrote {OUT} and {OUT_CSV}", flush=True)


if __name__ == "__main__":
    main()
