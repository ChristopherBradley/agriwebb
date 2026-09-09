#!/usr/bin/env python3
"""
Revision 3, R022 (Block 0.5c). National directional-shelter exposure for all ~9,280 beta paddocks,
built from Global Canopy Height v2 directly (NOT indices_multi_layer -- R021 found its absolute
pixel-agreement against this project's own validated bearing field was 63.6%, short of the
pre-declared 90% bar, triggering this pre-registered fallback; see EXPERIMENT_TRACKER.md R021 and
EXPERIMENT_PLAN.md's Block 0.5c note).

Adapted directly from `compute_canopy_distance_zones.py` (the proven national-scale pattern already
run successfully for 8,932/9,280 paddocks against this same GCH v2 source -- same tile/footprint
lookup, same EPSG:3857->3577 buffer/reproject-small-window/distance-transform approach, same
GDAL_CACHEMAX fix for the RSS-growth-over-thousands-of-tiles bug, same oversized-paddock guard, same
checkpoint/resume design for the login node's hard 1800s CPU ulimit / PBS walltime budget). Adds a
per-pixel compass bearing (same method as `compute_pixel_canopy_distance.py`'s
`bearing_to_canopy_deg`: 0=N, 90=E, clockwise, from each pixel to its nearest canopy point) and
splits each paddock's non-canopy, <=160m-from-canopy area into two sectors instead of isotropic
distance bands:
  - shadow-free sector:  bearing in [135, 225] (nearest tree is due south of the pixel -- pixel is
    north of the tree; this is the side that is shadow-free essentially year-round for these
    paddocks, all at or south of the Tropic of Capricorn, per the shadow-distance pilot's Phase B3).
  - shadow-prone sector: bearing in [-45, 45] i.e. [315,360)+[0,45] (nearest tree is due north of the
    pixel -- the side cast shadow actually falls on).
The ±45deg half-widths intentionally match Phase B3's ANGULAR_TOLERANCE_DEG for consistency with the
already-run pilot analysis. 160m matches Block 1's original low-sun EVI plateau (Phase B1) and this
plan's B0.5c distance cap.

Output: output/experiment/data/paddock_directional_shelter.parquet -- one row per paddock:
  PADDOCK_ID, n_px_total, n_px_canopy, pct_canopy,
  pct_shadow_free_sheltered, pct_shadow_prone_sheltered  (both: % of paddock's non-canopy area that
    is BOTH within 160m of canopy AND in that sector -- the exposure variables Block 1' bins.)

Run in the shelterbelts conda env, as a PBS batch job (pbs_scripts/compute_directional_shelter_national.pbs)
given the ~9,280-paddock scale -- NOT interactively beyond a small --limit smoke test:
  conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
  python3 src/agriwebb/compute_directional_shelter_national.py [--limit N]
"""
import argparse
import gc
import os
import time
import warnings
from pathlib import Path

# Same fix as compute_canopy_distance_zones.py: without a cap, GDAL's block cache grows roughly
# unbounded across a run that opens thousands of distinct tile files one paddock at a time -- this
# killed that script's first PBS attempt (RSS hit 8.56GB against an 8GB request after ~2,600
# paddocks). Must be set before any GDAL/rasterio raster access.
os.environ["GDAL_CACHEMAX"] = "256"

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from rasterio.merge import merge
from rasterio.warp import calculate_default_transform, reproject
from scipy.ndimage import distance_transform_edt
from shapely.wkt import loads as wkt_loads

FOOTPRINTS = "/home/147/cb8590/tiles_global.geojson"
TILE_DIR = "/scratch/xe2/cb8590/Global_Canopy_Height_v2"
BETA_RECORDS = "/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_records_2026-08-26.csv"
OUT = "output/experiment/data/paddock_directional_shelter.parquet"

EQUAL_AREA = "EPSG:3577"
SRC_CRS = "EPSG:3857"
CANOPY_HEIGHT_M = 2
BUFFER_M = 250
TARGET_RES_M = 1.2
DIST_CAP_M = 160  # matches Phase B1's low-sun EVI plateau / this plan's B0.5c distance cap
ANGULAR_TOLERANCE_DEG = 45  # matches Phase B3's wedge width

MAX_DIAGONAL_M = 20_000  # same guard as compute_canopy_distance_zones.py -- excludes the rare
# genuine outlier paddock (a 47km-diagonal one caused the 2026-08-30 OOM there), not normal rangeland


def process_paddock(paddock_id, geom_wgs84, footprints_3857):
    geom_3577 = gpd.GeoSeries([geom_wgs84], crs="EPSG:4326").to_crs(EQUAL_AREA).iloc[0]
    minx, miny, maxx, maxy = geom_3577.bounds
    diagonal_m = ((maxx - minx) ** 2 + (maxy - miny) ** 2) ** 0.5
    if diagonal_m > MAX_DIAGONAL_M:
        return None, f"paddock_too_large_diag_{diagonal_m / 1000:.0f}km"

    buffered_3577 = geom_3577.buffer(BUFFER_M)
    buffered_3857 = gpd.GeoSeries([buffered_3577], crs=EQUAL_AREA).to_crs(SRC_CRS).iloc[0]

    hit = footprints_3857[footprints_3857.intersects(buffered_3857)]
    if hit.empty:
        return None, "no_candidate_tiles"
    paths = [f"{TILE_DIR}/{t}.tif" for t in hit["tile"]]

    srcs = [rasterio.open(p) for p in paths]
    try:
        mosaic, src_transform = merge(srcs, bounds=buffered_3857.bounds)
    finally:
        for s in srcs:
            s.close()
    if mosaic.size == 0 or mosaic.shape[1] == 0 or mosaic.shape[2] == 0:
        return None, "empty_mosaic_window"

    dst_transform, width, height = calculate_default_transform(
        SRC_CRS, EQUAL_AREA, mosaic.shape[2], mosaic.shape[1],
        *rasterio.transform.array_bounds(mosaic.shape[1], mosaic.shape[2], src_transform),
        resolution=TARGET_RES_M)
    if width <= 0 or height <= 0:
        return None, "degenerate_reproject_target"
    dst = np.zeros((height, width), dtype=np.uint8)
    reproject(source=mosaic[0], destination=dst, src_transform=src_transform, src_crs=SRC_CRS,
              dst_transform=dst_transform, dst_crs=EQUAL_AREA, resampling=Resampling.nearest)

    tree = dst > CANOPY_HEIGHT_M
    dist_px, nearest_idx = distance_transform_edt(~tree, return_indices=True)
    dist_m = dist_px * TARGET_RES_M

    # Compass bearing from each pixel to its nearest canopy point -- same convention as
    # compute_pixel_canopy_distance.py: 0=N, 90=E, clockwise. Raster is north-up (row++ = south,
    # col++ = east), built via calculate_default_transform with no rotation.
    row_idx, col_idx = np.indices(tree.shape)
    dy_north = -(nearest_idx[0] - row_idx)
    dx_east = nearest_idx[1] - col_idx
    bearing_deg = np.degrees(np.arctan2(dx_east, dy_north)) % 360

    paddock_mask = ~geometry_mask([geom_3577], out_shape=dst.shape, transform=dst_transform, invert=False)
    n_total = int(paddock_mask.sum())
    if n_total == 0:
        return None, "paddock_smaller_than_one_pixel"

    canopy_in_paddock = tree & paddock_mask
    n_canopy = int(canopy_in_paddock.sum())
    noncanopy_mask = paddock_mask & ~tree

    near = noncanopy_mask & (dist_m <= DIST_CAP_M)
    ang_from_north = np.abs(((bearing_deg - 180 + 180) % 360) - 180)  # 0 when bearing==180 (tree south)
    ang_from_south = np.abs(((bearing_deg - 0 + 180) % 360) - 180)    # 0 when bearing==0 (tree north)
    shadow_free = near & (ang_from_north <= ANGULAR_TOLERANCE_DEG)
    shadow_prone = near & (ang_from_south <= ANGULAR_TOLERANCE_DEG)

    result = {
        "PADDOCK_ID": paddock_id, "n_px_total": n_total, "n_px_canopy": n_canopy,
        "pct_canopy": 100 * n_canopy / n_total,
        "pct_shadow_free_sheltered": 100 * int(shadow_free.sum()) / n_total,
        "pct_shadow_prone_sheltered": 100 * int(shadow_prone.sum()) / n_total,
        "n_tiles": len(paths),
    }
    return result, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    warnings.filterwarnings("ignore", category=UserWarning)
    footprints = gpd.read_file(FOOTPRINTS)
    footprints_3857 = footprints.to_crs(SRC_CRS)

    beta = pd.read_csv(BETA_RECORDS)
    beta = beta.dropna(subset=["WKT"]).copy()
    beta["ENCRYPTED_PADDOCK_ID"] = beta["ENCRYPTED_PADDOCK_ID"].str.lower()
    if args.limit:
        beta = beta.iloc[:args.limit]
    print(f"{len(beta)} beta paddocks with WKT", flush=True)

    # Same resumability design as compute_canopy_distance_zones.py -- see that script's docstring
    # for the hard-1800s-CPU-ulimit rationale. Checkpoint + skip-done-on-restart.
    CHECKPOINT_EVERY = 200
    CPU_BUDGET_S = 13800  # ~10 min under a 4h PBS walltime

    done_ids = set()
    results = []
    if Path(OUT).exists():
        prior = pd.read_parquet(OUT)
        results = prior.to_dict("records")
        done_ids = set(prior["PADDOCK_ID"])
        print(f"Resuming: {len(done_ids)} paddocks already done from a prior run", flush=True)

    t_start = time.process_time()
    errors = {}
    n_new = 0
    stopped_early = False
    for i, row in enumerate(beta.itertuples(index=False)):
        if row.ENCRYPTED_PADDOCK_ID in done_ids:
            continue
        if time.process_time() - t_start > CPU_BUDGET_S:
            print(f"CPU budget ({CPU_BUDGET_S}s) reached, stopping early to save progress cleanly", flush=True)
            stopped_early = True
            break
        try:
            geom = wkt_loads(row.WKT)
        except Exception:
            errors["bad_wkt"] = errors.get("bad_wkt", 0) + 1
            continue
        if geom.is_empty or not geom.is_valid:
            errors["invalid_geom"] = errors.get("invalid_geom", 0) + 1
            continue
        try:
            res, err = process_paddock(row.ENCRYPTED_PADDOCK_ID, geom, footprints_3857)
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
            gc.collect()
            print(f"  checkpoint: {len(results)} total done ({n_new} new this run), "
                  f"cpu={time.process_time() - t_start:.0f}s, errors so far: {errors}", flush=True)

    pd.DataFrame(results).to_parquet(OUT, index=False)
    print(f"\n{'STOPPED EARLY (rerun this script to continue)' if stopped_early else 'FULLY DONE'}: "
          f"{len(results)}/{len(beta)} paddocks succeeded ({n_new} new this run)", flush=True)
    print("Errors this run:", errors, flush=True)
    if not stopped_early:
        out_df = pd.DataFrame(results)
        print(out_df[["pct_canopy", "pct_shadow_free_sheltered", "pct_shadow_prone_sheltered"]].describe(), flush=True)


if __name__ == "__main__":
    main()
