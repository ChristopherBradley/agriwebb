#!/usr/bin/env python3
"""
Shadow-distance experiment, analysis. Combines each pilot paddock's Sentinel-2 EVI/NDVI
(sentinel2/{PADDOCK_ID}.nc), its per-pixel canopy-distance/height/bearing grid
(canopy_distance/{PADDOCK_ID}.nc), and the per-scene solar geometry
(shadow_pilot_solar_geometry.parquet) into one long pixel-scene table, then runs both phases of the
design from EXPERIMENT_PLAN.md's Idea-N follow-up:

Phase A -- isotropic decay curve: bin EVI by distance-to-canopy (pooled across all
paddocks/scenes), see how far out the index takes to reach its far-field plateau.

Phase B -- shadow-vs-biology diagnostic: cast shadow is fully predicted by physics
(shadow_length = canopy_height / tan(solar_elevation), pointing along shadow_direction_deg).
A real microclimate/shelter effect has no reason to track the sun. Three tests:
  (B1) seasonal-rotation: split scenes into low-sun (bottom tercile solar elevation, long
       predicted shadows) vs high-sun (top tercile, short predicted shadows) and compare each
       group's isotropic decay curve on the SAME pixels/trees -- a shadow effect should reach much
       farther in the low-sun group; a biology effect should look similar in both.
  (B2) per-scene directional test: within each scene, split non-canopy pixels into "in predicted
       shadow wedge" (bearing_to_canopy within ANGULAR_TOLERANCE of the sun's azimuth, i.e.
       shadow_dir+180 -- pixel->tree bearing points back toward the sun when the pixel sits on the
       tree's far (shadow) side -- AND within predicted shadow length) vs "same distance, not in
       the wedge" -- a shadow effect should show a much bigger EVI drop in-wedge; a biology effect
       should be roughly isotropic (similar in and out of wedge).
  (B3) fixed-compass test, pooled across ALL scenes/seasons (no per-scene solar geometry): all 30
       pilot paddocks sit south of the Tropic of Capricorn, so the sun is in the northern sky for
       essentially the whole year -- shadows fall predominantly south of a tree. Pixels that sit
       NORTH of their nearest tree (bearing_to_canopy_deg ~180, tree->pixel points north) are
       therefore shadow-free most of the year regardless of season; pixels SOUTH of their nearest
       tree (bearing_to_canopy_deg ~0) are the shadow-prone side. Compares each group's isotropic
       decay curve. This is a cheaper, season-agnostic complement to B2: if a real shelter effect
       persists on the north-of-tree side (which the sun almost never reaches), that's much
       stronger evidence for genuine microclimate benefit than the per-scene wedge test alone.

Run in the shelterbelts conda env:
  conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
  python3 src/agriwebb/analyze_shadow_distance.py
"""
import os

import numpy as np
import pandas as pd
import xarray as xr

S2_DIR = "/scratch/xe2/cb8590/agriwebb_shadow_pilot/sentinel2"
CANOPY_DIR = "/scratch/xe2/cb8590/agriwebb_shadow_pilot/canopy_distance"
SOLAR = "output/experiment/data/shadow_pilot_solar_geometry.parquet"
OUT_LONG = "output/experiment/data/shadow_pixel_scene_long.parquet"
OUT_SUMMARY = "output/experiment/data/shadow_distance_summary.json"

DIST_BINS = [0, 10, 20, 30, 40, 60, 80, 120, 160, 250, np.inf]
DIST_LABELS = ["0-10", "10-20", "20-30", "30-40", "40-60", "60-80", "80-120", "120-160", "160-250", "250+"]
ANGULAR_TOLERANCE_DEG = 45
MAX_PLAUSIBLE_SHADOW_M = 200  # caps absurd predictions at near-zero sun elevation


def build_long_table(max_paddocks=None):
    solar = pd.read_parquet(SOLAR)
    solar["time"] = pd.to_datetime(solar["time"])

    paddock_ids = sorted(f[:-3] for f in os.listdir(CANOPY_DIR) if f.endswith(".nc"))
    if max_paddocks:
        paddock_ids = paddock_ids[:max_paddocks]
    print(f"{len(paddock_ids)} paddocks with both S2 and canopy-distance data", flush=True)

    frames = []
    for pid in paddock_ids:
        s2 = xr.open_dataset(os.path.join(S2_DIR, f"{pid}.nc"))
        cd = xr.open_dataset(os.path.join(CANOPY_DIR, f"{pid}.nc"))
        # cd may be on a slightly different grid than s2 if s2 was re-downloaded after cd was
        # built; align defensively rather than assume identical coords.
        cd = cd.reindex_like(s2[["evi"]].isel(time=0), method="nearest", tolerance=1.0)

        evi = s2["evi"].values  # (time, y, x)
        dist = cd["dist_to_canopy_m"].values  # (y, x)
        height = cd["nearest_canopy_height_m"].values
        bearing = cd["bearing_to_canopy_deg"].values

        non_canopy = dist > 0
        if not non_canopy.any():
            continue
        yy, xx = np.where(non_canopy)
        times = pd.to_datetime(s2["time"].values)

        pad_solar = solar[solar["PADDOCK_ID"] == pid].set_index("time")
        pad_solar = pad_solar.reindex(times)  # align to this paddock's actual scene timestamps
        if pad_solar["solar_elevation_deg"].isna().any():
            missing = int(pad_solar["solar_elevation_deg"].isna().sum())
            print(f"  {pid}: {missing}/{len(times)} scenes missing solar geometry, dropping those", flush=True)

        for ti in range(len(times)):
            elev = pad_solar["solar_elevation_deg"].iloc[ti]
            shadow_dir = pad_solar["shadow_direction_deg"].iloc[ti]
            if pd.isna(elev):
                continue
            evi_t = evi[ti, yy, xx]
            valid = np.isfinite(evi_t)
            if not valid.any():
                continue
            d, h, b, e = dist[yy, xx][valid], height[yy, xx][valid], bearing[yy, xx][valid], evi_t[valid]

            pred_shadow_len = np.clip(h / np.tan(np.radians(max(elev, 1.0))), 0, MAX_PLAUSIBLE_SHADOW_M)
            # A shadowed pixel sits where tree->pixel bearing == shadow_dir, i.e. pixel->tree
            # bearing (b) == shadow_dir + 180 (the sun's azimuth) -- NOT shadow_dir itself, which
            # is the tree->pixel direction. Comparing b to shadow_dir directly (pre-2026-09-01)
            # selected the sunward side of each tree instead of the shadow side.
            sun_dir = (shadow_dir + 180) % 360
            ang_diff = np.abs(((b - sun_dir + 180) % 360) - 180)
            in_wedge = (ang_diff <= ANGULAR_TOLERANCE_DEG) & (d <= pred_shadow_len)

            frames.append(pd.DataFrame({
                "PADDOCK_ID": pid, "time": times[ti], "dist_m": d, "canopy_height_m": h,
                "bearing_to_canopy_deg": b, "evi": e, "solar_elevation_deg": elev,
                "pred_shadow_len_m": pred_shadow_len, "in_shadow_wedge": in_wedge,
            }))
        s2.close()
        cd.close()

    long_df = pd.concat(frames, ignore_index=True)
    long_df["dist_bin"] = pd.cut(long_df["dist_m"], DIST_BINS, labels=DIST_LABELS, right=True)
    long_df.to_parquet(OUT_LONG, index=False)
    print(f"Long table: {len(long_df):,} pixel-scene rows -> {OUT_LONG}", flush=True)
    return long_df


def phase_a_decay_curve(long_df):
    print("\n=== Phase A: isotropic EVI-vs-distance decay curve (pooled) ===")
    curve = long_df.groupby("dist_bin", observed=True)["evi"].agg(["mean", "std", "count"])
    print(curve)
    return curve


def phase_b1_seasonal_rotation(long_df):
    print("\n=== Phase B1: low-sun vs high-sun decay curve (same pixels, different scenes) ===")
    terciles = long_df["solar_elevation_deg"].quantile([1 / 3, 2 / 3])
    low = long_df[long_df["solar_elevation_deg"] <= terciles.iloc[0]]
    high = long_df[long_df["solar_elevation_deg"] >= terciles.iloc[1]]
    low_curve = low.groupby("dist_bin", observed=True)["evi"].agg(["mean", "count"])
    high_curve = high.groupby("dist_bin", observed=True)["evi"].agg(["mean", "count"])
    print(f"Low-sun tercile (elevation <= {terciles.iloc[0]:.1f} deg, long predicted shadows):")
    print(low_curve)
    print(f"\nHigh-sun tercile (elevation >= {terciles.iloc[1]:.1f} deg, short predicted shadows):")
    print(high_curve)
    return low_curve, high_curve


def phase_b2_directional(long_df):
    print("\n=== Phase B2: in-shadow-wedge vs same-distance-out-of-wedge ===")
    near = long_df[long_df["dist_m"] <= long_df["pred_shadow_len_m"] * 1.5]
    grp = near.groupby(["dist_bin", "in_shadow_wedge"], observed=True)["evi"].agg(["mean", "count"])
    print(grp)
    return grp


def phase_b3_fixed_compass(long_df):
    print("\n=== Phase B3: fixed compass sector (pooled across all seasons, no per-scene solar geometry) ===")
    b = long_df["bearing_to_canopy_deg"]
    ang_from_north = np.abs(((b - 180 + 180) % 360) - 180)  # 0 when bearing==180 (tree due south)
    ang_from_south = np.abs(((b - 0 + 180) % 360) - 180)    # 0 when bearing==0 (tree due north)
    sector = np.select(
        [ang_from_north <= ANGULAR_TOLERANCE_DEG, ang_from_south <= ANGULAR_TOLERANCE_DEG],
        ["pixel_north_of_tree_shadow_free", "pixel_south_of_tree_shadow_prone"],
        default="east_west_excluded",
    )
    grp = (long_df.assign(sector=sector)
           .query("sector != 'east_west_excluded'")
           .groupby(["dist_bin", "sector"], observed=True)["evi"].agg(["mean", "count"]))
    print(grp)
    return grp


def main():
    long_df = build_long_table()
    curve = phase_a_decay_curve(long_df)
    low_curve, high_curve = phase_b1_seasonal_rotation(long_df)
    wedge_grp = phase_b2_directional(long_df)
    compass_grp = phase_b3_fixed_compass(long_df)

    summary = {
        "n_pixel_scene_rows": len(long_df),
        "n_paddocks": long_df["PADDOCK_ID"].nunique(),
        "phase_a_decay_curve": curve.reset_index().to_dict("records"),
        "phase_b3_fixed_compass": compass_grp.reset_index().to_dict("records"),
    }
    pd.Series(summary).to_json(OUT_SUMMARY)
    print(f"\nSummary written to {OUT_SUMMARY}", flush=True)


if __name__ == "__main__":
    main()
