#!/usr/bin/env python3
"""
Shadow-distance experiment, Phase A/B geometry step. For each pilot paddock's downloaded
Sentinel-2 grid (output/experiment/data/../sentinel2/{PADDOCK_ID}.nc, 10m EPSG:3857), builds a
matching per-pixel distance-to-nearest-canopy raster from Global Canopy Height v2, using the exact
same fine-resolution/exact-ground-metres approach as compute_canopy_distance_zones.py (1.2m target
res, buffer+distance-transform done in equal-area EPSG:3577, NOT a cos(lat) approximation on
EPSG:3857 -- see that script's docstring for why). The fine distance raster is then downsampled
onto the paddock's actual S2 pixel grid (read from the .nc, not recomputed, to guarantee exact
alignment with datacube's own grid snapping) using MIN resampling, so each 10m S2 cell gets the
distance to the closest canopy point anywhere near it, not just its center.

Also records each S2 pixel's canopy height (nearest-canopy-pixel's height, for the Phase B
predicted-shadow-length calculation) and whether the pixel itself is canopy.

Run in the shelterbelts conda env (needs rasterio/geopandas/rioxarray, not the DEA module):
  conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
  python3 src/agriwebb/compute_pixel_canopy_distance.py
"""
import os
import time
import warnings
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
import shapely.geometry as sgeom
import xarray as xr
from rasterio.enums import Resampling
from rasterio.merge import merge
from rasterio.warp import calculate_default_transform, reproject
from scipy.ndimage import distance_transform_edt

os.environ.setdefault("GDAL_CACHEMAX", "256")

FOOTPRINTS = "/home/147/cb8590/tiles_global.geojson"
TILE_DIR = "/scratch/xe2/cb8590/Global_Canopy_Height_v2"
S2_DIR = "/scratch/xe2/cb8590/agriwebb_shadow_pilot/sentinel2"
GPKG = "output/experiment/data/shadow_pilot_paddocks.gpkg"
OUTDIR = "/scratch/xe2/cb8590/agriwebb_shadow_pilot/canopy_distance"

EQUAL_AREA = "EPSG:3577"
SRC_CRS = "EPSG:3857"
CANOPY_HEIGHT_M = 2
FINE_RES_M = 1.2
FINE_BUFFER_M = 300  # a bit more than the 250m S2 download buffer, so edge S2 pixels still have
# a full fine-resolution neighbourhood to search for the nearest canopy pixel


def build_fine_distance_and_height(geom_3577, footprints_3857):
    minx, miny, maxx, maxy = geom_3577.bounds
    buffered_3577_bounds = (minx - FINE_BUFFER_M, miny - FINE_BUFFER_M,
                             maxx + FINE_BUFFER_M, maxy + FINE_BUFFER_M)
    box_3577 = sgeom.box(*buffered_3577_bounds)
    box_3857 = gpd.GeoSeries([box_3577], crs=EQUAL_AREA).to_crs(SRC_CRS).iloc[0]

    hit = footprints_3857[footprints_3857.intersects(box_3857)]
    if hit.empty:
        return None, None, None, "no_candidate_tiles"
    paths = [f"{TILE_DIR}/{t}.tif" for t in hit["tile"]]

    srcs = [rasterio.open(p) for p in paths]
    try:
        mosaic, src_transform = merge(srcs, bounds=box_3857.bounds)
    finally:
        for s in srcs:
            s.close()
    if mosaic.size == 0 or mosaic.shape[1] == 0 or mosaic.shape[2] == 0:
        return None, None, None, "empty_mosaic_window"

    dst_transform, width, height = calculate_default_transform(
        SRC_CRS, EQUAL_AREA, mosaic.shape[2], mosaic.shape[1],
        *rasterio.transform.array_bounds(mosaic.shape[1], mosaic.shape[2], src_transform),
        resolution=FINE_RES_M)
    if width <= 0 or height <= 0:
        return None, None, None, "degenerate_reproject_target"
    dst = np.zeros((height, width), dtype=np.uint8)
    reproject(source=mosaic[0], destination=dst, src_transform=src_transform, src_crs=SRC_CRS,
              dst_transform=dst_transform, dst_crs=EQUAL_AREA, resampling=Resampling.nearest)

    tree = dst > CANOPY_HEIGHT_M
    dist_px, nearest_idx = distance_transform_edt(~tree, return_indices=True)
    dist_m = (dist_px * FINE_RES_M).astype(np.float32)
    dist_m[tree] = 0.0

    # nearest-canopy-pixel height: for every non-canopy pixel, look up dst at the nearest tree
    # pixel found by the same EDT (return_indices gives the coordinates of that nearest pixel)
    height_m = dst[nearest_idx[0], nearest_idx[1]].astype(np.float32)
    height_m[tree] = dst[tree].astype(np.float32)

    # Compass bearing (0=N, 90=E, clockwise) from each pixel to its nearest canopy point --
    # needed for the Phase B test of whether a pixel sits in the sun-predicted shadow direction.
    # Raster is north-up/east-right (built via calculate_default_transform, no rotation), so row++
    # is south and col++ is east.
    row_idx, col_idx = np.indices(tree.shape)
    dy_north = -(nearest_idx[0] - row_idx)
    dx_east = nearest_idx[1] - col_idx
    bearing_deg = (np.degrees(np.arctan2(dx_east, dy_north)) % 360).astype(np.float32)
    bearing_deg[tree] = np.nan  # undefined on canopy itself

    return dist_m, height_m, bearing_deg, (dst_transform, EQUAL_AREA, dst.shape), None


def resample_to_s2_grid(fine_array, fine_transform, fine_crs, fine_shape, s2_x, s2_y, resampling):
    """Reproject a fine EPSG:3577 raster onto the target S2 EPSG:3857 pixel centers (min/nearest)."""
    res_x = float(s2_x[1] - s2_x[0])
    res_y = float(s2_y[1] - s2_y[0])  # negative, y descends
    dst_transform = rasterio.transform.from_origin(
        float(s2_x[0]) - res_x / 2, float(s2_y[0]) - res_y / 2, res_x, -res_y)
    dst = np.full((len(s2_y), len(s2_x)), np.nan, dtype=np.float32)
    reproject(source=fine_array, destination=dst,
              src_transform=fine_transform, src_crs=fine_crs,
              dst_transform=dst_transform, dst_crs=SRC_CRS, resampling=resampling)
    return dst


def process_paddock(paddock_id, geom_wgs84, footprints_3857):
    outpath = os.path.join(OUTDIR, f"{paddock_id}.nc")
    if os.path.exists(outpath):
        return "already_done"
    s2path = os.path.join(S2_DIR, f"{paddock_id}.nc")
    if not os.path.exists(s2path):
        return "no_s2_data_yet"

    s2 = xr.open_dataset(s2path)
    geom_3577 = gpd.GeoSeries([geom_wgs84], crs="EPSG:4326").to_crs(EQUAL_AREA).iloc[0]

    dist_m, height_m, bearing_deg, fine_meta, err = build_fine_distance_and_height(geom_3577, footprints_3857)
    if err:
        return err
    fine_transform, fine_crs, fine_shape = fine_meta

    dist_s2 = resample_to_s2_grid(dist_m, fine_transform, fine_crs, fine_shape,
                                   s2["x"].values, s2["y"].values, Resampling.min)
    height_s2 = resample_to_s2_grid(height_m, fine_transform, fine_crs, fine_shape,
                                     s2["x"].values, s2["y"].values, Resampling.nearest)
    # nearest-neighbour only: bearing isn't meaningfully averaged/minned, so this reads the fine
    # pixel closest to each S2 cell's center rather than the one Resampling.min above actually
    # picked -- an approximation, fine given Phase B uses a wide angular tolerance wedge, not
    # exact degrees.
    bearing_s2 = resample_to_s2_grid(bearing_deg, fine_transform, fine_crs, fine_shape,
                                      s2["x"].values, s2["y"].values, Resampling.nearest)

    out = xr.Dataset(
        {"dist_to_canopy_m": (("y", "x"), dist_s2), "nearest_canopy_height_m": (("y", "x"), height_s2),
         "bearing_to_canopy_deg": (("y", "x"), bearing_s2)},
        coords={"y": s2["y"].values, "x": s2["x"].values},
    )
    out.attrs["paddock_id"] = paddock_id
    Path(OUTDIR).mkdir(parents=True, exist_ok=True)
    out.to_netcdf(outpath)
    return "done"


def main():
    warnings.filterwarnings("ignore", category=UserWarning)
    footprints = gpd.read_file(FOOTPRINTS).to_crs(SRC_CRS)
    gdf = gpd.read_file(GPKG)

    counts = {}
    t0 = time.time()
    for _, row in gdf.iterrows():
        status = process_paddock(row["PADDOCK_ID"], row.geometry, footprints)
        counts[status] = counts.get(status, 0) + 1

    print(f"Done in {time.time() - t0:.0f}s: {counts}", flush=True)


if __name__ == "__main__":
    main()
