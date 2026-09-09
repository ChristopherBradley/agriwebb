#!/usr/bin/env python3
"""
Revision 3, R023 (Block 0.5d). Per-paddock tree-SOURCE typing for all ~9,280 beta paddocks, from the
sibling shelterbelts repo's national `indices_default_windmethod` output
(/scratch/xe2/cb8590/gch_v2_ag_indices/indices_default_windmethod/{region}_merged_shelter_categories.tif,
10m EPSG:3857, one pre-merged categorical raster per 2-degree lat/lon region -- unlike GCH v2's
213k-tile mosaic, no merge() step needed here). Feeds C2 (does deliberate linear shelterbelt vs.
remnant/core non-linear bush moderate the shelter-drought interaction).

Independent of R021's direction-sign gate -- that gate was about indices_multi_layer's compass
distance bands specifically; this uses indices_default_windmethod's shelter_categories encoding,
unaffected by that finding.

Value encoding (from shelterbelts' shelter_categories.py, windmethod variant -- NOT the MULTI_LAYER/
density variant, so sheltered farmland is coded 3X/4X by the actual sheltering tree's source, not the
generic 32/42): 30/40 = unsheltered grassland/cropland, 3D/4D for D in 3..9 = sheltered by tree source
digit D (3=Patch Edge, 4=Other Trees, 5=Gullies, 6=Ridges, 7=Roads, 8=Linear Patches, 9=Non-linear
Patches). C2's moderator of interest is digit 8 (linear/deliberate shelterbelt) vs digit 9
(non-linear/remnant bush).

Output: output/experiment/data/paddock_tree_source_typing.parquet -- one row per paddock:
  PADDOCK_ID, n_px_farmland, n_px_sheltered, pct_sheltered,
  pct_sheltered_linear, pct_sheltered_nonlinear  (both as % of n_px_farmland, i.e. comparable in
    scale to R022's pct_shadow_free_sheltered/pct_shadow_prone_sheltered)

Run in the shelterbelts conda env:
  conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
  python3 src/agriwebb/extract_tree_source_typing.py [--limit N]
"""
import argparse
import math
import os
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import geometry_mask
from shapely.wkt import loads as wkt_loads

BETA_RECORDS = "/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_records_2026-08-26.csv"
CATEGORIES_DIR = "/scratch/xe2/cb8590/gch_v2_ag_indices/indices_default_windmethod"
OUT = "output/experiment/data/paddock_tree_source_typing.parquet"

LINEAR_DIGIT = 8
NONLINEAR_DIGIT = 9
SHELTERED_DIGITS = set(range(3, 10))  # 3..9, matches _tree_source_labels in shelter_categories.py


def region_for_point(lon, lat):
    """Same lat_XX_lon_YYY 2-degree-tile convention as gch_region_methods.sh."""
    lat_tile = int(math.floor(abs(lat) / 2) * 2)
    lon_tile = int(math.floor(lon / 2) * 2)
    return f"lat_{lat_tile}_lon_{lon_tile}"


def process_paddock(paddock_id, geom_wgs84, geom_3857):
    lon, lat = geom_wgs84.centroid.x, geom_wgs84.centroid.y
    region = region_for_point(lon, lat)
    tif_path = os.path.join(CATEGORIES_DIR, f"{region}_merged_shelter_categories.tif")
    if not os.path.exists(tif_path):
        return None, f"no_tile_for_{region}"

    minx, miny, maxx, maxy = geom_3857.bounds
    with rasterio.open(tif_path) as src:
        win = rasterio.windows.from_bounds(minx, miny, maxx, maxy, transform=src.transform)
        win = win.round_offsets().round_lengths()
        if win.width <= 0 or win.height <= 0:
            return None, "degenerate_window"
        try:
            arr = src.read(1, window=win, boundless=True, fill_value=0)
        except Exception as e:
            return None, f"read_exception:{type(e).__name__}"
        win_transform = src.window_transform(win)

    if arr.size == 0:
        return None, "empty_window"

    mask = ~geometry_mask([geom_3857], out_shape=arr.shape, transform=win_transform, invert=False)
    n_total = int(mask.sum())
    if n_total == 0:
        return None, "paddock_smaller_than_one_pixel"

    vals = arr[mask]
    is_farmland = ((vals >= 30) & (vals < 50))
    n_farmland = int(is_farmland.sum())
    if n_farmland == 0:
        return None, "no_farmland_pixels"

    digit = np.where(vals >= 40, vals - 40, vals - 30)
    is_sheltered = is_farmland & np.isin(digit, list(SHELTERED_DIGITS))
    n_sheltered = int(is_sheltered.sum())
    n_linear = int((is_farmland & (digit == LINEAR_DIGIT)).sum())
    n_nonlinear = int((is_farmland & (digit == NONLINEAR_DIGIT)).sum())

    return {
        "PADDOCK_ID": paddock_id, "region": region,
        "n_px_farmland": n_farmland, "n_px_sheltered": n_sheltered,
        "pct_sheltered": 100 * n_sheltered / n_farmland,
        "pct_sheltered_linear": 100 * n_linear / n_farmland,
        "pct_sheltered_nonlinear": 100 * n_nonlinear / n_farmland,
    }, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    beta = pd.read_csv(BETA_RECORDS)
    beta = beta.dropna(subset=["WKT"]).copy()
    beta["ENCRYPTED_PADDOCK_ID"] = beta["ENCRYPTED_PADDOCK_ID"].str.lower()
    if args.limit:
        beta = beta.iloc[:args.limit]
    print(f"{len(beta)} beta paddocks with WKT", flush=True)

    CHECKPOINT_EVERY = 500
    CPU_BUDGET_S = 13800

    done_ids = set()
    results = []
    if Path(OUT).exists():
        prior = pd.read_parquet(OUT)
        results = prior.to_dict("records")
        done_ids = set(prior["PADDOCK_ID"])
        print(f"Resuming: {len(done_ids)} paddocks already done", flush=True)

    t_start = time.process_time()
    errors = {}
    n_new = 0
    stopped_early = False
    for row in beta.itertuples(index=False):
        if row.ENCRYPTED_PADDOCK_ID in done_ids:
            continue
        if time.process_time() - t_start > CPU_BUDGET_S:
            stopped_early = True
            break
        try:
            geom_wgs84 = wkt_loads(row.WKT)
        except Exception:
            errors["bad_wkt"] = errors.get("bad_wkt", 0) + 1
            continue
        if geom_wgs84.is_empty or not geom_wgs84.is_valid:
            errors["invalid_geom"] = errors.get("invalid_geom", 0) + 1
            continue
        geom_3857 = gpd.GeoSeries([geom_wgs84], crs="EPSG:4326").to_crs("EPSG:3857").iloc[0]
        try:
            res, err = process_paddock(row.ENCRYPTED_PADDOCK_ID, geom_wgs84, geom_3857)
        except Exception as e:
            err = f"exception:{type(e).__name__}"
            res = None
        if err:
            errors[err] = errors.get(err, 0) + 1
            continue
        results.append(res)
        n_new += 1
        if n_new % CHECKPOINT_EVERY == 0:
            pd.DataFrame(results).to_parquet(OUT, index=False)
            print(f"  checkpoint: {len(results)} total done ({n_new} new), "
                  f"cpu={time.process_time() - t_start:.0f}s, errors: {errors}", flush=True)

    pd.DataFrame(results).to_parquet(OUT, index=False)
    print(f"\n{'STOPPED EARLY (rerun to continue)' if stopped_early else 'FULLY DONE'}: "
          f"{len(results)}/{len(beta)} paddocks ({n_new} new)", flush=True)
    print("Errors this run:", errors, flush=True)
    if not stopped_early:
        print(pd.DataFrame(results)[["pct_sheltered", "pct_sheltered_linear", "pct_sheltered_nonlinear"]].describe(), flush=True)


if __name__ == "__main__":
    main()
