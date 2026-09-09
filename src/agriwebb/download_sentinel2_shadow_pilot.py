#!/usr/bin/env python3
"""
Idea N / shadow-distance experiment, Phase A+B data pull. Downloads Sentinel-2 (10m, EPSG:3857)
for the 200 pilot paddocks in output/experiment/data/shadow_pilot_paddocks.gpkg, 2023-01-01 to
2026-08-31 (~3.7 years, enough clear-sky scenes across all seasons for the sun-angle/shadow-
rotation diagnostic in Phase B). Computes EVI and NDVI on properly rescaled reflectance (nbart_*
bands are raw DNs x10000 -- confirmed via a live test pull, see test_sentinel2_pull.py; shelterbelts'
own EVI code does NOT rescale, which is fine for their ML-feature use but gives physically
meaningless values (median ~1.1, range roughly -5 to +8) -- not acceptable here since these values
need to be interpretable and later calibrated against CIBO TSDM).

Must run under the DEA sandbox module (not the shelterbelts conda env):
  module use /g/data/v10/public/modules/modulefiles && module load dea/20231204
  python3 src/agriwebb/download_sentinel2_shadow_pilot.py [--limit N]
Meant to run as a PBS batch job (pbs_scripts/download_sentinel2_shadow_pilot.pbs, or the
smoke-test variant pbs_scripts/download_sentinel2_shadow_pilot_smoketest.pbs which passes
--limit) -- one .nc file per paddock in OUTDIR, skipped on resume if already present, so a
walltime cutoff just means re-qsub.

2026-08-31 correctness-check discipline (per user feedback after a full-scale run wasted a PBS job
on an untested bug): before scaling up, always run THIS SAME SCRIPT with --limit 3 (or similar) as
a real PBS job first, not a hand-copied interactive snippet -- a snippet doesn't exercise the exact
code path (that's how the load_ard(verbose=...) bug shipped to the first full run undetected).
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

import datacube
from dea_tools.datahandling import load_ard

warnings.filterwarnings("ignore")

GPKG = "output/experiment/data/shadow_pilot_paddocks.gpkg"
OUTDIR = "/scratch/xe2/cb8590/agriwebb_shadow_pilot/sentinel2"
BUFFER_M = 250
START_DATE = "2023-01-01"
END_DATE = "2026-08-31"
WALL_BUDGET_S = 9 * 3600  # stay under a 10h PBS walltime, leave time for a clean final save
PER_PADDOCK_TIMEOUT_S = 600  # 2026-08-31: a PBS run stalled on a single paddock with near-zero
# CPU usage for 10+ min, spewing repeated libtiff "TIFFFillTile: Read error at row 4294967295"
# errors from what looks like a stuck/looping low-level read -- not a catchable Python exception,
# so a plain try/except can't stop it. SIGALRM forcibly interrupts the blocking call so one bad
# paddock can't burn the whole walltime budget with zero progress.


class TimeoutError_(Exception):
    pass


@contextlib.contextmanager
def time_limit(seconds):
    def _handler(signum, frame):
        raise TimeoutError_(f"exceeded {seconds}s")
    old_handler = signal.signal(signal.SIGALRM, _handler)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_handler)


def compute_indices(ds):
    B2 = ds["nbart_blue"] / 10000.0
    B3 = ds["nbart_green"] / 10000.0
    B4 = ds["nbart_red"] / 10000.0
    B8 = ds["nbart_nir_1"] / 10000.0
    ds["evi"] = 2.5 * (B8 - B4) / (B8 + 6 * B4 - 7.5 * B2 + 1)
    ds["ndvi"] = (B8 - B4) / (B8 + B4)
    ds["grndvi"] = (B8 - B3 + B4) / (B8 + B3 + B4)
    return ds.drop_vars(["nbart_blue", "nbart_green", "nbart_red", "nbart_nir_1"])


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=None,
                    help="Process only the first N paddocks -- for a small PBS correctness check "
                         "before running the full pilot.")
    return p.parse_args()


def main():
    args = parse_args()
    Path(OUTDIR).mkdir(parents=True, exist_ok=True)
    gdf = gpd.read_file(GPKG)
    if args.limit:
        gdf = gdf.iloc[:args.limit].copy()
        print(f"--limit {args.limit}: restricting to {len(gdf)} paddocks", flush=True)
    gdf_3577 = gdf.to_crs("EPSG:3577")
    gdf_3577["geometry"] = gdf_3577.geometry.buffer(BUFFER_M)
    gdf_buf = gdf_3577.to_crs("EPSG:4326")

    dc = datacube.Datacube(app="shadow_pilot_download")
    t_start = time.time()
    n_done, n_new, n_errors = 0, 0, 0
    errors = {}

    for i, row in gdf_buf.iterrows():
        paddock_id = gdf.loc[i, "PADDOCK_ID"]
        outpath = os.path.join(OUTDIR, f"{paddock_id}.nc")
        if os.path.exists(outpath):
            n_done += 1
            continue
        if time.time() - t_start > WALL_BUDGET_S:
            print(f"Wall budget ({WALL_BUDGET_S}s) reached, stopping early -- rerun to continue", flush=True)
            break

        minx, miny, maxx, maxy = row.geometry.bounds
        query = {
            "y": (miny, maxy), "x": (minx, maxx), "time": (START_DATE, END_DATE),
            "resolution": (-10, 10), "crs": "epsg:4326", "output_crs": "EPSG:3857",
            "group_by": "solar_day",
        }
        try:
            with time_limit(PER_PADDOCK_TIMEOUT_S):
                with contextlib.redirect_stdout(io.StringIO()):
                    ds = load_ard(
                        dc=dc, products=["ga_s2am_ard_3", "ga_s2bm_ard_3", "ga_s2cm_ard_3"],
                        cloud_mask="s2cloudless", min_gooddata=0.9,
                        measurements=["nbart_blue", "nbart_green", "nbart_red", "nbart_nir_1"],
                        **query,
                    )
        except Exception as e:
            n_errors += 1
            err_key = f"{type(e).__name__}"
            errors[err_key] = errors.get(err_key, 0) + 1
            print(f"[{i}] {paddock_id}: ERROR {err_key}: {e}", flush=True)
            if isinstance(e, TimeoutError_):
                # the datacube connection itself may be wedged after a forcibly-interrupted read;
                # reconnect rather than risk every subsequent paddock also hanging.
                dc = datacube.Datacube(app="shadow_pilot_download")
            continue

        if ds.dims.get("time", 0) == 0:
            n_errors += 1
            errors["no_clear_scenes"] = errors.get("no_clear_scenes", 0) + 1
            print(f"[{i}] {paddock_id}: no clear-sky scenes, skipping", flush=True)
            continue

        ds = compute_indices(ds)
        ds = ds.astype(np.float32)
        ds.attrs["paddock_id"] = paddock_id
        ds.attrs["buffer_m"] = BUFFER_M
        # load_ard's time coord carries "units" in both .attrs and .encoding; xarray's CF time
        # encoder refuses to overwrite attrs with its own computed units in that case (2026-09-01).
        ds.time.attrs.pop("units", None)
        tmp_outpath = outpath + ".tmp"
        ds.to_netcdf(tmp_outpath)
        os.replace(tmp_outpath, outpath)
        n_new += 1
        print(f"[{i}] {paddock_id}: saved {ds.dims['time']} scenes, "
              f"{ds.dims['y']}x{ds.dims['x']} px, elapsed={time.time() - t_start:.0f}s", flush=True)

    print(f"\nDONE this run: {n_new} new, {n_done} already present, {n_errors} errors", flush=True)
    print("Error breakdown:", errors, flush=True)
    total_present = len([f for f in os.listdir(OUTDIR) if f.endswith(".nc")])
    print(f"Total paddocks with output so far: {total_present}/{len(gdf)}", flush=True)


if __name__ == "__main__":
    main()
