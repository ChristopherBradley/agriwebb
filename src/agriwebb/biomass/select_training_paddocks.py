#!/usr/bin/env python3
"""
Step 1 of the CIBO-emulation pipeline: choose the paddock sample whose Sentinel-2 reflectance
will be regressed onto CIBO's TSDM.

Why a sample and not all 8,944 paddocks: the cost of this project is the S2 read, which scales
with paddock-years. A stratified few hundred paddocks gives more independent information than
thousands of paddocks from a handful of farms -- Ogungbuyi et al. (2024) drew ~40% of its 7,760
training rows from a single farm (TAS2), which is exactly why its per-farm sensitivity analysis
varied so much. We cap per-farm contribution instead.

Selection rules (each one exists to protect the label, not to be tidy):
  * PASTURE_STATE == 'Grazing'   -- CIBO's TSDM is a pasture product; yards/laneways/feedlots are
    not pasture and would teach the model to map bare//built reflectance onto a pasture number.
  * >= MIN_CIBO_PIXELS valid 80m CIBO cells -- the label is a zonal mean over an 80m raster
    (confirmed: median implied pixel side 79.87m). A paddock covering 3 cells has a label whose
    own sampling error swamps the signal we are trying to fit.
  * >= MIN_LIVE_FRAC of 5-day steps where MEAN_TSDM actually moved -- 18.8% of consecutive CIBO
    steps repeat the previous value exactly, the signature of hold-forward gap-filling when no
    clear image landed. A paddock that is mostly held forward is mostly not an observation.
  * <= MAX_PER_FARM paddocks per farm, and spread over states.

Writes a GeoPackage with the same column conventions as shadow_pilot_paddocks.gpkg so the
extractor can be pointed at either.

Run under the DEA module (needs geopandas/pyarrow):
  module use /g/data/v10/public/modules/modulefiles && module load dea/20231204
  python3 src/agriwebb/biomass/select_training_paddocks.py [--n-paddocks 500]
"""
import argparse
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[3]
CIBO = ROOT / "output/experiment/data/cibo_tsdm_v3_beta.parquet"
PADDOCKS = "/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_paddocks_2026-08-26.csv"
OUT_GPKG = ROOT / "output/experiment/data/biomass_training_paddocks.gpkg"
OUT_JSON = ROOT / "output/experiment/data/biomass_training_paddocks_summary.json"

MIN_CIBO_PIXELS = 10        # >= ~6.4 ha of 80m cells
MIN_LIVE_FRAC = 0.70        # fraction of 5-day steps that are genuine (not hold-forward)
MAX_PER_FARM = 8
START_DATE = "2019-01-01"   # label window the extractor will also use


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--n-paddocks", type=int, default=500)
    p.add_argument("--seed", type=int, default=17)
    return p.parse_args()


def main():
    args = parse_args()

    print("Loading CIBO labels ...", flush=True)
    c = pd.read_parquet(CIBO, columns=[
        "ENCRYPTED_PADDOCK_ID", "ENCRYPTED_FARM_ID", "GEO_STATE",
        "OBSERVATION_DATE", "MEAN_TSDM", "COUNT_VALID_TSDM"])
    c = c[c.OBSERVATION_DATE >= pd.to_datetime(START_DATE).date()]

    # hold-forward detection: an exactly-repeated MEAN_TSDM on the next 5-day step
    c = c.sort_values(["ENCRYPTED_PADDOCK_ID", "OBSERVATION_DATE"])
    prev = c.groupby("ENCRYPTED_PADDOCK_ID").MEAN_TSDM.shift()
    c["is_held"] = c.MEAN_TSDM.eq(prev)

    agg = c.groupby("ENCRYPTED_PADDOCK_ID").agg(
        farm=("ENCRYPTED_FARM_ID", "first"),
        state=("GEO_STATE", "first"),
        npix=("COUNT_VALID_TSDM", "max"),
        n_obs=("MEAN_TSDM", "size"),
        n_valid=("MEAN_TSDM", "count"),
        live_frac=("is_held", lambda s: 1.0 - s.mean()),
        tsdm_mean=("MEAN_TSDM", "mean"),
        tsdm_sd=("MEAN_TSDM", "std"),
    ).reset_index()

    print(f"  {len(agg)} paddocks in CIBO since {START_DATE}", flush=True)

    elig = agg[(agg.npix >= MIN_CIBO_PIXELS)
               & (agg.live_frac >= MIN_LIVE_FRAC)
               & (agg.n_valid > 0.8 * agg.n_obs)].copy()
    print(f"  {len(elig)} pass pixel-count / live-fraction gates", flush=True)

    print("Loading paddock geometry ...", flush=True)
    p = pd.read_csv(PADDOCKS, usecols=[
        "ENCRYPTED_PADDOCK_ID", "ENCRYPTED_FARM_ID", "PADDOCK_ID", "FARM_ID",
        "LANDSIZE_HA", "PASTURE_STATE", "CROP_TYPE", "LATITUDE", "LONGITUDE", "GEOMETRY"])
    p["ENCRYPTED_PADDOCK_ID"] = p.ENCRYPTED_PADDOCK_ID.str.upper()   # CIBO stores uppercase hex
    n_before = len(p)
    p = p[p.GEOMETRY.notna()].copy()   # a few beta paddocks carry no boundary at all
    print(f"  {n_before - len(p)} paddocks dropped for null GEOMETRY", flush=True)

    m = elig.merge(p, on="ENCRYPTED_PADDOCK_ID", how="inner")
    print(f"  {len(m)} joined to geometry", flush=True)
    m = m[m.PASTURE_STATE.eq("Grazing")].copy()
    print(f"  {len(m)} are PASTURE_STATE == 'Grazing'", flush=True)

    # stratified draw: shuffle, cap per farm, then take proportionally across states with a floor
    rng = np.random.default_rng(args.seed)
    m = m.iloc[rng.permutation(len(m))].reset_index(drop=True)
    m["farm_rank"] = m.groupby("ENCRYPTED_FARM_ID").cumcount()
    m = m[m.farm_rank < MAX_PER_FARM].copy()
    print(f"  {len(m)} after capping at {MAX_PER_FARM}/farm "
          f"({m.ENCRYPTED_FARM_ID.nunique()} farms)", flush=True)

    states = m.state.value_counts()
    n_target = min(args.n_paddocks, len(m))
    # proportional allocation with a floor of 20 per state (or all, if fewer)
    alloc = {}
    for st, cnt in states.items():
        alloc[st] = max(min(cnt, 20), int(round(n_target * cnt / len(m))))
    # rescale to hit n_target
    tot = sum(alloc.values())
    if tot > n_target:
        order = sorted(alloc, key=lambda s: -alloc[s])
        i = 0
        while sum(alloc.values()) > n_target:
            st = order[i % len(order)]
            if alloc[st] > min(states[st], 20):
                alloc[st] -= 1
            i += 1

    picks = []
    for st, k in alloc.items():
        sub = m[m.state.eq(st)]
        picks.append(sub.head(min(k, len(sub))))
    sel = pd.concat(picks).reset_index(drop=True)
    print(f"\nSelected {len(sel)} paddocks across {sel.ENCRYPTED_FARM_ID.nunique()} farms", flush=True)
    print(sel.state.value_counts().to_string(), flush=True)

    geom = sel.GEOMETRY.apply(lambda s: shape(json.loads(s)))
    gdf = gpd.GeoDataFrame(
        sel[["ENCRYPTED_PADDOCK_ID", "PADDOCK_ID", "ENCRYPTED_FARM_ID", "FARM_ID", "state",
             "LANDSIZE_HA", "npix", "n_valid", "live_frac", "tsdm_mean", "tsdm_sd",
             "LATITUDE", "LONGITUDE"]].rename(columns={"LANDSIZE_HA": "area_ha"}),
        geometry=geom.values, crs="EPSG:4326")
    # guard the shapely buffer segfault seen in the 2026-09-01 pilot: drop invalid rings up front
    bad = ~gdf.geometry.is_valid
    if bad.any():
        print(f"  repairing {bad.sum()} invalid geometries", flush=True)
        gdf.loc[bad, "geometry"] = gdf.loc[bad, "geometry"].buffer(0)
    gdf = gdf[gdf.geometry.is_valid & ~gdf.geometry.is_empty].copy()

    OUT_GPKG.parent.mkdir(parents=True, exist_ok=True)
    gdf.to_file(OUT_GPKG, driver="GPKG")
    summary = {
        "n_paddocks": int(len(gdf)),
        "n_farms": int(gdf.ENCRYPTED_FARM_ID.nunique()),
        "by_state": gdf.state.value_counts().to_dict(),
        "area_ha": {k: float(v) for k, v in gdf.area_ha.describe().items()},
        "cibo_pixels": {k: float(v) for k, v in gdf.npix.describe().items()},
        "live_frac": {k: float(v) for k, v in gdf.live_frac.describe().items()},
        "gates": {"min_cibo_pixels": MIN_CIBO_PIXELS, "min_live_frac": MIN_LIVE_FRAC,
                  "max_per_farm": MAX_PER_FARM, "start_date": START_DATE},
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2))
    print(f"\nWrote {OUT_GPKG}\nWrote {OUT_JSON}", flush=True)


if __name__ == "__main__":
    main()
