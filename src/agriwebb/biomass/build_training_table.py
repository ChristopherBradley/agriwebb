#!/usr/bin/env python3
"""
Step 3: join per-scene Sentinel-2 zonal reflectance (step 2) to CIBO's TSDM label, producing the
table the random forest trains on.

The join is the delicate part, for two reasons discovered by profiling the CIBO table directly:

 1. CIBO is gap-filled. Every one of the 8,944 paddocks carries a value on every one of the 705
    five-day dates, cloud or no cloud. 18.8% of consecutive steps repeat the previous MEAN_TSDM
    *exactly* -- the signature of hold-forward filling when no clear image landed. Training on a
    held value teaches the model to predict a stale number from fresh reflectance. Those rows are
    dropped here (--keep-held disables, for the sensitivity check only).

 2. CIBO dates are composite endpoints, not acquisition dates. A scene acquired on day d belongs
    to the composite that closes on or after d. We assign D = the smallest CIBO date >= d within
    MAX_GAP_DAYS, and keep `days_gap` so the choice can be re-tested rather than assumed --
    --lag-scan reports label agreement across candidate rules instead of trusting this one.

Vegetation indices are computed here (not in the extractor) so the index set can be changed
without re-reading a single satellite scene. They are computed from the already-averaged band
means, which is the correct order for a paddock-level model: CIBO's own label is a mean of
per-pixel TSDM, and we are matching its footprint, not reconstructing its per-pixel algebra.

Run under the DEA module:
  python3 src/agriwebb/biomass/build_training_table.py [--lag-scan]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import BANDS, INDEX_FEATURES, add_indices_df

ROOT = Path(__file__).resolve().parents[3]
FEATDIR = Path("/scratch/xe2/cb8590/agriwebb_biomass/s2_features")
CIBO = ROOT / "output/experiment/data/cibo_tsdm_v3_beta.parquet"
OUT = ROOT / "output/experiment/data/biomass_training_table.parquet"
OUT_JSON = ROOT / "output/experiment/data/biomass_training_table_summary.json"

MAX_GAP_DAYS = 5
LABELS = ["MEAN_TSDM", "MEAN_GREEN_TSDM", "MEAN_DRY_TSDM",
          "MEAN_GREEN", "MEAN_DRY_FC", "MEAN_BARE"]


def add_indices(df):
    """Delegates to features.py -- see the note there on train/apply drift."""
    return add_indices_df(df, suffix="_mean")


def load_features(featdir=None):
    files = sorted(Path(featdir or FEATDIR).glob("*.parquet"))
    if not files:
        raise SystemExit(f"No feature parquets in {featdir or FEATDIR} -- run step 2 first.")
    print(f"Loading {len(files)} paddock feature files ...", flush=True)
    # Read defensively. During the 2026-09-12 run two submissions (a 40-shard wave and a 10-shard
    # mop-up) could hand the same paddock to two live jobs, which shared one
    # "<paddock>.parquet.tmp" staging name -- since fixed to include the pid, but files written
    # before the fix could be a corrupt interleave. A bad file must be named and skipped, not
    # allowed to abort the build or, worse, be silently half-read.
    parts, bad = [], []
    need = {f"{b}_mean" for b in BANDS} | {"time", "ENCRYPTED_PADDOCK_ID", "n_pixels_valid"}
    for p in files:
        try:
            d = pd.read_parquet(p)
            missing = need - set(d.columns)
            if missing or len(d) == 0:
                bad.append((p.name, f"missing {sorted(missing)}" if missing else "empty"))
                continue
            parts.append(d)
        except Exception as e:
            bad.append((p.name, f"{type(e).__name__}: {e}"))
    if bad:
        print(f"  WARNING: skipped {len(bad)} unreadable/incomplete file(s):", flush=True)
        for name, why in bad[:10]:
            print(f"    {name[:16]}... {why}", flush=True)
        print("  Delete those files and re-run the extractor to recover them.", flush=True)
    if not parts:
        raise SystemExit("No readable feature files.")
    print(f"  {len(parts)} files read cleanly", flush=True)
    df = pd.concat(parts, ignore_index=True)
    df["scene_date"] = pd.to_datetime(df["time"]).dt.tz_localize(None).dt.normalize()
    return df


def load_labels():
    print("Loading CIBO labels ...", flush=True)
    cols = ["ENCRYPTED_PADDOCK_ID", "OBSERVATION_DATE", "MEAN_TSDM", "MEAN_GREEN_TSDM",
            "MEAN_DRY_TSDM", "MEAN_GREEN", "MEAN_NON_GREEN", "MEAN_BARE", "COUNT_VALID_TSDM"]
    c = pd.read_parquet(CIBO, columns=cols)
    c = c.rename(columns={"MEAN_NON_GREEN": "MEAN_DRY_FC"})
    c["OBSERVATION_DATE"] = pd.to_datetime(c["OBSERVATION_DATE"])
    c = c.sort_values(["ENCRYPTED_PADDOCK_ID", "OBSERVATION_DATE"])
    prev = c.groupby("ENCRYPTED_PADDOCK_ID").MEAN_TSDM.shift()
    c["is_held"] = c.MEAN_TSDM.eq(prev)
    return c


def match(feat, lab, max_gap):
    """Assign each scene to the first CIBO composite closing on or after it."""
    out = []
    lab_idx = {k: v for k, v in lab.groupby("ENCRYPTED_PADDOCK_ID")}
    for pid, g in feat.groupby("ENCRYPTED_PADDOCK_ID"):
        l = lab_idx.get(pid)
        if l is None:
            continue
        m = pd.merge_asof(
            g.sort_values("scene_date"),
            l[["OBSERVATION_DATE", "is_held", "COUNT_VALID_TSDM"] + LABELS]
             .sort_values("OBSERVATION_DATE"),
            left_on="scene_date", right_on="OBSERVATION_DATE",
            direction="forward", tolerance=pd.Timedelta(days=max_gap))
        out.append(m)
    m = pd.concat(out, ignore_index=True)
    m["days_gap"] = (m.OBSERVATION_DATE - m.scene_date).dt.days
    return m


def lag_scan(feat, lab):
    """Which matching rule actually aligns best? Reported, not assumed."""
    print("\n--- lag scan: |corr(NDVI, MEAN_TSDM)| by matching rule ---", flush=True)
    rows = []
    for direction in ["forward", "backward", "nearest"]:
        for tol in [3, 5, 8, 10]:
            out = []
            lab_idx = {k: v for k, v in lab.groupby("ENCRYPTED_PADDOCK_ID")}
            for pid, g in feat.groupby("ENCRYPTED_PADDOCK_ID"):
                l = lab_idx.get(pid)
                if l is None:
                    continue
                out.append(pd.merge_asof(
                    g.sort_values("scene_date"),
                    l[["OBSERVATION_DATE", "is_held", "MEAN_TSDM"]].sort_values("OBSERVATION_DATE"),
                    left_on="scene_date", right_on="OBSERVATION_DATE",
                    direction=direction, tolerance=pd.Timedelta(days=tol)))
            m = pd.concat(out, ignore_index=True)
            m = m[(~m.is_held.fillna(True)) & m.MEAN_TSDM.notna()]
            m = add_indices(m)
            if len(m) < 100:
                continue
            r = m[["ndvi", "MEAN_TSDM"]].corr().iloc[0, 1]
            rows.append({"direction": direction, "tol_days": tol, "n": len(m), "corr_ndvi": r})
            print(f"  {direction:9s} tol={tol:2d}d  n={len(m):7d}  corr(NDVI,TSDM)={r:+.4f}",
                  flush=True)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lag-scan", action="store_true",
                    help="Report label agreement across candidate matching rules, then exit.")
    ap.add_argument("--keep-held", action="store_true",
                    help="Keep hold-forward CIBO rows (sensitivity check only -- not for training).")
    ap.add_argument("--max-gap", type=int, default=MAX_GAP_DAYS)
    ap.add_argument("--featdir", default=None, help="Override the feature directory.")
    ap.add_argument("--out", default=None, help="Override the output parquet path.")
    args = ap.parse_args()

    feat = load_features(args.featdir)
    lab = load_labels()
    lab = lab[lab.ENCRYPTED_PADDOCK_ID.isin(feat.ENCRYPTED_PADDOCK_ID.unique())]

    if args.lag_scan:
        rows = lag_scan(feat, lab)
        (ROOT / "output/experiment/data/biomass_lag_scan.json").write_text(json.dumps(rows, indent=2))
        return

    m = match(feat, lab, args.max_gap)
    n_all = len(m)
    m = m[m.MEAN_TSDM.notna()].copy()
    n_lab = len(m)
    if not args.keep_held:
        m = m[~m.is_held.fillna(True)].copy()
    n_live = len(m)

    # a scene that is mostly cloud inside the fence gives a mean over a handful of pixels
    m["frac_valid"] = m.n_pixels_valid / m.n_pixels_polygon
    m = m[m.frac_valid >= 0.8].copy()
    n_clear = len(m)

    # Two clear scenes can land inside the same 5-day CIBO window (S2A and S2B both pass), which
    # would give them one shared label. Keeping both is mild label noise under farm-grouped CV but
    # a genuine duplicate under the paper's random split, so keep only the scene closest to the
    # composite's closing date.
    n_pre_dedup = len(m)
    m = (m.sort_values("days_gap")
           .drop_duplicates(subset=["ENCRYPTED_PADDOCK_ID", "OBSERVATION_DATE"], keep="first")
           .sort_values(["ENCRYPTED_PADDOCK_ID", "scene_date"]).reset_index(drop=True))
    n_dedup = len(m)

    m = add_indices(m)
    m = m.replace([np.inf, -np.inf], np.nan)
    m = m.dropna(subset=[f"{b}_mean" for b in BANDS] + ["MEAN_TSDM"])
    n_final = len(m)

    print(f"\nscenes matched to a CIBO date : {n_all}")
    print(f"  with a non-null label        : {n_lab}")
    print(f"  after dropping held-forward  : {n_live}")
    print(f"  after >=80% clear in-polygon : {n_clear}")
    print(f"  after 1-scene-per-composite  : {n_dedup}  (dropped {n_pre_dedup - n_dedup})")
    print(f"  after dropping NaN/inf feats : {n_final}")
    print(f"\npaddocks: {m.ENCRYPTED_PADDOCK_ID.nunique()}  farms: {m.ENCRYPTED_FARM_ID.nunique()}")
    print(f"dates   : {m.scene_date.min().date()} -> {m.scene_date.max().date()}")
    print(f"\nMEAN_TSDM: {m.MEAN_TSDM.describe(percentiles=[.05,.5,.95]).round(1).to_dict()}")

    out_path = Path(args.out) if args.out else OUT
    out_path.parent.mkdir(parents=True, exist_ok=True)
    m.to_parquet(out_path, index=False)
    summary = {
        "n_scenes_matched": int(n_all), "n_labelled": int(n_lab), "n_live": int(n_live),
        "n_clear": int(n_clear), "n_dedup": int(n_dedup), "n_final": int(n_final),
        "n_paddocks": int(m.ENCRYPTED_PADDOCK_ID.nunique()),
        "n_farms": int(m.ENCRYPTED_FARM_ID.nunique()),
        "date_min": str(m.scene_date.min().date()), "date_max": str(m.scene_date.max().date()),
        "max_gap_days": args.max_gap, "kept_held": bool(args.keep_held),
        "days_gap_counts": m.days_gap.value_counts().sort_index().to_dict(),
        "tsdm": {k: float(v) for k, v in m.MEAN_TSDM.describe().items()},
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2, default=str))
    print(f"\nWrote {out_path}\nWrote {OUT_JSON}")


if __name__ == "__main__":
    main()
