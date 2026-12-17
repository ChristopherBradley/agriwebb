#!/usr/bin/env python3
"""
The EVI -> biomass calibration, stated honestly.

The shelterbelts work wants to turn EVI into kg DM/ha. This script answers that directly from the
matched Sentinel-2 / CIBO training table, in three parts:

  1. The empirical curve: median CIBO TSDM in each EVI bin, with the 10-90th percentile spread.
     The spread is the point. A calibration curve without it invites reading a single EVI value as
     a single biomass value, which the data does not support.
  2. What EVI alone actually buys: R2 and RMSE of an EVI-only fit, against the full ten-band
     model on identical rows and the same farm-held-out folds.
  3. Why it falls short, mechanistically: CIBO's TSDM is GREEN_TSDM + DRY_TSDM, and EVI is a
     greenness index. The script reports the EVI-only fit separately for the green and the dry
     component, which is where the asymmetry shows up.

Writes a CSV of the binned curve (usable as a lookup table if a crude conversion is genuinely
wanted) plus a figure and a JSON summary.

  python3 src/agriwebb/biomass/evi_calibration.py
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold

ROOT = Path(__file__).resolve().parents[3]
TABLE = ROOT / "output/experiment/data/biomass_training_table.parquet"
OUTDIR = ROOT / "output/experiment/data"
FIGDIR = ROOT / "output/experiment/figures"
N_JOBS = 4


def oof_fit(X, y, groups, n_splits=5):
    o = np.full(len(y), np.nan)
    for tr, te in GroupKFold(n_splits=n_splits).split(X, y, groups):
        m = RandomForestRegressor(n_estimators=150, random_state=0, n_jobs=N_JOBS)
        m.fit(X[tr], y[tr])
        o[te] = m.predict(X[te])
    return o


def score(y, o):
    ok = np.isfinite(y) & np.isfinite(o)
    return {"r2": float(r2_score(y[ok], o[ok])),
            "rmse": float(np.sqrt(mean_squared_error(y[ok], o[ok]))), "n": int(ok.sum())}


def main():
    FIGDIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(TABLE).dropna(subset=["evi", "MEAN_TSDM"]).reset_index(drop=True)
    df = df[(df.evi > -0.2) & (df.evi < 1.2)].reset_index(drop=True)
    groups = df.ENCRYPTED_FARM_ID.values
    print(f"{len(df)} rows | {df.ENCRYPTED_FARM_ID.nunique()} farms", flush=True)

    # ---- 1. empirical binned curve -----------------------------------------------------------
    edges = np.round(np.arange(0.0, 0.95, 0.05), 2)
    df["evi_bin"] = pd.cut(df.evi, edges)
    g = df.groupby("evi_bin", observed=True).MEAN_TSDM.agg(
        n="size", p10=lambda s: s.quantile(.10), median="median",
        p90=lambda s: s.quantile(.90), mean="mean", sd="std")
    g["evi_mid"] = [iv.mid for iv in g.index]
    g = g[g.n >= 30]
    g.to_csv(OUTDIR / "evi_tsdm_calibration_curve.csv")
    print("\nEmpirical EVI -> TSDM (kg DM/ha), farm-pooled:")
    print(g[["evi_mid", "n", "p10", "median", "p90"]].round(0).to_string(index=False), flush=True)

    # ---- 2. what EVI alone buys, vs the full band set, same rows/folds ------------------------
    bands = [c for c in df.columns if c.endswith("_mean") and c.startswith("nbart_")]
    y = df.MEAN_TSDM.values.astype(float)
    o_evi = oof_fit(df[["evi"]].values.astype(np.float32), y, groups)
    o_all = oof_fit(df[bands].values.astype(np.float32), y, groups)
    s_evi, s_all = score(y, o_evi), score(y, o_all)
    print(f"\nEVI only      : R2={s_evi['r2']:+.3f}  RMSE={s_evi['rmse']:.0f}")
    print(f"10 bands      : R2={s_all['r2']:+.3f}  RMSE={s_all['rmse']:.0f}", flush=True)

    # ---- 3. green vs dry: where EVI's blind spot is -------------------------------------------
    comp = {}
    for tgt in ["MEAN_GREEN_TSDM", "MEAN_DRY_TSDM"]:
        if tgt not in df.columns:
            continue
        sub = df.dropna(subset=[tgt])
        yy = sub[tgt].values.astype(float)
        gg = sub.ENCRYPTED_FARM_ID.values
        comp[tgt] = {
            "evi_only": score(yy, oof_fit(sub[["evi"]].values.astype(np.float32), yy, gg)),
            "ten_band": score(yy, oof_fit(sub[bands].values.astype(np.float32), yy, gg)),
        }
        print(f"{tgt:18s} EVI-only R2={comp[tgt]['evi_only']['r2']:+.3f}   "
              f"10-band R2={comp[tgt]['ten_band']['r2']:+.3f}", flush=True)

    # ---- figure --------------------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    ax = axes[0]
    ax.fill_between(g.evi_mid, g.p10, g.p90, alpha=.3, color="#2b7bba",
                    label="10th–90th percentile of CIBO TSDM")
    ax.plot(g.evi_mid, g["median"], "o-", color="#14456e", label="median")
    ax.set_xlabel("EVI (from 0–1 reflectance)")
    ax.set_ylabel("CIBO MEAN_TSDM (kg DM/ha)")
    ax.set_title("EVI predicts biomass only loosely.\nThe band is the honest uncertainty.",
                 fontsize=10)
    ax.legend(fontsize=8)
    ax = axes[1]
    lab = ["EVI only", "10 bands"]
    vals = [s_evi["r2"], s_all["r2"]]
    if comp:
        for t, nm in [("MEAN_GREEN_TSDM", "green"), ("MEAN_DRY_TSDM", "dry")]:
            if t in comp:
                lab += [f"EVI only ({nm})", f"10 bands ({nm})"]
                vals += [comp[t]["evi_only"]["r2"], comp[t]["ten_band"]["r2"]]
    cols = ["#bbbbbb" if "EVI" in l else "#2b7bba" for l in lab]
    ax.barh(lab, vals, color=cols)
    ax.axvline(0, color="k", lw=.8)
    ax.set_xlabel("R² (farm held out)")
    ax.set_title("EVI's blind spot is senesced matter", fontsize=10)
    ax.tick_params(labelsize=8)
    fig.tight_layout()
    fig.savefig(FIGDIR / "fig6_evi_calibration.png", dpi=160)

    (OUTDIR / "evi_calibration_summary.json").write_text(json.dumps(
        {"n_rows": int(len(df)), "n_farms": int(df.ENCRYPTED_FARM_ID.nunique()),
         "evi_only": s_evi, "ten_band": s_all, "components": comp,
         "curve_csv": "evi_tsdm_calibration_curve.csv"}, indent=2))
    print(f"\nWrote {OUTDIR/'evi_tsdm_calibration_curve.csv'}")
    print(f"Wrote {FIGDIR/'fig6_evi_calibration.png'}")


if __name__ == "__main__":
    main()
