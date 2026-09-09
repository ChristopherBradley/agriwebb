#!/usr/bin/env python3
"""
Two exploratory follow-ups to the Revision 3 shelter-shadow investigation (see
output/spatial-analysis/question_classification.md for method justification).

Q1: does the shadow pilot's far-field (160m+) EVI anomaly correlate with terrain (n=30 paddocks,
    plain correlation, not spatial statistics -- see classification doc for why)?
Q2: is canopy located disproportionately near paddock boundaries (the independent reviewer's new
    confound hypothesis)? Per-pixel distance-to-boundary vs. canopy status, paired across 30
    paddocks.

Run in the shelterbelts conda env:
  conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
  python3 output/spatial-analysis/scripts/terrain_and_boundary_diagnostics.py
"""
import json

import geopandas as gpd
import numpy as np
import pandas as pd
import xarray as xr
from scipy import stats
from scipy.ndimage import distance_transform_edt

LOO_CSV = "output/experiment/data/r020_farfield_loo.csv"
TERRAIN = "output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/analysis_table_v2.parquet"
PADDOCKS_GPKG = "output/experiment/data/shadow_pilot_paddocks.gpkg"
CANOPY_DIR = "/scratch/xe2/cb8590/agriwebb_shadow_pilot/canopy_distance"

OUT_Q1 = "output/spatial-analysis/q1_terrain_correlation.json"
OUT_Q2 = "output/spatial-analysis/q2_boundary_proximity.json"
OUT_Q2_PADDOCK = "output/experiment/data/q2_paddock_boundary_summary.csv"

TERRAIN_FIELDS = ["ZS_SLOPE_MEAN", "ZS_STEEP_FRAC", "ZS_RELIEF", "ZS_ELEV_MEAN", "ZS_HLI", "ZS_CONCENTR"]


def q1_terrain_correlation():
    loo = pd.read_csv(LOO_CSV)
    loo["PADDOCK_ID"] = loo["held_out_paddock"].str.lower()

    terrain = pd.read_parquet(TERRAIN)
    terrain["PADDOCK_ID"] = terrain["ENCRYPTED_PADDOCK_ID"].str.lower()
    terrain = terrain.drop_duplicates("PADDOCK_ID")[["PADDOCK_ID"] + TERRAIN_FIELDS]

    df = loo.merge(terrain, on="PADDOCK_ID", how="inner")
    print(f"Q1: {len(df)}/{len(loo)} LOO paddocks matched to terrain data")

    results = {"n_paddocks": len(df), "outcome": "shift_from_full_pooled (LOO shift, larger = more this paddock drives the anomaly)"}
    for field in TERRAIN_FIELDS:
        sub = df.dropna(subset=[field, "shift_from_full_pooled"])
        if len(sub) < 5:
            results[field] = {"note": "insufficient non-null data"}
            continue
        pearson_r, pearson_p = stats.pearsonr(sub[field], sub["shift_from_full_pooled"])
        spearman_r, spearman_p = stats.spearmanr(sub[field], sub["shift_from_full_pooled"])
        results[field] = {
            "n": len(sub), "pearson_r": float(pearson_r), "pearson_p": float(pearson_p),
            "spearman_r": float(spearman_r), "spearman_p": float(spearman_p),
        }
        print(f"  {field}: pearson r={pearson_r:.3f} (p={pearson_p:.3f}), "
              f"spearman r={spearman_r:.3f} (p={spearman_p:.3f}), n={len(sub)}")

    # Also check with the single outlier paddock (2188b14c...) excluded, since it alone drives ~89%
    # of the pooled far-field gap -- a correlation across 30 points can be dominated by one point.
    outlier_id = "2188b14c86f536d754ad2fd86eb3093f5516d1cd10df22a3cedc54814a7380e3"
    df_ex = df[df["PADDOCK_ID"] != outlier_id]
    results["excluding_outlier_paddock"] = {}
    for field in TERRAIN_FIELDS:
        sub = df_ex.dropna(subset=[field, "shift_from_full_pooled"])
        if len(sub) < 5:
            continue
        pearson_r, pearson_p = stats.pearsonr(sub[field], sub["shift_from_full_pooled"])
        results["excluding_outlier_paddock"][field] = {"n": len(sub), "pearson_r": float(pearson_r), "pearson_p": float(pearson_p)}
    print("\n  (excluding the one dominant outlier paddock):")
    for field, r in results["excluding_outlier_paddock"].items():
        print(f"    {field}: r={r['pearson_r']:.3f} (p={r['pearson_p']:.3f}), n={r['n']}")

    with open(OUT_Q1, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Wrote {OUT_Q1}")
    return results


def q2_boundary_proximity():
    gdf = gpd.read_file(PADDOCKS_GPKG)
    # Paddock polygons are stored EPSG:4326 (lat/lon); the canopy-distance grid this compares
    # against is EPSG:3857 (metres, matching the Sentinel-2 pixel grid) -- reproject before any
    # point-in-polygon or distance test, per the CRS rule for distance calculations.
    gdf = gdf.to_crs("EPSG:3857")
    rows = []
    for _, row in gdf.iterrows():
        pid = row["PADDOCK_ID"]
        cd_path = f"{CANOPY_DIR}/{pid}.nc"
        try:
            cd = xr.open_dataset(cd_path)
        except FileNotFoundError:
            continue
        dist_to_canopy = cd["dist_to_canopy_m"].values
        x, y = cd["x"].values, cd["y"].values
        cd.close()

        # Paddock geometry is already in EPSG:3857 (metric-ish at this scale, matches the S2 grid
        # exactly -- same CRS the whole shadow-pilot pipeline already uses for distance work).
        geom = row.geometry
        boundary = geom.exterior if geom.geom_type == "Polygon" else geom.boundary

        # Distance-to-boundary via a coarse rasterized approach on the SAME grid as dist_to_canopy,
        # for direct pixel-to-pixel comparability: rasterize "is this pixel within the polygon"
        # (already implicit -- dist_to_canopy is only meaningful/finite over the paddock + buffer)
        # then distance_transform_edt from the polygon edge. Simpler and exact: compute per-pixel
        # distance to the boundary geometry directly via shapely (fine at this pixel count, ~1e4-1e5
        # pixels per paddock, one paddock at a time).
        xx, yy = np.meshgrid(x, y)
        pts_x, pts_y = xx.ravel(), yy.ravel()
        # Only evaluate pixels actually inside the paddock (dist_to_canopy_m is NaN outside it in
        # this pipeline's convention where relevant, but to be safe, restrict via geometry contains
        # using vectorized shapely 2.0 API).
        import shapely
        pts = shapely.points(pts_x, pts_y)
        inside = shapely.contains(geom, pts)
        if inside.sum() < 20:
            continue
        dist_bound = shapely.distance(pts[inside], boundary)
        dist_canopy_in = dist_to_canopy.ravel()[inside]

        is_canopy = dist_canopy_in <= 0.01  # canopy pixels are coded dist_to_canopy_m == 0
        n_canopy = int(is_canopy.sum())
        n_noncanopy = int((~is_canopy).sum())
        if n_canopy < 5 or n_noncanopy < 5:
            continue

        med_bound_canopy = float(np.median(dist_bound[is_canopy]))
        med_bound_noncanopy = float(np.median(dist_bound[~is_canopy]))
        u_stat, u_p = stats.mannwhitneyu(dist_bound[is_canopy], dist_bound[~is_canopy], alternative="two-sided")

        rows.append({
            "PADDOCK_ID": pid, "n_canopy_px": n_canopy, "n_noncanopy_px": n_noncanopy,
            "median_boundary_dist_canopy_m": med_bound_canopy,
            "median_boundary_dist_noncanopy_m": med_bound_noncanopy,
            "canopy_closer_to_boundary": med_bound_canopy < med_bound_noncanopy,
            "mannwhitney_p": float(u_p),
        })
        print(f"  {pid[:12]}: canopy median dist-to-boundary={med_bound_canopy:.0f}m, "
              f"non-canopy={med_bound_noncanopy:.0f}m, closer={med_bound_canopy < med_bound_noncanopy}, p={u_p:.4f}")

    per_paddock = pd.DataFrame(rows)
    per_paddock.to_csv(OUT_Q2_PADDOCK, index=False)

    n_closer = int(per_paddock["canopy_closer_to_boundary"].sum())
    n_total = len(per_paddock)
    # Paired test across paddocks: is canopy's median boundary-distance systematically smaller than
    # non-canopy's, treating each paddock as one independent observation (avoids pixel-level
    # pseudo-replication).
    diffs = per_paddock["median_boundary_dist_canopy_m"] - per_paddock["median_boundary_dist_noncanopy_m"]
    wilcoxon_stat, wilcoxon_p = stats.wilcoxon(diffs)

    summary = {
        "n_paddocks": n_total,
        "n_paddocks_canopy_closer_to_boundary": n_closer,
        "fraction_paddocks_canopy_closer": n_closer / n_total if n_total else None,
        "mean_diff_m_canopy_minus_noncanopy": float(diffs.mean()),
        "median_diff_m_canopy_minus_noncanopy": float(diffs.median()),
        "wilcoxon_signed_rank_stat": float(wilcoxon_stat),
        "wilcoxon_signed_rank_p": float(wilcoxon_p),
        "interpretation": (
            "Canopy pixels ARE systematically closer to the paddock boundary than non-canopy "
            "pixels across most paddocks" if (n_closer / n_total > 0.7 and wilcoxon_p < 0.05) else
            "No strong systematic pattern of canopy being closer to the paddock boundary"
        ),
    }
    with open(OUT_Q2, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\nQ2 summary: {json.dumps(summary, indent=2)}")
    print(f"Wrote {OUT_Q2}, {OUT_Q2_PADDOCK}")
    return summary


def main():
    print("=== Q1: terrain correlation with far-field anomaly ===")
    q1_terrain_correlation()
    print("\n=== Q2: canopy proximity to paddock boundary ===")
    q2_boundary_proximity()


if __name__ == "__main__":
    main()
