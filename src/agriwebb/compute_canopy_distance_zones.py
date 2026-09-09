#!/usr/bin/env python3
"""
Follow-up to B0.4's flagged contamination: builds a genuine distance-to-canopy exposure per
paddock from Meta DINOv3 Global Canopy Height v2 (/scratch/xe2/cb8590/Global_Canopy_Height_v2,
1.19m, EPSG:3857, uint8 height in metres) -- the SAME source the archived investigation's
extract_zonal_layer.py already used successfully for these paddocks' cover_pp10 (7,018/9,471
covered there). An earlier attempt at this used a different tree-cover source
(Nick_Aus_treecover_10m) that turned out to have sparse, non-national tile coverage -- 0/20
sampled paddocks matched. This one is the proven-working source for this exact paddock set.

Used only after explicit user sign-off -- EXPERIMENT_PLAN.md's Risks section flagged national
raster use as needing it.

CIBO's TSDM/fractional-cover product is a paddock-level ZONAL STATISTIC computed upstream of
Snowflake (confirmed from the source file name "zonal_stats_tsdm_polygon_..." in the schema
probe) -- there is no pixel-level TSDM to test "distance" against directly. What this script CAN
do instead: replace the crude paddock-aggregate cover_pp10 exposure with a spatially-aware one,
splitting each paddock's non-canopy area into distance-from-canopy bands. If B0.4's contamination
signature is a shadow/mixed-pixel retrieval artefact, it should be concentrated in the near-canopy
band and attenuate in the far band -- testable by re-running the B0.4-style diagnostic once per
band instead of once on aggregate cover_pp10.

PROJECTION HANDLING (same trap extract_zonal_layer.py already documented for this project): tiles
are EPSG:3857 (Web Mercator), where distances are latitude-distorted (~22% at -35 deg). Buffering
happens in EPSG:3577 (Australian Albers, equal-area metres); the small extracted window is then
reprojected 3857->3577 (not the other way -- reprojecting the whole 32768x32768 source tile would
be needlessly expensive) before the distance transform, so pixel distances are exact ground metres
rather than a cos(lat)-approximated correction.

Distance bands (metres, from nearest canopy pixel, pre-declared before rerunning any model): 0
(canopy itself), (0,20], (20,40], (40,80], (80,160], (160,+]. The 40/80m breakpoints straddle
CIBO's own 80m grid resolution -- a paddock pixel within ~40m of canopy could plausibly share an
80m CIBO cell with canopy (mixed-pixel risk); beyond 160m no canopy influence is plausible for any
reasonable shelterbelt height. Canopy threshold: height > 2m, matching the archived investigation's
own "cover_2m" convention (build_analysis_table.py).
"""
import gc
import os
import time
import warnings
from pathlib import Path

# Must be set before any GDAL/rasterio raster access. Without a cap, GDAL's block cache grows
# roughly unbounded across a long run that opens thousands of DISTINCT tile files (one paddock at
# a time, ~9,280 paddocks here) -- this killed the first PBS attempt (2026-08-30): RSS hit 8.56GB
# against an 8GB request after processing ~2,600 paddocks, growing steadily checkpoint to
# checkpoint, not spiking on any single large paddock. 256MB is generous for the tiny per-paddock
# windows this script actually reads.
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
OUT = "output/experiment/data/paddock_canopy_distance_zones.parquet"

EQUAL_AREA = "EPSG:3577"
SRC_CRS = "EPSG:3857"
CANOPY_HEIGHT_M = 2
BUFFER_M = 250
TARGET_RES_M = 1.2
BAND_EDGES = [0, 20, 40, 80, 160, np.inf]
BAND_NAMES = ["b_0_20", "b_20_40", "b_40_80", "b_80_160", "b_160_plus"]


MAX_DIAGONAL_M = 20_000  # cheap pre-raster-IO guard: a real cause of the 2026-08-30 PBS OOM was
# a single 47km-diagonal paddock -- at TARGET_RES_M=1.2, the float64 distance-transform array
# alone would need ~5.8GB. Normal paddocks here have <1km diagonal (75th pctile); this cap only
# excludes genuine outliers, not legitimate large rangeland paddocks (next-worst after the 47km
# one was 11km).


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

    # reproject the SMALL extracted window (not the source tile) 3857 -> 3577 for exact metres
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
    dist_px = distance_transform_edt(~tree)
    dist_m = dist_px * TARGET_RES_M

    paddock_mask = ~geometry_mask([geom_3577], out_shape=dst.shape, transform=dst_transform, invert=False)
    n_total = int(paddock_mask.sum())
    if n_total == 0:
        return None, "paddock_smaller_than_one_pixel"

    canopy_in_paddock = tree & paddock_mask
    n_canopy = int(canopy_in_paddock.sum())
    noncanopy_mask = paddock_mask & ~tree
    d = dist_m[noncanopy_mask]

    band_counts = {}
    for i, name in enumerate(BAND_NAMES):
        lo, hi = BAND_EDGES[i], BAND_EDGES[i + 1]
        band_counts[name] = int(((d > lo) & (d <= hi)).sum())

    result = {
        "PADDOCK_ID": paddock_id, "n_px_total": n_total, "n_px_canopy": n_canopy,
        "pct_canopy": 100 * n_canopy / n_total,
        **{f"pct_{k}": 100 * v / n_total for k, v in band_counts.items()},
        "n_tiles": len(paths),
    }
    return result, None


def main():
    warnings.filterwarnings("ignore", category=UserWarning)
    footprints = gpd.read_file(FOOTPRINTS)
    footprints_3857 = footprints.to_crs(SRC_CRS)

    beta = pd.read_csv(BETA_RECORDS)
    beta = beta.dropna(subset=["WKT"]).copy()
    beta["ENCRYPTED_PADDOCK_ID"] = beta["ENCRYPTED_PADDOCK_ID"].str.lower()
    print(f"{len(beta)} beta paddocks with WKT", flush=True)

    # RESUMABLE: this environment enforces a hard 1800s CPU-time ulimit per process (cannot be
    # raised -- confirmed via `ulimit -Ht`), which silently kills a long-running job partway
    # through (masked by a `| tee` pipeline's own exit code 0 -- no traceback, no flushed output).
    # Checkpoint to OUT every CHECKPOINT_EVERY paddocks and skip already-done IDs on restart, so
    # this script can just be re-invoked repeatedly until it reports fully done.
    CHECKPOINT_EVERY = 200
    # 1650s was tuned for the gadi LOGIN node's hard 1800s CPU ulimit (`ulimit -Ht`) -- this script
    # is meant to run as a PBS batch job instead (pbs_scripts/compute_canopy_distance_zones.pbs),
    # where that ulimit doesn't apply; budget here just needs to stay under the PBS walltime, with
    # checkpointing kept as a resumability safety net rather than the primary mechanism.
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
        print(out_df[["pct_canopy"] + [f"pct_{n}" for n in BAND_NAMES]].describe(), flush=True)


if __name__ == "__main__":
    main()
