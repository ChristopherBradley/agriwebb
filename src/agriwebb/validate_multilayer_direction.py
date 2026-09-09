#!/usr/bin/env python3
"""
Revision 3, R021 (blocking gate for Block 0.5c/d and all of Block 1'). Cross-validates
indices_multi_layer's compass-direction convention (shelter_N.tif / shelter_S.tif, produced by the
sibling shelterbelts repo's shelter_categories.py, wind_method=MULTI_LAYER) against this project's
own already-validated per-pixel geometry (bearing_to_canopy_deg from
compute_pixel_canopy_distance.py, whose correctness was already confirmed indirectly -- its use in
analyze_shadow_distance.py's Phase B2/B3 produced results in the physically-predicted direction after
one bearing-sign bug was caught and fixed on 2026-09-01).

This project's own code reading of shelter_categories.py's compute_distance_to_tree_TH() (which
compass-direction label corresponds to which xarray .shift() sign) produced two different answers on
two different read-throughs in the same design session -- exactly the class of easy-to-get-backwards
bug already caught once in this pipeline (Phase B2). Rather than trust a third manual derivation,
this script settles it empirically: for pixels where the pilot's own nearest-tree bearing is tightly
north (~180 deg, tree to the pixel's south) or tightly south (~0 deg, tree to the pixel's north), and
the nearest tree is close enough that indices_multi_layer's per-direction search would very likely
find that same tree, check which of shelter_N/shelter_S is reliably nonzero in each case. Whichever
pairing is consistent determines the true convention; report the winning pairing's pixel-level
agreement rate. Requires >=90% agreement (pre-declared in EXPERIMENT_PLAN.md's Revision 3 addendum)
to trust indices_multi_layer at national scale in Block 0.5c/d.

Inputs (no new pull -- reuses the 30-paddock shadow pilot's already-computed outputs):
  output/experiment/data/shadow_pilot_paddocks.gpkg
  /scratch/xe2/cb8590/agriwebb_shadow_pilot/canopy_distance/{PADDOCK_ID}.nc  (bearing_to_canopy_deg, dist_to_canopy_m, 10m EPSG:3857)
  /scratch/xe2/cb8590/gch_v2_ag_indices/indices_multi_layer/{region}_merged_shelter_{N,S}.tif        (10m EPSG:3857)

Output: output/experiment/data/r021_direction_validation.json, .csv (per-paddock + pooled agreement)

Run in the shelterbelts conda env:
  conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
  python3 src/agriwebb/validate_multilayer_direction.py [--limit N]
"""
import argparse
import glob
import json
import math
import os

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import xarray as xr
from rasterio.windows import from_bounds

GPKG = "output/experiment/data/shadow_pilot_paddocks.gpkg"
CANOPY_DIR = "/scratch/xe2/cb8590/agriwebb_shadow_pilot/canopy_distance"
MULTI_LAYER_DIR = "/scratch/xe2/cb8590/gch_v2_ag_indices/indices_multi_layer"
OUT_JSON = "output/experiment/data/r021_direction_validation.json"
OUT_CSV = "output/experiment/data/r021_direction_validation_per_paddock.csv"

BEARING_TOLERANCE_DEG = 15  # tight wedge around due-N (180) / due-S (0) bearings
MAX_TIGHT_DIST_M = 60       # only use pixels close enough that MULTI_LAYER's directional search
                              # (capped well beyond this) would very likely resolve to the SAME
                              # nearest tree the pilot's own geometry already found
AGREEMENT_BAR = 0.90         # pre-declared in EXPERIMENT_PLAN.md Revision 3


def region_for_point(lon, lat):
    """Same lat_XX_lon_YYY 2-degree-tile convention as the shelterbelts repo's gch_region_methods.sh."""
    lat_tile = int(math.floor(abs(lat) / 2) * 2)
    lon_tile = int(math.floor(lon / 2) * 2)
    return f"lat_{lat_tile}_lon_{lon_tile}"


def read_window_matching(tif_path, s2_x, s2_y):
    """Read the MULTI_LAYER band on exactly the S2 pixel grid's bounds (same 10m/EPSG:3857 grid,
    so a direct window read + nearest align is sufficient -- no reprojection needed)."""
    res_x = float(s2_x[1] - s2_x[0])
    res_y = float(s2_y[1] - s2_y[0])
    left, right = float(s2_x[0]) - res_x / 2, float(s2_x[-1]) + res_x / 2
    top, bottom = float(s2_y[0]) - res_y / 2, float(s2_y[-1]) + res_y / 2
    with rasterio.open(tif_path) as src:
        win = from_bounds(left, bottom, right, top, transform=src.transform)
        arr = src.read(1, window=win, out_shape=(len(s2_y), len(s2_x)),
                       resampling=rasterio.enums.Resampling.nearest, boundless=True, fill_value=0)
    return arr


def process_paddock(pid, lon, lat):
    cd_path = os.path.join(CANOPY_DIR, f"{pid}.nc")
    if not os.path.exists(cd_path):
        return None, "no_canopy_distance_data"

    region = region_for_point(lon, lat)
    n_tif = os.path.join(MULTI_LAYER_DIR, f"{region}_merged_shelter_N.tif")
    s_tif = os.path.join(MULTI_LAYER_DIR, f"{region}_merged_shelter_S.tif")
    if not (os.path.exists(n_tif) and os.path.exists(s_tif)):
        return None, f"no_multi_layer_tiles_for_{region}"

    cd = xr.open_dataset(cd_path)
    bearing = cd["bearing_to_canopy_deg"].values
    dist = cd["dist_to_canopy_m"].values
    s2_x, s2_y = cd["x"].values, cd["y"].values
    cd.close()

    shelter_n = read_window_matching(n_tif, s2_x, s2_y)
    shelter_s = read_window_matching(s_tif, s2_x, s2_y)

    tight = (dist > 0) & (dist <= MAX_TIGHT_DIST_M)
    ang_from_180 = np.abs(((bearing - 180 + 180) % 360) - 180)
    ang_from_0 = np.abs(((bearing - 0 + 180) % 360) - 180)
    pixel_north_of_tree = tight & (ang_from_180 <= BEARING_TOLERANCE_DEG)  # bearing~180: tree south, pixel north
    pixel_south_of_tree = tight & (ang_from_0 <= BEARING_TOLERANCE_DEG)    # bearing~0: tree north, pixel south

    n_north = int(pixel_north_of_tree.sum())
    n_south = int(pixel_south_of_tree.sum())
    if n_north == 0 and n_south == 0:
        return None, "no_tight_bearing_pixels"

    row = {
        "PADDOCK_ID": pid, "region": region,
        "n_pixel_north_of_tree": n_north, "n_pixel_south_of_tree": n_south,
        # Hypothesis A: shelter_N nonzero <=> pixel is north of tree (tree to its south)
        "A_north_hit": float((shelter_n[pixel_north_of_tree] > 0).mean()) if n_north else np.nan,
        "A_south_hit": float((shelter_s[pixel_south_of_tree] > 0).mean()) if n_south else np.nan,
        # Hypothesis B (reversed): shelter_S nonzero <=> pixel is north of tree
        "B_north_hit": float((shelter_s[pixel_north_of_tree] > 0).mean()) if n_north else np.nan,
        "B_south_hit": float((shelter_n[pixel_south_of_tree] > 0).mean()) if n_south else np.nan,
    }
    return row, "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    gdf = gpd.read_file(GPKG)
    gdf_wgs84 = gdf.to_crs(4326)
    if args.limit:
        gdf = gdf.iloc[:args.limit]
        gdf_wgs84 = gdf_wgs84.iloc[:args.limit]

    rows, statuses = [], {}
    for (_, r), (_, r84) in zip(gdf.iterrows(), gdf_wgs84.iterrows()):
        pid = r["PADDOCK_ID"]
        c = r84.geometry.centroid
        row, status = process_paddock(pid, c.x, c.y)
        statuses[status] = statuses.get(status, 0) + 1
        if row:
            rows.append(row)
        print(f"{pid}: {status}", flush=True)

    if not rows:
        print(f"No usable paddocks. Status counts: {statuses}", flush=True)
        return

    df = pd.DataFrame(rows)
    df.to_csv(OUT_CSV, index=False)

    # Pool weighted by pixel counts, not paddock-average, so a few pixel-rich paddocks don't get
    # diluted by many pixel-poor ones.
    def weighted(hit_col, n_col):
        w = df[n_col].sum()
        return float((df[hit_col] * df[n_col]).sum() / w) if w > 0 else np.nan

    A_north = weighted("A_north_hit", "n_pixel_north_of_tree")
    A_south = weighted("A_south_hit", "n_pixel_south_of_tree")
    B_north = weighted("B_north_hit", "n_pixel_north_of_tree")
    B_south = weighted("B_south_hit", "n_pixel_south_of_tree")
    n_north_total = int(df["n_pixel_north_of_tree"].sum())
    n_south_total = int(df["n_pixel_south_of_tree"].sum())
    A_agreement = weighted_pooled = ((A_north * n_north_total + A_south * n_south_total)
                                      / (n_north_total + n_south_total))
    B_agreement = ((B_north * n_north_total + B_south * n_south_total)
                   / (n_north_total + n_south_total))

    winner = "A" if A_agreement >= B_agreement else "B"
    winner_agreement = max(A_agreement, B_agreement)
    interpretation = (
        "shelter_N.tif = distance to a sheltering tree SOUTH of the pixel (pixel is north of tree, "
        "the shadow-free-most-of-the-year side); shelter_S.tif = distance to a tree NORTH of the "
        "pixel (pixel is south of tree, shadow-prone side)."
        if winner == "A" else
        "shelter_S.tif = distance to a sheltering tree SOUTH of the pixel (pixel is north of tree, "
        "shadow-free side); shelter_N.tif = distance to a tree NORTH of the pixel (shadow-prone side) "
        "-- i.e. the band names are the OPPOSITE of the naive reading."
    )

    summary = {
        "n_paddocks_used": len(df), "status_counts": statuses,
        "n_tight_pixels_north_of_tree": n_north_total, "n_tight_pixels_south_of_tree": n_south_total,
        "hypothesis_A_agreement": A_agreement, "hypothesis_B_agreement": B_agreement,
        "A_north_hit_rate": A_north, "A_south_hit_rate": A_south,
        "B_north_hit_rate": B_north, "B_south_hit_rate": B_south,
        "winner": winner, "winner_agreement": winner_agreement,
        "passes_90pct_bar": winner_agreement >= AGREEMENT_BAR,
        "interpretation": interpretation,
        "shadow_free_band": "shelter_N" if winner == "A" else "shelter_S",
        "shadow_prone_band": "shelter_S" if winner == "A" else "shelter_N",
    }
    with open(OUT_JSON, "w") as f:
        json.dump(summary, f, indent=2)

    print("\n=== R021 result ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
