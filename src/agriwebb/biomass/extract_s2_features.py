#!/usr/bin/env python3
"""
Step 2: per-paddock, per-scene Sentinel-2 zonal reflectance -- the model's input features.

Reads the same DEA surface reflectance the Ogungbuyi et al. (2024) paper used (nbart = NBAR +
terrain correction), for the ten bands that paper fed to its random forest:
  B2 blue, B3 green, B4 red, B5/B6/B7 red-edge 1-3, B8 NIR-1, B8A NIR-2, B11 SWIR-2, B12 SWIR-3.

Two things this does that the shadow-pilot extractor did not, both because the target here is a
polygon-mean label rather than a pixel field:
  * masks to the paddock polygon (the pilot deliberately took a 250m buffered bbox to see
    *outside* the fence). CIBO's number is a zonal mean over the paddock, so our feature must be
    the zonal mean over the same polygon or we are regressing two different footprints on
    each other.
  * writes one small parquet of per-scene band means per paddock (~KBs), not a pixel stack
    (~25MB). The pixel stack is only needed at prediction time, not training time.

nbart_* are DNs x10000; they are rescaled to 0-1 reflectance HERE so everything downstream
(training, and the pixel-level predictor) sees physical units. The shadow-pilot script's docstring
records that shelterbelts' own EVI code omits this rescale -- do not copy that here.

Must run under the DEA sandbox module:
  module use /g/data/v10/public/modules/modulefiles && module load dea/20231204
  python3 src/agriwebb/biomass/extract_s2_features.py [--limit N]

Per project discipline (see [[agriwebb-pbs-smoketest-first]]): qsub the --limit smoke-test PBS
variant of THIS script before the full job, never a hand-copied snippet.
"""
import argparse
import contextlib
import io
import os
import signal
import time
import warnings
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import xarray as xr

import datacube
from dea_tools.datahandling import load_ard
from dea_tools.spatial import xr_rasterize

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[3]
GPKG = ROOT / "output/experiment/data/biomass_training_paddocks.gpkg"
OUTDIR = Path("/scratch/xe2/cb8590/agriwebb_biomass/s2_features")

BANDS = ["nbart_blue", "nbart_green", "nbart_red",
         "nbart_red_edge_1", "nbart_red_edge_2", "nbart_red_edge_3",
         "nbart_nir_1", "nbart_nir_2", "nbart_swir_2", "nbart_swir_3"]

PRODUCTS = ["ga_s2am_ard_3", "ga_s2bm_ard_3", "ga_s2cm_ard_3"]
START_DATE = "2019-01-01"
END_DATE = "2026-08-26"          # CIBO's last observation date
RESOLUTION = 20                  # metres; see --resolution
OUTPUT_CRS = "EPSG:3577"         # GDA94 Australian Albers -- equal area, correct for zonal means
MIN_GOODDATA = 0.9               # same clear-sky gate as the shadow pilot
WALL_BUDGET_S = 9 * 3600
PER_PADDOCK_TIMEOUT_S = 900      # SIGALRM guard: a wedged libtiff read is not a Python exception


class TimeoutError_(Exception):
    pass


@contextlib.contextmanager
def time_limit(seconds):
    def _handler(signum, frame):
        raise TimeoutError_(f"exceeded {seconds}s")
    old = signal.signal(signal.SIGALRM, _handler)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=None,
                   help="Process only the first N paddocks -- for the PBS correctness check.")
    p.add_argument("--start", type=str, default=START_DATE)
    p.add_argument("--end", type=str, default=END_DATE)
    p.add_argument("--gpkg", type=str, default=None,
                   help="Override the paddock GeoPackage. Useful for a prioritised mop-up: "
                        "shards walk their list in file order, so with a state-ordered gpkg the "
                        "last states are always extracted last. Point this at a re-ordered "
                        "subset to fix coverage first.")
    p.add_argument("--shard", type=int, default=0,
                   help="This job's shard index; paddocks are split round-robin across shards.")
    p.add_argument("--n-shards", type=int, default=1,
                   help="Total shards. The work is embarrassingly parallel -- one paddock never "
                        "needs another -- so N jobs give ~N-fold speedup.")
    p.add_argument("--season-windows", action="store_true", default=True,
                   help="(default) Read short seasonal windows instead of the whole date range.")
    p.add_argument("--full-range", dest="season_windows", action="store_false",
                   help="Read every clear scene across --start..--end in ONE load_ard call. "
                        "Not recommended, and not the default, on measured evidence: a 3-paddock "
                        "PBS check over 2019-2026 (job 178859206) returned 0 of 3 -- one "
                        "OverflowError, one ValueError ('cannot convert float NaN to integer') "
                        "and one 900s timeout -- while the identical query over a one-month "
                        "window succeeds in seconds. load_ard degrades over multi-year ranges, "
                        "and it also reads a cloud mask for every scene it is about to discard.")
    p.add_argument("--window-days", type=int, default=16)
    p.add_argument("--window-months", type=str, default="1,3,5,7,9,11",
                   help="Months to sample when windowing. Six evenly-spaced months x 16 days "
                        "covers every season in every year and, measured at ~1.4s per window "
                        "per paddock, costs about a minute a paddock.")
    p.add_argument("--per-paddock-timeout", type=int, default=PER_PADDOCK_TIMEOUT_S,
                   help="SIGALRM budget per paddock. Raise it when /g/data is slow, but prefer "
                        "fewer --window-months: on 2026-09-12, 48 concurrent shards saturated "
                        "gdata/ka08 and a paddock that needs 121s from a login node took 7194s "
                        "on a compute node at 1.2% CPU efficiency, with >1000 TIFFFillTile read "
                        "errors. Concurrency past roughly 10-20 readers is counter-productive.")
    p.add_argument("--resolution", type=int, default=20,
                   help="Metres. Default 20 -- the resolution Ogungbuyi et al. resampled to, and "
                        "the cheapest read that leaves a polygon MEAN unchanged: averaging 10m "
                        "pixels over a paddock gives essentially the same number as averaging "
                        "20m ones, but reads 4x the data. Prediction can still run at 10m; only "
                        "the training features are averaged here.")
    return p.parse_args()


def build_windows(start, end, months, ndays):
    """Short windows at the given months of each year -- spread over season and year."""
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    months = [int(m) for m in months.split(",")]
    out = []
    for yr in range(s.year, e.year + 1):
        for mo in months:
            w0 = pd.Timestamp(year=yr, month=mo, day=10)
            w1 = w0 + pd.Timedelta(days=ndays)
            if w1 < s or w0 > e:
                continue
            out.append((str(max(w0, s).date()), str(min(w1, e).date())))
    return out


def load_windows(dc, query_base, windows, full_range):
    """load_ard over each window, concatenated. One call over the full range reads every scene's
    cloud mask just to discard most of them; this reads only the windows we intend to keep."""
    import xarray as xr
    if not windows:
        with contextlib.redirect_stdout(io.StringIO()):
            return load_ard(dc=dc, products=PRODUCTS, cloud_mask="s2cloudless",
                            min_gooddata=MIN_GOODDATA, measurements=BANDS,
                            time=full_range, **query_base)
    parts = []
    for (w0, w1) in windows:
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                d = load_ard(dc=dc, products=PRODUCTS, cloud_mask="s2cloudless",
                             min_gooddata=MIN_GOODDATA, measurements=BANDS,
                             time=(w0, w1), **query_base)
            if d.sizes.get("time", 0):
                parts.append(d)
        except Exception:
            continue          # an empty/cloudy window is normal, not an error
    if not parts:
        raise ValueError("no clear-sky scenes")
    return xr.concat(parts, dim="time").sortby("time")


def zonal_means(ds, mask):
    """Per-scene mean/sd/count of each band over the in-polygon, non-cloud pixels."""
    inside = ds.where(mask)
    n_total = int(mask.sum())
    rows = {"n_pixels_polygon": n_total}
    # a pixel is usable on a scene if load_ard left it unmasked (cloud/shadow/nodata -> NaN)
    valid = inside[BANDS[0]].notnull()
    rows["n_pixels_valid"] = valid.sum(dim=("x", "y")).astype("int32")
    for b in BANDS:
        rows[f"{b}_mean"] = inside[b].mean(dim=("x", "y"), skipna=True)
        rows[f"{b}_sd"] = inside[b].std(dim=("x", "y"), skipna=True)
    out = xr.Dataset({k: v for k, v in rows.items() if isinstance(v, xr.DataArray)})
    df = out.to_dataframe().reset_index()
    df["n_pixels_polygon"] = n_total
    return df


def main():
    args = parse_args()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    gdf = gpd.read_file(args.gpkg or GPKG)
    if args.n_shards > 1:
        gdf = gdf.iloc[args.shard::args.n_shards].copy()
        print(f"shard {args.shard}/{args.n_shards}: {len(gdf)} paddocks", flush=True)
    if args.limit:
        gdf = gdf.iloc[:args.limit].copy()
        print(f"--limit {args.limit}: restricting to {len(gdf)} paddocks", flush=True)
    windows = (build_windows(args.start, args.end, args.window_months, args.window_days)
               if args.season_windows else [])
    if not windows and not args.season_windows:
        print("WARNING: --full-range requested; see --help for why this is not the default.",
              flush=True)
    print(f"{len(gdf)} paddocks @ {args.resolution}m; {args.start} -> {args.end}"
          + (f"; {len(windows)} seasonal windows of {args.window_days}d" if windows else ""),
          flush=True)

    dc = datacube.Datacube(app="biomass_s2_features")
    t0 = time.time()
    n_new = n_done = n_err = 0
    errors = {}

    for i, row in gdf.iterrows():
        pid = row["ENCRYPTED_PADDOCK_ID"]
        outpath = OUTDIR / f"{pid}.parquet"
        if outpath.exists():
            n_done += 1
            continue
        if time.time() - t0 > WALL_BUDGET_S:
            print(f"Wall budget reached ({WALL_BUDGET_S}s) -- re-qsub to continue", flush=True)
            break

        minx, miny, maxx, maxy = row.geometry.bounds
        query_base = {
            "y": (miny, maxy), "x": (minx, maxx),
            "resolution": (-args.resolution, args.resolution), "crs": "epsg:4326",
            "output_crs": OUTPUT_CRS, "group_by": "solar_day",
        }
        try:
            with time_limit(args.per_paddock_timeout):
                ds = load_windows(dc, query_base, windows, (args.start, args.end))
                if ds.sizes.get("time", 0) == 0:
                    raise ValueError("no clear-sky scenes")

                # nbart DNs -> 0-1 reflectance, before any averaging
                for b in BANDS:
                    ds[b] = ds[b].where(ds[b] > 0) / 10000.0

                one = gpd.GeoDataFrame(geometry=[row.geometry], crs=gdf.crs)
                mask = xr_rasterize(one, ds, verbose=False).astype(bool)
                if int(mask.sum()) == 0:
                    raise ValueError("polygon covers no pixel centres")

                df = zonal_means(ds, mask)
        except Exception as e:
            n_err += 1
            key = "no_clear_scenes" if "no clear-sky" in str(e) else type(e).__name__
            errors[key] = errors.get(key, 0) + 1
            print(f"[{i}] {pid[:12]}: ERROR {key}: {e}", flush=True)
            if isinstance(e, TimeoutError_):
                dc = datacube.Datacube(app="biomass_s2_features")
            continue

        df.insert(0, "ENCRYPTED_PADDOCK_ID", pid)
        df.insert(1, "ENCRYPTED_FARM_ID", row["ENCRYPTED_FARM_ID"])
        df["state"] = row["state"]
        df["area_ha"] = row["area_ha"]
        df["resolution_m"] = args.resolution
        # The staging name MUST be unique per process. Shard assignments from two submissions
        # (e.g. a 40-shard wave plus a 10-shard mop-up) can hand the same paddock to two live
        # jobs; with a shared "<pid>.parquet.tmp" they would interleave writes into one file and
        # os.replace would publish a corrupt mixture. Including the OS pid makes each writer's
        # staging file private, and os.replace stays atomic, so the loser simply overwrites the
        # winner with an equally valid file.
        tmp = outpath.with_suffix(f".parquet.tmp{os.getpid()}")
        df.to_parquet(tmp, index=False)
        os.replace(tmp, outpath)
        n_new += 1
        print(f"[{i}] {pid[:12]}: {len(df)} scenes, {int(mask.sum())} px in polygon "
              f"@{args.resolution}m, elapsed={time.time() - t0:.0f}s", flush=True)

    print(f"\nDONE this run: {n_new} new, {n_done} already present, {n_err} errors", flush=True)
    print("Error breakdown:", errors, flush=True)
    print(f"Total parquet files present: {len(list(OUTDIR.glob('*.parquet')))}", flush=True)


if __name__ == "__main__":
    main()
