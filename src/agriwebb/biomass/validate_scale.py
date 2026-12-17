#!/usr/bin/env python3
"""
Step 6: does the model still mean what it says when applied per-pixel?

The model is fitted on paddock-MEAN reflectance against CIBO's paddock-mean TSDM. The stated use
for it is per-10m-pixel prediction inside the shelterbelts work. Those two supports differ, and a
random forest is non-linear, so there is no guarantee that

        mean over pixels of f(pixel reflectance)   ==   f(mean paddock reflectance)

This script measures that gap instead of assuming it is small, on real paddocks that have a CIBO
label, and reports three quantities per paddock-scene:

    pred_from_mean    f(mean reflectance)         <- the trained operation
    mean_of_pixels    mean of f(pixel reflectance) <- what pixel-level use implicitly claims
    cibo              MEAN_TSDM                    <- the label both are trying to reproduce

If pred_from_mean and mean_of_pixels track each other closely, per-pixel output can be averaged
back to a paddock number safely and the within-paddock pattern is trustworthy in relative terms.
If they diverge, per-pixel absolute values are biased and must be treated as an index, not kg/ha.

It also reports the within-paddock spread of per-pixel predictions, which is the quantity the
shelterbelts calibration actually consumes, and how much of that spread is real signal versus
the model amplifying pixel-level reflectance noise it never saw during fitting.

Run under the DEA module:
  python3 src/agriwebb/biomass/validate_scale.py [--n-paddocks 25] [--n-scenes 6]
"""
import argparse
import contextlib
import io
import json
import sys
import warnings
from pathlib import Path

import geopandas as gpd
import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import BANDS, compute_indices

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[3]
GPKG = ROOT / "output/experiment/data/biomass_training_paddocks.gpkg"
TABLE = ROOT / "output/experiment/data/biomass_training_table.parquet"
MODEL = ROOT / "output/experiment/models/cibo_emulator_mean_tsdm.joblib"
OUT = ROOT / "output/experiment/data/biomass_scale_validation.parquet"
OUT_JSON = ROOT / "output/experiment/data/biomass_scale_validation.json"


def featurise(values, feats):
    """values: {band: ndarray}. Returns the model matrix in `feats` order."""
    idx = compute_indices(lambda b: values[b])
    cols = []
    for f in feats:
        if f.endswith("_mean"):
            cols.append(values[f[:-5]])
        elif f in idx:
            cols.append(idx[f])
        else:
            raise KeyError(f)
    return np.stack(cols, axis=-1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-paddocks", type=int, default=25)
    ap.add_argument("--n-scenes", type=int, default=6)
    ap.add_argument("--seed", type=int, default=3)
    args = ap.parse_args()

    import datacube
    from dea_tools.datahandling import load_ard
    from dea_tools.spatial import xr_rasterize

    bundle = joblib.load(MODEL)
    model, feats = bundle["model"], bundle["features"]
    print(f"Model {bundle.get('selected')}  by-farm R2={bundle.get('by_farm_r2'):.3f}", flush=True)

    gdf = gpd.read_file(GPKG)
    tab = pd.read_parquet(TABLE, columns=["ENCRYPTED_PADDOCK_ID", "scene_date", "MEAN_TSDM"])
    have = set(tab.ENCRYPTED_PADDOCK_ID.unique())
    gdf = gdf[gdf.ENCRYPTED_PADDOCK_ID.isin(have)]
    gdf = gdf.sample(min(args.n_paddocks, len(gdf)), random_state=args.seed)
    print(f"{len(gdf)} paddocks with labels", flush=True)

    dc = datacube.Datacube(app="biomass_scale_validation")
    rows = []
    for i, row in gdf.iterrows():
        pid = row["ENCRYPTED_PADDOCK_ID"]
        dates = tab[tab.ENCRYPTED_PADDOCK_ID.eq(pid)].sort_values("scene_date")
        if dates.empty:
            continue
        dates = dates.sample(min(args.n_scenes, len(dates)), random_state=args.seed)
        minx, miny, maxx, maxy = row.geometry.bounds
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                ds = load_ard(
                    dc=dc, products=["ga_s2am_ard_3", "ga_s2bm_ard_3", "ga_s2cm_ard_3"],
                    cloud_mask="s2cloudless", min_gooddata=0.9, measurements=BANDS,
                    y=(miny, maxy), x=(minx, maxx),
                    time=(str(dates.scene_date.min().date()), str(dates.scene_date.max().date())),
                    resolution=(-10, 10), crs="epsg:4326", output_crs="EPSG:3577",
                    group_by="solar_day")
            if ds.sizes.get("time", 0) == 0:
                continue
            for b in BANDS:
                ds[b] = ds[b].where(ds[b] > 0) / 10000.0
            one = gpd.GeoDataFrame(geometry=[row.geometry], crs=gdf.crs)
            mask = xr_rasterize(one, ds, verbose=False).astype(bool)
            if int(mask.sum()) == 0:
                continue
            inside = ds.where(mask)
        except Exception as e:
            print(f"  [{i}] {pid[:10]}: {type(e).__name__}: {e}", flush=True)
            continue

        wanted = set(pd.to_datetime(dates.scene_date).dt.date)
        for t in range(ds.sizes["time"]):
            sd = pd.Timestamp(ds.time.values[t]).date()
            if sd not in wanted:
                continue
            step = inside.isel(time=t)
            px = {b: step[b].values for b in BANDS}
            finite = np.isfinite(np.stack([px[b] for b in BANDS], axis=-1)).all(axis=-1)
            n_valid = int(finite.sum())
            if n_valid < 20:
                continue

            # (a) the trained operation: average reflectance first, predict once
            means = {b: np.array([np.nanmean(px[b][finite])]) for b in BANDS}
            pred_from_mean = float(model.predict(featurise(means, feats).astype(np.float32))[0])

            # (b) the pixel-level claim: predict every pixel, then average
            flat = {b: px[b][finite] for b in BANDS}
            Xp = featurise(flat, feats).astype(np.float32)
            good = np.isfinite(Xp).all(axis=1)
            if good.sum() < 20:
                continue
            pp = model.predict(Xp[good])
            cibo = tab[(tab.ENCRYPTED_PADDOCK_ID.eq(pid))
                       & (pd.to_datetime(tab.scene_date).dt.date == sd)].MEAN_TSDM
            rows.append({
                "paddock": pid, "scene_date": sd, "n_pixels": int(good.sum()),
                "pred_from_mean": pred_from_mean,
                "mean_of_pixels": float(pp.mean()),
                "sd_of_pixels": float(pp.std()),
                "p05_of_pixels": float(np.percentile(pp, 5)),
                "p95_of_pixels": float(np.percentile(pp, 95)),
                "cibo": float(cibo.iloc[0]) if len(cibo) else np.nan,
                "area_ha": float(row["area_ha"]),
            })
        print(f"  [{i}] {pid[:10]}: {len([r for r in rows if r['paddock']==pid])} scenes done",
              flush=True)

    if not rows:
        raise SystemExit("No paddock-scene produced a comparison.")
    df = pd.DataFrame(rows)
    df["gap"] = df.mean_of_pixels - df.pred_from_mean
    df["rel_gap"] = df.gap / df.pred_from_mean

    def _m(a, b):
        a, b = np.asarray(a, float), np.asarray(b, float)
        ok = np.isfinite(a) & np.isfinite(b)
        a, b = a[ok], b[ok]
        return {"n": int(ok.sum()), "r": float(np.corrcoef(a, b)[0, 1]),
                "rmse": float(np.sqrt(np.mean((a - b) ** 2))), "bias": float(np.mean(a - b))}

    summary = {
        "n_paddock_scenes": int(len(df)), "n_paddocks": int(df.paddock.nunique()),
        "pixelmean_vs_predfrommean": _m(df.mean_of_pixels, df.pred_from_mean),
        "predfrommean_vs_cibo": _m(df.pred_from_mean, df.cibo),
        "pixelmean_vs_cibo": _m(df.mean_of_pixels, df.cibo),
        "relative_gap": {k: float(v) for k, v in df.rel_gap.describe().items()},
        "within_paddock_sd_kgha": {k: float(v) for k, v in df.sd_of_pixels.describe().items()},
        "within_paddock_sd_as_frac_of_mean": float(
            (df.sd_of_pixels / df.mean_of_pixels).median()),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    OUT_JSON.write_text(json.dumps(summary, indent=2, default=str))

    print("\n=== scale validation ===")
    print(f"paddock-scenes: {summary['n_paddock_scenes']} over {summary['n_paddocks']} paddocks")
    for k in ["pixelmean_vs_predfrommean", "predfrommean_vs_cibo", "pixelmean_vs_cibo"]:
        m = summary[k]
        print(f"  {k:28s} r={m['r']:+.3f} RMSE={m['rmse']:6.0f} bias={m['bias']:+7.0f}")
    print(f"  median relative gap (pixelmean vs predfrommean): "
          f"{summary['relative_gap']['50%']:+.3%}")
    print(f"  median within-paddock pixel SD: {summary['within_paddock_sd_kgha']['50%']:.0f} "
          f"kg DM/ha ({summary['within_paddock_sd_as_frac_of_mean']:.1%} of the paddock mean)")
    print(f"\nWrote {OUT}\nWrote {OUT_JSON}")


if __name__ == "__main__":
    main()
