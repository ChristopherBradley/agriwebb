#!/usr/bin/env python3
"""
Step 4: train a Sentinel-2 -> TSDM model that reproduces CIBO's paddock biomass numbers.

Replicates the Ogungbuyi et al. (2024) "SPECTRA-FOR" recipe -- scikit-learn random forest over
ten raw Sentinel-2 surface-reflectance bands, grid search over n_estimators {50,100,150} and
max_depth {None,5,10} -- and then reports what that recipe hides.

WHY TWO SPLITS ARE REPORTED, AND WHICH ONE TO BELIEVE
The paper partitioned its 7,760 samples 75/25 at random. That number is not a generalisation
estimate for this dataset: consecutive scenes of the same paddock are near-duplicates (CIBO's
TSDM moves a median of 84 kg DM/ha per 5-day step), so a random split puts a paddock's Tuesday in
train and its Thursday in test. The honest question for "can I use this at a location outside the
AgriWebb dataset" is answered by holding out whole FARMS. Both are reported:
    random    -- comparable to the paper's protocol
    by-farm   -- GroupKFold on ENCRYPTED_FARM_ID; the number that predicts new-location behaviour
and the gap between them is itself the result worth reading.

The paper's headline R2=0.87 is likewise a MONTHLY-AGGREGATE figure, not a per-scene one (its
per-scene R2 was 0.53). Both are reported here at both splits so the comparison is like for like.

  python3 src/agriwebb/biomass/train_model.py [--target MEAN_TSDM] [--quick]
"""
import argparse
import json
import os
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GridSearchCV, GroupShuffleSplit

ROOT = Path(__file__).resolve().parents[3]
TABLE = ROOT / "output/experiment/data/biomass_training_table.parquet"
MODELDIR = ROOT / "output/experiment/models"
RESULTS = ROOT / "output/experiment/data/biomass_model_results.json"

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import BANDS, INDEX_FEATURES, band_feature_names   # single source of truth

BAND_FEATURES = band_feature_names("_mean")

# n_jobs=-1 asks joblib for one worker per visible core. On a Gadi login node that overshoots the
# per-user thread limit and dies inside ThreadPool; inside PBS it would also oversubscribe the
# cpuset. Take the job's real allocation instead.
N_JOBS = int(os.environ.get("PBS_NCPUS", 4))


def metrics(y, yhat):
    return {"n": int(len(y)), "r2": float(r2_score(y, yhat)),
            "rmse": float(np.sqrt(mean_squared_error(y, yhat))),
            "mae": float(mean_absolute_error(y, yhat)),
            "bias": float(np.mean(yhat - y))}


def monthly_metrics(df, y, yhat):
    """Paper-comparable: collapse to paddock-month means before scoring."""
    d = pd.DataFrame({"pid": df.ENCRYPTED_PADDOCK_ID.values,
                      "ym": pd.to_datetime(df.scene_date).dt.to_period("M").astype(str),
                      "y": y, "yhat": yhat})
    g = d.groupby(["pid", "ym"]).mean(numeric_only=True)
    return metrics(g.y.values, g.yhat.values)


def evaluate(name, model, X, y, df, groups, seed=0):
    """Out-of-fold predictions under both split protocols."""
    out = {}
    # --- by-farm: GroupKFold, out-of-fold over all rows
    oof = np.full(len(y), np.nan)
    gkf = GroupKFold(n_splits=5)
    for tr, te in gkf.split(X, y, groups):
        m = model.__class__(**model.get_params())
        m.fit(X[tr], y[tr])
        oof[te] = m.predict(X[te])
    out["by_farm"] = metrics(y, oof)
    out["by_farm_monthly"] = monthly_metrics(df, y, oof)
    out["by_farm_oof"] = oof

    # --- random: the paper's 75/25, ignoring paddock/farm structure
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(y))
    cut = int(0.75 * len(y))
    tr, te = idx[:cut], idx[cut:]
    m = model.__class__(**model.get_params())
    m.fit(X[tr], y[tr])
    pred = m.predict(X[te])
    out["random"] = metrics(y[te], pred)
    out["random_monthly"] = monthly_metrics(df.iloc[te], y[te], pred)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default="MEAN_TSDM")
    ap.add_argument("--quick", action="store_true", help="Skip the grid search; use the paper's optimum.")
    ap.add_argument("--max-rows", type=int, default=None)
    ap.add_argument("--compositional", action="store_true",
                    help="Also fit MEAN_GREEN_TSDM and MEAN_DRY_TSDM separately and sum them. "
                         "CIBO's own MEAN_TSDM is exactly GREEN_TSDM + DRY_TSDM (verified to "
                         "within 1 kg on 200k rows), and the two components have different "
                         "spectral signatures -- green in the red-edge/NIR, senesced matter in "
                         "the SWIR pair -- so fitting them apart can beat fitting the sum.")
    args = ap.parse_args()

    print(f"n_jobs={N_JOBS} (PBS_NCPUS={os.environ.get('PBS_NCPUS', 'unset')})", flush=True)
    df = pd.read_parquet(TABLE)
    if args.max_rows and len(df) > args.max_rows:
        df = df.sample(args.max_rows, random_state=0).reset_index(drop=True)
    df = df.dropna(subset=[args.target]).reset_index(drop=True)
    print(f"{len(df)} rows | {df.ENCRYPTED_PADDOCK_ID.nunique()} paddocks | "
          f"{df.ENCRYPTED_FARM_ID.nunique()} farms | target={args.target}", flush=True)

    y = df[args.target].values.astype(float)
    groups = df.ENCRYPTED_FARM_ID.values
    results = {"target": args.target, "n_rows": int(len(df)),
               "n_paddocks": int(df.ENCRYPTED_PADDOCK_ID.nunique()),
               "n_farms": int(df.ENCRYPTED_FARM_ID.nunique()),
               "date_min": str(pd.to_datetime(df.scene_date).min().date()),
               "date_max": str(pd.to_datetime(df.scene_date).max().date()),
               "feature_sets": {}, "models": {}}

    # ---- grid search, on the paper's feature set, scored by-farm (not randomly) ----
    Xb = df[BAND_FEATURES].values.astype(np.float32)
    if args.quick:
        best = {"n_estimators": 150, "max_depth": None}
        print("--quick: using the paper's reported optimum n=150, depth=None", flush=True)
    else:
        print("Grid search (by-farm CV) ...", flush=True)
        t0 = time.time()
        gs = GridSearchCV(
            RandomForestRegressor(random_state=0, n_jobs=N_JOBS),
            {"n_estimators": [50, 100, 150], "max_depth": [None, 5, 10]},
            cv=GroupKFold(n_splits=3), scoring="r2", n_jobs=1)
        gs.fit(Xb, y, groups=groups)
        best = gs.best_params_
        print(f"  best={best}  cv_r2={gs.best_score_:.4f}  ({time.time()-t0:.0f}s)", flush=True)
        results["grid_search"] = {"best_params": best, "best_cv_r2": float(gs.best_score_),
                                  "note": "scored with GroupKFold on farm, not a random split"}

    # "evi_only" and "indices_only" are not competitors -- they answer a specific downstream
    # question: the shelterbelts rasters carry EVI (and NDVI/GRNDVI) per pixel, so knowing what a
    # single index can and cannot recover of CIBO's TSDM decides whether that work needs the full
    # ten-band read or can calibrate off an index it already has.
    # "ssd_4band" replicates the paper's synthetic-SuperDove comparison: blue/green/red/NIR only,
    # the four bands a SuperDove-class sensor carries. "no_swir" isolates what the SWIR pair is
    # worth, which matters because senesced dry matter -- a third of the median paddock's TSDM,
    # and a term CIBO models explicitly -- has no greenness signature at all.
    VNIR = [f"{b}_mean" for b in
            ["nbart_blue", "nbart_green", "nbart_red", "nbart_nir_1"]]
    NO_SWIR = [f for f in BAND_FEATURES if "swir" not in f]
    feature_sets = {
        "paper_10band": BAND_FEATURES,
        "bands_plus_indices": BAND_FEATURES + INDEX_FEATURES,
        "indices_only": INDEX_FEATURES,
        "ssd_4band_superdove": VNIR,
        "no_swir": NO_SWIR,
        "evi_only": ["evi"],
        "evi_ndvi_grndvi": ["evi", "ndvi", "gndvi"],
    }

    oof_store = {}
    for fs_name, feats in feature_sets.items():
        feats = [f for f in feats if f in df.columns]
        X = df[feats].values.astype(np.float32)
        results["feature_sets"][fs_name] = feats

        for mdl_name, mdl in [
            ("rf", RandomForestRegressor(random_state=0, n_jobs=N_JOBS, **best)),
            ("hgb", HistGradientBoostingRegressor(random_state=0, max_iter=400,
                                                  learning_rate=0.08, max_leaf_nodes=63)),
        ]:
            key = f"{fs_name}|{mdl_name}"
            t0 = time.time()
            ev = evaluate(key, mdl, X, y, df, groups)
            oof_store[key] = ev.pop("by_farm_oof")
            ev["fit_seconds"] = round(time.time() - t0, 1)
            results["models"][key] = ev
            bf, rn = ev["by_farm"], ev["random"]
            print(f"{key:28s} by-farm R2={bf['r2']:+.3f} RMSE={bf['rmse']:6.0f} "
                  f"MAE={bf['mae']:5.0f} | random R2={rn['r2']:+.3f} RMSE={rn['rmse']:6.0f} "
                  f"| monthly by-farm R2={ev['by_farm_monthly']['r2']:+.3f} ({ev['fit_seconds']}s)",
                  flush=True)

    # ---- pick the best by-farm model, refit on everything, persist ----
    bestkey = max(results["models"], key=lambda k: results["models"][k]["by_farm"]["r2"])
    fs_name, mdl_name = bestkey.split("|")
    feats = results["feature_sets"][fs_name]
    X = df[feats].values.astype(np.float32)
    final = (RandomForestRegressor(random_state=0, n_jobs=N_JOBS, **best) if mdl_name == "rf"
             else HistGradientBoostingRegressor(random_state=0, max_iter=400,
                                                learning_rate=0.08, max_leaf_nodes=63))
    final.fit(X, y)
    results["selected_model"] = bestkey

    # permutation importance on held-out folds is expensive; RF impurity importance is enough
    # to answer "which bands carry the signal", the paper's Fig. 6 question
    if hasattr(final, "feature_importances_"):
        imp = sorted(zip(feats, final.feature_importances_), key=lambda t: -t[1])
        results["feature_importance"] = [{"feature": f, "importance": float(v)} for f, v in imp]
        print("\nTop features:", ", ".join(f"{f}={v:.3f}" for f, v in imp[:8]), flush=True)

    # ---- leave-one-STATE-out: the strictest read on "will this travel?" ----
    # Farm-held-out answers "a farm I have not seen". The stated use is a location outside the
    # AgriWebb dataset entirely, which can mean a region whose pasture systems, species mix and
    # climate are absent from training. Holding out a whole state tests that directly, and the
    # gap between this and the by-farm number is the cost of extrapolating to a new region.
    loso = {}
    Xb_sel = df[feats].values.astype(np.float32)
    for st in sorted(df.state.dropna().unique()):
        te = df.state.eq(st).values
        tr = ~te
        if te.sum() < 50 or tr.sum() < 500 or df.loc[tr, "state"].nunique() < 2:
            continue
        mm = (RandomForestRegressor(random_state=0, n_jobs=N_JOBS, **best) if mdl_name == "rf"
              else HistGradientBoostingRegressor(random_state=0, max_iter=400,
                                                 learning_rate=0.08, max_leaf_nodes=63))
        mm.fit(Xb_sel[tr], y[tr])
        loso[st] = metrics(y[te], mm.predict(Xb_sel[te]))
    results["leave_one_state_out"] = loso
    if loso:
        print("\nLeave-one-state-out (trained without that state entirely):", flush=True)
        for st, mv in sorted(loso.items(), key=lambda t: -t[1]["r2"]):
            print(f"  {st:20s} n={mv['n']:6d} R2={mv['r2']:+.3f} RMSE={mv['rmse']:6.0f} "
                  f"MAE={mv['mae']:5.0f} bias={mv['bias']:+.0f}", flush=True)

    # per-state generalisation, from the by-farm out-of-fold predictions of the selected model
    oof = oof_store[bestkey]
    per_state = {}
    for st, g in df.groupby("state"):
        i = g.index.values
        if len(i) >= 50:
            per_state[st] = metrics(y[i], oof[i])
    results["by_state_out_of_fold"] = per_state
    print("\nPer-state (by-farm out-of-fold):", flush=True)
    for st, m in sorted(per_state.items(), key=lambda t: -t[1]["r2"]):
        print(f"  {st:20s} n={m['n']:6d} R2={m['r2']:+.3f} RMSE={m['rmse']:6.0f} "
              f"MAE={m['mae']:5.0f} bias={m['bias']:+.0f}", flush=True)

    # ---- compositional variant: fit the two components CIBO itself sums ----
    if args.compositional and {"MEAN_GREEN_TSDM", "MEAN_DRY_TSDM"} <= set(df.columns):
        sub = df.dropna(subset=["MEAN_GREEN_TSDM", "MEAN_DRY_TSDM"])
        if len(sub) > 500:
            Xc = sub[feats].values.astype(np.float32)
            gc = sub.ENCRYPTED_FARM_ID.values
            comp_oof = {}
            for tgt in ["MEAN_GREEN_TSDM", "MEAN_DRY_TSDM"]:
                yy = sub[tgt].values.astype(float)
                o = np.full(len(yy), np.nan)
                for tr, te in GroupKFold(n_splits=5).split(Xc, yy, gc):
                    mm = (RandomForestRegressor(random_state=0, n_jobs=N_JOBS, **best)
                          if mdl_name == "rf" else
                          HistGradientBoostingRegressor(random_state=0, max_iter=400,
                                                        learning_rate=0.08, max_leaf_nodes=63))
                    mm.fit(Xc[tr], yy[tr])
                    o[te] = mm.predict(Xc[te])
                comp_oof[tgt] = o
                results["models"][f"{bestkey}|{tgt}"] = {"by_farm": metrics(yy, o)}
            summed = comp_oof["MEAN_GREEN_TSDM"] + comp_oof["MEAN_DRY_TSDM"]
            direct = oof[sub.index.values]
            results["compositional"] = {
                "green_by_farm": metrics(sub.MEAN_GREEN_TSDM.values, comp_oof["MEAN_GREEN_TSDM"]),
                "dry_by_farm": metrics(sub.MEAN_DRY_TSDM.values, comp_oof["MEAN_DRY_TSDM"]),
                "summed_vs_total": metrics(sub[args.target].values, summed),
                "direct_vs_total_same_rows": metrics(sub[args.target].values, direct),
            }
            cs, cd = results["compositional"]["summed_vs_total"], \
                results["compositional"]["direct_vs_total_same_rows"]
            print(f"\nCompositional (green+dry summed): R2={cs['r2']:+.3f} RMSE={cs['rmse']:.0f}"
                  f"   vs direct on the same rows: R2={cd['r2']:+.3f} RMSE={cd['rmse']:.0f}",
                  flush=True)

    MODELDIR.mkdir(parents=True, exist_ok=True)
    tag = args.target.lower()
    joblib.dump({"model": final, "features": feats, "target": args.target,
                 "band_order": BANDS, "reflectance_scale": "0-1 (nbart DN / 10000)",
                 "trained": time.strftime("%Y-%m-%d"), "selected": bestkey,
                 "by_farm_r2": results["models"][bestkey]["by_farm"]["r2"]},
                MODELDIR / f"cibo_emulator_{tag}.joblib")
    df_out = df[["ENCRYPTED_PADDOCK_ID", "ENCRYPTED_FARM_ID", "state", "scene_date", args.target]].copy()
    df_out["oof_pred"] = oof
    df_out.to_parquet(ROOT / f"output/experiment/data/biomass_oof_{tag}.parquet", index=False)

    RESULTS.write_text(json.dumps(results, indent=2, default=str)) if args.target == "MEAN_TSDM" \
        else (ROOT / f"output/experiment/data/biomass_model_results_{tag}.json").write_text(
            json.dumps(results, indent=2, default=str))
    print(f"\nSelected: {bestkey}")
    print(f"Wrote {MODELDIR / f'cibo_emulator_{tag}.joblib'}", flush=True)


if __name__ == "__main__":
    main()
