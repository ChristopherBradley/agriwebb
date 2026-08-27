#!/usr/bin/env python3
"""
Layer-agnostic zonal extraction of a tiled raster onto paddock polygons.

WHY A HISTOGRAM RATHER THAN A MEAN. The exposure variable for this analysis is not fixed:
this run uses canopy cover fraction from the 1 m DINOv3 CHM v2, but the national shelterbelt
layers being generated from the `shelterbelts` repo are meant to drop straight in. Accumulating
a full value histogram per polygon means every threshold-based metric (cover >= 1/2/3/5 m) and
every categorical class fraction (patch / linear / sheltered / unsheltered) falls out of the SAME
extraction pass. Swapping layers is a LayerSpec change, not a rewrite -- and the MAUP sweep in
B4.4 costs nothing extra.

Only constraint: the raster must be single-band uint8 (0-255). Both CHM v2 and the shelterbelt
category rasters satisfy this.

THREE PROJECTION TRAPS, ALL HANDLED HERE.
  1. Tiles are EPSG:3857 (Web Mercator). Distances and areas there are inflated by 1/cos(lat) and
     1/cos^2(lat). Any buffer computed in 3857 would be ~22% too small at -35 deg latitude, so all
     buffering and area computation happens in EPSG:3577 (Australian Albers, equal-area metres)
     and only the final geometry is reprojected to 3857 for the raster read.
  2. Cover *fraction* is a ratio of pixel counts, so the same distortion cancels -- fraction is
     safe to compute directly in 3857. Absolute pixel AREA is not, and the sanity check in
     build_analysis_table.py applies the cos(lat) correction before comparing against area_ha.
  3. 190 of the 7,018 paddocks straddle a tile boundary. Histograms are ACCUMULATED across tiles
     per paddock rather than computed per tile, so a straddling paddock is not silently truncated
     to whichever tile happened to be processed last.

    python3 extract_zonal_layer.py --layer canopy_height_v2 --out output/experiment/data/
    python3 extract_zonal_layer.py --layer canopy_height_v2 --buffer-m 100 --out ...
"""
import argparse
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.windows import Window, from_bounds

EQUAL_AREA = "EPSG:3577"   # Australian Albers -- buffering and area
NBINS = 256

# Read at most this many pixels at once. The largest paddock is 82,477 ha (~5.8e8 px at 1.19 m),
# which would be a 580 MB read; row-strip chunking keeps peak memory ~100 MB regardless of size.
MAX_PX_PER_CHUNK = 80_000_000


@dataclass
class LayerSpec:
    """Everything that changes when the exposure raster changes."""
    name: str
    tile_dir: Path
    footprints: Path
    tile_id_column: str = "tile"
    value_kind: str = "height_m"   # 'height_m' or 'categorical' -- documentation for downstream
    description: str = ""
    extra: dict = field(default_factory=dict)


LAYERS = {
    "canopy_height_v2": LayerSpec(
        name="canopy_height_v2",
        tile_dir=Path("/scratch/xe2/cb8590/Global_Canopy_Height_v2"),
        footprints=Path("/home/147/cb8590/tiles_global.geojson"),
        value_kind="height_m",
        description="Meta DINOv3 Global Canopy Height v2, 1.19 m, EPSG:3857, uint8 height in metres",
    ),
    # Add shelterbelt category layers here -- nothing else in this file needs to change.
}


def _tile_paddock_pairs(gdf_3857, spec):
    """Which tiles does each polygon touch? Returns (pairs_gdf, footprints_3857)."""
    fp = gpd.read_file(spec.footprints)
    available = {p.stem for p in spec.tile_dir.glob("*.tif")}
    fp = fp[fp[spec.tile_id_column].isin(available)].to_crs(gdf_3857.crs)
    pairs = gpd.sjoin(
        gdf_3857[["_pid", "geometry"]], fp[[spec.tile_id_column, "geometry"]],
        how="inner", predicate="intersects",
    )
    return pairs, fp


def _accumulate(src, geom, hist_row):
    """Add the value histogram of `geom` within open raster `src` into hist_row (in place)."""
    try:
        win = from_bounds(*geom.bounds, transform=src.transform)
    except Exception:
        return 0
    win = win.round_offsets().round_lengths()
    # Clip to raster extent
    col_off = max(0, int(win.col_off)); row_off = max(0, int(win.row_off))
    col_end = min(src.width, int(win.col_off + win.width))
    row_end = min(src.height, int(win.row_off + win.height))
    if col_end <= col_off or row_end <= row_off:
        return 0

    width = col_end - col_off
    rows_per_chunk = max(1, MAX_PX_PER_CHUNK // max(width, 1))
    total = 0
    for r0 in range(row_off, row_end, rows_per_chunk):
        r1 = min(r0 + rows_per_chunk, row_end)
        w = Window(col_off, r0, width, r1 - r0)
        arr = src.read(1, window=w)
        mask = rasterize(
            [(geom, 1)], out_shape=arr.shape, transform=src.window_transform(w),
            fill=0, dtype="uint8", all_touched=False,
        ).astype(bool)
        if not mask.any():
            continue
        vals = arr[mask]
        hist_row += np.bincount(vals, minlength=NBINS)[:NBINS]
        total += vals.size
    return total


def extract(gdf, spec, buffer_m=None, id_col="PADDOCK_ID", verbose=True):
    """Accumulate a 256-bin value histogram per polygon.

    buffer_m : None  -> polygon interior
               float -> external ring only (buffer(d) minus the polygon), i.e. shelter that the
                        paddock does not itself contain.
    Returns (hist DataFrame [n x 256], meta DataFrame with px_total and n_tiles).
    """
    g = gdf[[id_col, "geometry"]].copy()
    g["_pid"] = np.arange(len(g))

    # Buffer in equal-area metres, never in Web Mercator (trap 1).
    ga = g.to_crs(EQUAL_AREA)
    if buffer_m:
        ring = ga.geometry.buffer(buffer_m).difference(ga.geometry)
        ga = ga.assign(geometry=ring)
    ga = ga[~ga.geometry.is_empty & ga.geometry.notna()]

    g3857 = ga.to_crs("EPSG:3857")
    pairs, _ = _tile_paddock_pairs(g3857, spec)
    if verbose:
        print(f"[{spec.name}] buffer={buffer_m}: {g3857['_pid'].nunique()} polygons, "
              f"{pairs[spec.tile_id_column].nunique()} tiles, {len(pairs)} polygon-tile pairs",
              flush=True)

    hist = np.zeros((len(g), NBINS), dtype=np.int64)
    px_total = np.zeros(len(g), dtype=np.int64)
    n_tiles = np.zeros(len(g), dtype=np.int32)
    geom_by_pid = dict(zip(g3857["_pid"], g3857.geometry))

    t0 = time.time()
    for i, (tile, grp) in enumerate(pairs.groupby(spec.tile_id_column), 1):
        path = spec.tile_dir / f"{tile}.tif"
        if not path.exists():
            continue
        with rasterio.open(path) as src:
            for pid in grp["_pid"].values:
                n = _accumulate(src, geom_by_pid[pid], hist[pid])
                px_total[pid] += n
                if n:
                    n_tiles[pid] += 1
        if verbose and (i % 10 == 0 or i == pairs[spec.tile_id_column].nunique()):
            print(f"  tile {i}/{pairs[spec.tile_id_column].nunique()}  "
                  f"{time.time()-t0:.0f}s elapsed", flush=True)

    hist_df = pd.DataFrame(hist, columns=[f"b{i}" for i in range(NBINS)])
    hist_df.insert(0, id_col, g[id_col].values)
    meta = pd.DataFrame({id_col: g[id_col].values, "px_total": px_total, "n_tiles": n_tiles})
    return hist_df, meta


def cover_fractions(hist_df, thresholds=(1, 2, 3, 5), id_col="PADDOCK_ID"):
    """Derive threshold-based cover fractions and mean value from the histogram.

    This is the only function that assumes the layer is a HEIGHT. A categorical shelterbelt layer
    would use a class-fraction function instead; the histogram itself is agnostic.
    """
    bins = hist_df[[f"b{i}" for i in range(NBINS)]].values
    tot = bins.sum(axis=1)
    vals = np.arange(NBINS)
    out = pd.DataFrame({id_col: hist_df[id_col].values, "px_total": tot})
    with np.errstate(invalid="ignore", divide="ignore"):
        for t in thresholds:
            out[f"cover_{t}m"] = np.where(tot > 0, bins[:, t:].sum(axis=1) / tot, np.nan)
        out["mean_height_m"] = np.where(tot > 0, (bins * vals).sum(axis=1) / tot, np.nan)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--gpkg", default="/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb/"
                                     "deaths_2026-08-26_SENSITIVE.gpkg")
    p.add_argument("--gpkg-layer", default="paddock_deaths")
    p.add_argument("--layer", default="canopy_height_v2", choices=sorted(LAYERS))
    p.add_argument("--buffer-m", type=float, default=None)
    p.add_argument("--out", default="output/experiment/data")
    args = p.parse_args()

    spec = LAYERS[args.layer]
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    tag = f"{args.layer}" + (f"_buf{int(args.buffer_m)}m" if args.buffer_m else "_interior")

    gdf = gpd.read_file(args.gpkg, layer=args.gpkg_layer)
    hist, meta = extract(gdf, spec, buffer_m=args.buffer_m)
    hist.to_parquet(out / f"hist_{tag}.parquet", index=False)
    meta.to_csv(out / f"pxmeta_{tag}.csv", index=False)
    cf = cover_fractions(hist)
    cf.to_csv(out / f"cover_{tag}.csv", index=False)

    (out / f"hist_{tag}.meta.json").write_text(json.dumps({
        "description": f"256-bin value histogram of {spec.name} per paddock "
                       f"({'external ' + str(args.buffer_m) + ' m ring' if args.buffer_m else 'polygon interior'})",
        "produced_by": "src/agriwebb/extract_zonal_layer.py",
        "source_inputs": [args.gpkg, str(spec.tile_dir), str(spec.footprints)],
        "schema": {"PADDOCK_ID": "encrypted 64-hex paddock id",
                   "b0..b255": "pixel count with raster value == bin index"},
        "crs": "raster EPSG:3857; buffering done in EPSG:3577",
        "layer_value_kind": spec.value_kind,
        "notes": "histograms accumulated across tiles; pixel-centre rasterisation (all_touched=False)",
    }, indent=2))
    print(f"wrote {out}/hist_{tag}.parquet, cover_{tag}.csv")
    print(cf[[c for c in cf.columns if c.startswith('cover_')]].describe().to_string())


if __name__ == "__main__":
    main()
