#!/usr/bin/env python3
"""
Figures for the CIBO-emulation result. Reads only artefacts written by earlier steps -- nothing
here recomputes a model or invents a number.

  python3 src/agriwebb/biomass/make_figures.py
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "output/experiment/data"
FIGDIR = ROOT / "output/experiment/figures"


def panel_scatter(ax, y, yhat, title, lim=None):
    ok = np.isfinite(y) & np.isfinite(yhat)
    y, yhat = y[ok], yhat[ok]
    lim = lim or (0, np.nanpercentile(np.concatenate([y, yhat]), 99.5))
    ax.hexbin(y, yhat, gridsize=55, extent=(*lim, *lim), mincnt=1,
              cmap="viridis", bins="log", linewidths=0)
    ax.plot(lim, lim, "w--", lw=1.2)
    r2 = 1 - np.sum((y - yhat) ** 2) / np.sum((y - y.mean()) ** 2)
    rmse = np.sqrt(np.mean((y - yhat) ** 2))
    ax.set_title(f"{title}\nR²={r2:.3f}  RMSE={rmse:.0f} kg DM/ha", fontsize=9)
    ax.set_xlabel("CIBO MEAN_TSDM (kg DM/ha)")
    ax.set_ylabel("predicted (kg DM/ha)")
    ax.set_xlim(lim); ax.set_ylim(lim); ax.set_aspect("equal")


def main():
    FIGDIR.mkdir(parents=True, exist_ok=True)
    res = json.loads((DATA / "biomass_model_results.json").read_text())
    oof = pd.read_parquet(DATA / "biomass_oof_mean_tsdm.parquet")
    tgt = res["target"]

    # --- Fig 1: held-out scatter, per-scene and per paddock-month -------------------------
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.8))
    panel_scatter(axes[0], oof[tgt].values, oof.oof_pred.values,
                  "Per scene, farm held out")
    m = oof.copy()
    m["ym"] = pd.to_datetime(m.scene_date).dt.to_period("M").astype(str)
    g = m.groupby(["ENCRYPTED_PADDOCK_ID", "ym"])[[tgt, "oof_pred"]].mean()
    panel_scatter(axes[1], g[tgt].values, g.oof_pred.values,
                  "Paddock-month means, farm held out\n(the paper's headline aggregation)")
    fig.suptitle(f"CIBO emulator — {res['selected_model']} — "
                 f"{res['n_rows']:,} scenes, {res['n_paddocks']} paddocks, {res['n_farms']} farms",
                 fontsize=10)
    fig.tight_layout()
    fig.savefig(FIGDIR / "fig1_heldout_scatter.png", dpi=160)

    # --- Fig 2: what the split protocol is worth --------------------------------------------
    rows = []
    for k, v in res["models"].items():
        if "by_farm" in v and "random" in v:
            rows.append({"model": k, "by-farm (new location)": v["by_farm"]["r2"],
                         "random split (paper protocol)": v["random"]["r2"]})
    d = pd.DataFrame(rows).set_index("model").sort_values("by-farm (new location)")
    fig, ax = plt.subplots(figsize=(8.5, 0.45 * len(d) + 2))
    d.plot.barh(ax=ax, color=["#2b7bba", "#bbbbbb"], width=0.78)
    ax.axvline(0, color="k", lw=0.8)
    ax.set_xlabel("R²")
    ax.set_title("A random split flatters every model.\n"
                 "Held-out farms is the number that predicts a new location.", fontsize=10)
    ax.legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(FIGDIR / "fig2_split_protocol.png", dpi=160)

    # --- Fig 3: feature importance ----------------------------------------------------------
    if res.get("feature_importance"):
        imp = pd.DataFrame(res["feature_importance"]).head(18).iloc[::-1]
        fig, ax = plt.subplots(figsize=(7, 0.32 * len(imp) + 1.6))
        ax.barh(imp.feature, imp.importance, color="#2b7bba")
        ax.set_xlabel("impurity importance")
        ax.set_title("Which inputs carry the biomass signal\n"
                     "(cf. the paper's Fig. 6: NIR and red-edge on top)", fontsize=10)
        fig.tight_layout()
        fig.savefig(FIGDIR / "fig3_feature_importance.png", dpi=160)

    # --- Fig 4: per-state, and the cost of extrapolating to an unseen region ----------------
    if res.get("by_state_out_of_fold"):
        st = pd.DataFrame(res["by_state_out_of_fold"]).T
        st = st.sort_values("r2")
        loso = pd.DataFrame(res.get("leave_one_state_out", {})).T
        fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
        idx = np.arange(len(st)); h = 0.38
        axes[0].barh(idx + h/2, st.r2, height=h, color="#2b7bba", label="farm held out")
        if not loso.empty:
            al = loso.reindex(st.index)
            axes[0].barh(idx - h/2, al.r2, height=h, color="#d1894f",
                         label="whole state held out")
        axes[0].set_yticks(idx); axes[0].set_yticklabels(st.index, fontsize=8)
        axes[0].axvline(0, color="k", lw=0.8); axes[0].set_xlabel("R²")
        axes[0].legend(fontsize=8, loc="lower right")
        axes[0].set_title("Holding out a whole state is the honest test\nfor a new region",
                          fontsize=9)
        axes[1].barh(st.index, st.rmse, color="#8a6bbf")
        axes[1].set_xlabel("RMSE kg DM/ha (farm held out)")
        axes[1].tick_params(labelsize=8)
        fig.tight_layout()
        fig.savefig(FIGDIR / "fig4_by_state.png", dpi=160)

    # --- Fig 5: scale validation, if it has been run ------------------------------------------
    sv = DATA / "biomass_scale_validation.parquet"
    if sv.exists():
        d = pd.read_parquet(sv)
        fig, axes = plt.subplots(1, 2, figsize=(10, 4.4))
        lim = (0, np.nanpercentile(np.concatenate(
            [d.pred_from_mean.values, d.mean_of_pixels.values]), 99.5))
        axes[0].scatter(d.pred_from_mean, d.mean_of_pixels, s=12, alpha=.5, color="#2b7bba")
        axes[0].plot(lim, lim, "k--", lw=1)
        axes[0].set_xlabel("f(mean reflectance)  —  the trained operation")
        axes[0].set_ylabel("mean of f(pixels)  —  what pixel-level use claims")
        axes[0].set_title("Does per-pixel prediction average back?", fontsize=9)
        axes[0].set_xlim(lim); axes[0].set_ylim(lim); axes[0].set_aspect("equal")
        axes[1].hist(d.rel_gap * 100, bins=40, color="#8a6bbf")
        axes[1].axvline(0, color="k", lw=1)
        axes[1].set_xlabel("relative gap (%)")
        axes[1].set_title(f"median {d.rel_gap.median()*100:+.1f}%", fontsize=9)
        fig.tight_layout()
        fig.savefig(FIGDIR / "fig5_scale_validation.png", dpi=160)

    print("Wrote:", *[p.name for p in sorted(FIGDIR.glob("fig*.png"))], sep="\n  ")


if __name__ == "__main__":
    main()
