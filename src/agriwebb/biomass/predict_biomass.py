#!/usr/bin/env python3
"""
Step 5: apply the trained CIBO emulator to any Australian location -- at 10m pixels or over
polygons -- without needing AgriWebb or CIBO for that site.

Two levels, and they are NOT the same operation:

  --level polygon   Averages reflectance inside each polygon, then predicts once. This is exactly
                    the operation the model was trained on, so the training error estimates apply
                    directly.

  --level pixel     Predicts per 10m pixel. Nothing was ever *trained* at this scale: CIBO's label
                    is a zonal mean over an 80m raster, so no pixel-level truth exists in the
                    training data at all. The model is being extrapolated to a finer support than
                    it was fitted on, and because a random forest is non-linear,
                    mean(f(pixels)) != f(mean(pixels)) -- see validate_scale.py, which measures
                    that gap on real paddocks rather than assuming it away. Use pixel output for
                    RELATIVE within-paddock structure (which is what calibrating EVI against
                    biomass in the shelterbelts work needs); treat the absolute kg DM/ha of a
                    single pixel as uncalibrated.

  Near tree cover, also read the shadow result from this project: canopy-adjacent EVI depression
  tracks solar elevation and reaches 120-160m at low sun, so pixel-level biomass beside a
  shelterbelt is partly cast shadow, not less grass. Predicting biomass does not remove that
  artefact -- it inherits it.

Run under the DEA module:
  module use /g/data/v10/public/modules/modulefiles && module load dea/20231204
  python3 src/agriwebb/biomass/predict_biomass.py --bbox 148.0 -34.95 148.15 -34.85 \
      --start 2024-01-01 --end 2024-03-01 --level pixel --out /scratch/.../tsdm.nc
"""
import argparse
import contextlib
import io
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import BANDS, add_indices_xr

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODEL = ROOT / "output/experiment/models/cibo_emulator_mean_tsdm.joblib"


def parse_args():
    p = argparse.ArgumentParser()
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--bbox", nargs=4, type=float, metavar=("W", "S", "E", "N"))
    src.add_argument("--polygons", type=str, help="Any OGR-readable polygon file.")
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--level", choices=["pixel", "polygon"], default="pixel")
    p.add_argument("--model", default=str(DEFAULT_MODEL))
    p.add_argument("--resolution", type=int, default=10)
    p.add_argument("--min-gooddata", type=float, default=0.9)
    p.add_argument("--output-crs", default="EPSG:3577")
    return p.parse_args()


def load_scenes(bounds, start, end, resolution, output_crs, min_gooddata):
    import datacube
    from dea_tools.datahandling import load_ard
    dc = datacube.Datacube(app="biomass_predict")
    minx, miny, maxx, maxy = bounds
    with contextlib.redirect_stdout(io.StringIO()):
        ds = load_ard(
            dc=dc, products=["ga_s2am_ard_3", "ga_s2bm_ard_3", "ga_s2cm_ard_3"],
            cloud_mask="s2cloudless", min_gooddata=min_gooddata, measurements=BANDS,
            y=(miny, maxy), x=(minx, maxx), time=(start, end),
            resolution=(-resolution, resolution), crs="epsg:4326",
            output_crs=output_crs, group_by="solar_day")
    if ds.sizes.get("time", 0) == 0:
        raise SystemExit(f"No clear-sky Sentinel-2 scenes for {bounds} in {start}..{end} "
                         f"at min_gooddata={min_gooddata}. Widen the dates or lower the gate.")
    for b in BANDS:
        ds[b] = ds[b].where(ds[b] > 0) / 10000.0     # nbart DNs -> 0-1 reflectance
    return ds


def assert_reflectance(ds):
    """Catch a DN/reflectance mix-up before it silently produces nonsense predictions."""
    med = float(ds[BANDS[6]].median())      # NIR-1
    if not (0.0 < med < 1.5):
        raise SystemExit(
            f"Band values do not look like 0-1 reflectance (NIR-1 median = {med:.1f}). "
            f"The model was fitted on reflectance; divide raw nbart DNs by 10000 first.")


def predict_tsdm_from_dataset(ds, model_path=DEFAULT_MODEL):
    """Importable entry point for an existing Sentinel-2 xarray Dataset.

    For the shelterbelts pipeline, which already loads exactly these ten nbart bands
    (classifications/sentinel_nci.py), this is the whole integration:

        from predict_biomass import predict_tsdm_from_dataset
        tsdm = predict_tsdm_from_dataset(ds)      # ds bands MUST be 0-1 reflectance

    `ds` must carry the ten BANDS as 0-1 reflectance. If you loaded raw nbart DNs, divide by
    10000 first -- the model was fitted on reflectance and will otherwise read a paddock of
    average grass as something it has never seen.
    """
    return predict_pixels(ds, joblib.load(model_path))["tsdm"]


def predict_pixels(ds, bundle):
    """Per-pixel TSDM, one time-step at a time to keep peak memory near a single scene."""
    model, feats = bundle["model"], bundle["features"]
    npx = ds.sizes["y"] * ds.sizes["x"] * ds.sizes["time"]
    gb = npx * len(BANDS) * 4 / 1e9
    if gb > 8:
        print(f"  WARNING: {ds.sizes['time']} scenes x {ds.sizes['y']}x{ds.sizes['x']} px "
              f"~= {gb:.1f} GB of band data held in memory. Consider a smaller AOI or "
              f"a shorter date range.", flush=True)
    ds = add_indices_xr(ds)
    out = []
    for t in range(ds.sizes["time"]):
        step = ds.isel(time=t)
        stack = np.stack([step[f.replace("_mean", "")].values if f.endswith("_mean")
                          else step[f].values for f in feats], axis=-1)
        shp = stack.shape[:-1]
        flat = stack.reshape(-1, len(feats))
        ok = np.isfinite(flat).all(axis=1)
        pred = np.full(flat.shape[0], np.nan, dtype=np.float32)
        if ok.any():
            pred[ok] = model.predict(flat[ok]).astype(np.float32)
        out.append(pred.reshape(shp))
        print(f"  scene {t+1}/{ds.sizes['time']} "
              f"{str(ds.time.values[t])[:10]}: {ok.sum()} valid px", flush=True)
    arr = xr.DataArray(np.stack(out), dims=("time", "y", "x"),
                       coords={"time": ds.time, "y": ds.y, "x": ds.x}, name="tsdm")
    arr.attrs.update({
        "units": "kg DM/ha", "long_name": "Total standing dry matter (CIBO emulator)",
        "model": bundle.get("selected", "?"), "by_farm_r2": bundle.get("by_farm_r2", np.nan),
        "caveat": ("Trained on paddock-mean reflectance against CIBO's 80m zonal-mean TSDM. "
                   "No pixel-level truth exists in the training data; per-pixel absolute values "
                   "are extrapolation. Canopy-adjacent pixels carry cast-shadow artefact."),
    })
    return xr.Dataset({"tsdm": arr})


def predict_polygons(ds, gdf, bundle):
    """Zonal-mean reflectance per polygon per scene, then predict -- the trained operation."""
    from dea_tools.spatial import xr_rasterize
    import geopandas as gpd
    model, feats = bundle["model"], bundle["features"]
    rows = []
    for i, row in gdf.iterrows():
        one = gpd.GeoDataFrame(geometry=[row.geometry], crs=gdf.crs)
        mask = xr_rasterize(one, ds, verbose=False).astype(bool)
        if int(mask.sum()) == 0:
            print(f"  [{i}] polygon covers no pixel centres, skipped", flush=True)
            continue
        inside = ds.where(mask)
        rec = {f"{b}_mean": inside[b].mean(dim=("x", "y"), skipna=True).values for b in BANDS}
        n_valid = inside[BANDS[0]].notnull().sum(dim=("x", "y")).values
        df = pd.DataFrame(rec)
        df["time"] = ds.time.values
        df["n_pixels_valid"] = n_valid
        df["n_pixels_polygon"] = int(mask.sum())
        df["polygon_index"] = i
        # carry the caller's polygon attributes through, without letting a column named e.g.
        # "time" or "ndvi" in their file overwrite one of ours
        reserved = set(df.columns) | set(BANDS) | {"tsdm", "frac_valid"}
        for c in gdf.columns:
            if c != "geometry" and c not in reserved and gdf[c].dtype.kind in "biufO":
                df[c] = row[c]
        rows.append(df)
        print(f"  [{i}] {len(df)} scenes, {int(mask.sum())} px", flush=True)
    if not rows:
        raise SystemExit("No polygon produced any pixels.")
    out = pd.concat(rows, ignore_index=True)

    from features import compute_indices
    for k, v in compute_indices(lambda b: out[f"{b}_mean"]).items():
        out[k] = v
    X = out[feats].replace([np.inf, -np.inf], np.nan)
    ok = X.notna().all(axis=1).values
    out["tsdm"] = np.nan
    if ok.any():
        out.loc[ok, "tsdm"] = model.predict(X[ok].values.astype(np.float32))
    out["frac_valid"] = out.n_pixels_valid / out.n_pixels_polygon
    return out


def main():
    args = parse_args()
    bundle = joblib.load(args.model)
    print(f"Model: {args.model}\n  selected={bundle.get('selected')} "
          f"target={bundle.get('target')} by-farm R2={bundle.get('by_farm_r2'):.3f}\n"
          f"  {len(bundle['features'])} features", flush=True)

    if args.polygons:
        import geopandas as gpd
        gdf = gpd.read_file(args.polygons).to_crs("EPSG:4326")
        bounds = tuple(gdf.total_bounds)
        print(f"{len(gdf)} polygons, bounds={np.round(bounds, 4)}", flush=True)
    else:
        gdf, bounds = None, tuple(args.bbox)

    ds = load_scenes(bounds, args.start, args.end, args.resolution,
                     args.output_crs, args.min_gooddata)
    assert_reflectance(ds)
    print(f"Loaded {ds.sizes['time']} clear scenes, {ds.sizes['y']}x{ds.sizes['x']} px "
          f"@ {args.resolution}m {args.output_crs}", flush=True)

    outpath = Path(args.out)
    outpath.parent.mkdir(parents=True, exist_ok=True)

    if args.level == "polygon":
        if gdf is None:
            raise SystemExit("--level polygon needs --polygons (there is nothing to average over)")
        out = predict_polygons(ds, gdf, bundle)
        out.to_parquet(outpath, index=False)
        print(f"\n{len(out)} polygon-scene rows; TSDM "
              f"{out.tsdm.describe(percentiles=[.05,.5,.95]).round(0).to_dict()}", flush=True)
    else:
        res = predict_pixels(ds, bundle)
        res.time.attrs.pop("units", None)   # xarray CF encoder refuses to overwrite it
        res.to_netcdf(outpath)
        v = res.tsdm.values
        print(f"\nTSDM kg DM/ha: median={np.nanmedian(v):.0f} "
              f"p5={np.nanpercentile(v, 5):.0f} p95={np.nanpercentile(v, 95):.0f}", flush=True)
    print(f"Wrote {outpath}", flush=True)


if __name__ == "__main__":
    main()
