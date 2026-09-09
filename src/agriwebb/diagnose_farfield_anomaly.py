#!/usr/bin/env python3
"""
Revision 3, R020 (far-field anomaly diagnosis, leave-one-paddock-out part only -- the
terrain-correlation part of R020 is BLOCKED pending a fresh Snowflake/Duo session with the user
actively available, per agriwebb-duo-discipline memory: never attempt an unattended Duo-gated pull.
BETA_PADDOCK_TERRAIN has not yet been pulled for this pilot's specific 30 paddocks).

The shadow-distance pilot's Phase B3 (analyze_shadow_distance.py) found the north-of-tree vs
south-of-tree EVI gap re-opens to +0.03-0.045 beyond 160m distance-to-canopy -- too far for
physically plausible cast shadow at this pilot's canopy heights (Phase B1's low-sun plateau tops out
around 120-160m). This script checks whether that far-field pattern is driven by a small number of
paddocks (leave-one-paddock-out on the 160-250m and 250m+ bins) rather than a broad, general
landscape gradient -- the two have different implications for whether Block 1' can safely cap its
exposure at 160m and ignore the anomaly, or needs to investigate further.

Input: output/experiment/data/shadow_pixel_scene_long.parquet (already built, 59.6M rows, now
carries bearing_to_canopy_deg per R -- see analyze_shadow_distance.py's 2026-09-02 Phase B3 addition)
Output: output/experiment/data/r020_farfield_loo.csv, output/experiment/data/r020_farfield_summary.json

Run in the shelterbelts conda env (memory footprint: this table caused OOM at 8/16GB before landing
at 32GB for the full build -- this script only does a groupby over the far bins plus a per-paddock
loop, much lighter, but run on PBS if it grows):
  conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
  python3 src/agriwebb/diagnose_farfield_anomaly.py
"""
import json

import numpy as np
import pandas as pd

LONG_TABLE = "output/experiment/data/shadow_pixel_scene_long.parquet"
OUT_CSV = "output/experiment/data/r020_farfield_loo.csv"
OUT_JSON = "output/experiment/data/r020_farfield_summary.json"

ANGULAR_TOLERANCE_DEG = 45
FAR_BINS = ["160-250", "250+"]


def sector_of(bearing):
    ang_from_north = np.abs(((bearing - 180 + 180) % 360) - 180)
    ang_from_south = np.abs(((bearing - 0 + 180) % 360) - 180)
    return np.select(
        [ang_from_north <= ANGULAR_TOLERANCE_DEG, ang_from_south <= ANGULAR_TOLERANCE_DEG],
        ["pixel_north_of_tree_shadow_free", "pixel_south_of_tree_shadow_prone"],
        default="east_west_excluded",
    )


def main():
    df = pd.read_parquet(LONG_TABLE, columns=["PADDOCK_ID", "dist_bin", "bearing_to_canopy_deg", "evi"])
    df = df[df["dist_bin"].isin(FAR_BINS)].copy()
    df["sector"] = sector_of(df["bearing_to_canopy_deg"])
    df = df[df["sector"] != "east_west_excluded"]

    def gap(frame):
        m = frame.groupby("sector", observed=True)["evi"].mean()
        if "pixel_north_of_tree_shadow_free" not in m.index or "pixel_south_of_tree_shadow_prone" not in m.index:
            return np.nan
        return m["pixel_north_of_tree_shadow_free"] - m["pixel_south_of_tree_shadow_prone"]

    pooled_gap = gap(df)
    n_paddocks = df["PADDOCK_ID"].nunique()

    rows = []
    for pid in sorted(df["PADDOCK_ID"].unique()):
        held_out = df[df["PADDOCK_ID"] != pid]
        loo_gap = gap(held_out)
        this_paddock_gap = gap(df[df["PADDOCK_ID"] == pid])
        n_this = len(df[df["PADDOCK_ID"] == pid])
        rows.append({
            "held_out_paddock": pid, "n_pixel_scenes_this_paddock": n_this,
            "loo_pooled_gap": loo_gap, "this_paddock_own_gap": this_paddock_gap,
            "shift_from_full_pooled": loo_gap - pooled_gap if pd.notna(loo_gap) else np.nan,
        })
    loo_df = pd.DataFrame(rows).sort_values("shift_from_full_pooled", key=abs, ascending=False)
    loo_df.to_csv(OUT_CSV, index=False)

    max_shift = loo_df["shift_from_full_pooled"].abs().max()
    single_paddock_driven = bool(max_shift > 0.5 * abs(pooled_gap))  # one paddock alone explains >50% of the gap

    summary = {
        "n_paddocks": n_paddocks, "pooled_farfield_gap_north_minus_south": float(pooled_gap),
        "max_single_paddock_shift": float(max_shift),
        "max_shift_paddock": loo_df.iloc[0]["held_out_paddock"] if len(loo_df) else None,
        "single_paddock_driven": single_paddock_driven,
        "top5_loo_shifts": loo_df.head(5).to_dict("records"),
        "terrain_correlation_check": "BLOCKED — BETA_PADDOCK_TERRAIN not yet pulled for these 30 "
                                      "paddocks; requires a new Snowflake/Duo session with the user "
                                      "actively present (agriwebb-duo-discipline: never attempt an "
                                      "unattended Duo push). Deferred to when the user is available.",
        "interpretation": (
            "No single paddock drives the far-field gap (largest LOO shift < 50% of the pooled "
            "effect) -- consistent with a broad landscape-scale pattern across many paddocks, not a "
            "one-off outlier. Terrain correlation still needed to identify the actual driver, but "
            "this rules out 'it's just one weird paddock' as the full explanation."
            if not single_paddock_driven else
            "A single paddock materially drives the far-field gap (LOO shift > 50% of the pooled "
            "effect) -- the anomaly may be paddock-specific rather than a general landscape "
            "gradient. Worth inspecting that paddock directly (imagery, land cover) before drawing "
            "any general conclusion from the far-field pattern."
        ),
    }
    with open(OUT_JSON, "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
