#!/usr/bin/env python3
"""Quick-look figures for the tree-cover / mortality experiment.

Form choice: every panel here compares a MAGNITUDE WITH UNCERTAINTY across a small set of named
specifications. That is a dot-and-interval plot, not a bar chart (no zero baseline to anchor a
ratio) and not a heatmap (a heatmap of 8 rate ratios would hide the confidence intervals, which
are the whole point of a sensitivity display). Reference line at RR = 1 throughout.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

DATA = Path("output/experiment/data")
FIG = Path("output/experiment/figures")

# Validated default categorical palette, light mode (slots 1-2; both clear the all-pairs gate).
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#dcdcd8"

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "text.color": INK,
    "xtick.color": INK2, "ytick.color": INK2, "font.size": 9,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "grid.alpha": 0.9,
})


def dotplot(ax, labels, rr, lo, hi, color=BLUE, logx=True):
    y = np.arange(len(labels))[::-1]
    ax.hlines(y, lo, hi, color=color, lw=2, alpha=0.75)
    ax.plot(rr, y, "o", ms=8, color=color, mec=SURFACE, mew=1.5, zorder=3)
    ax.axvline(1.0, color=INK2, lw=1, ls="--", alpha=0.7, zorder=1)
    ax.set_yticks(y); ax.set_yticklabels(labels)
    if logx:
        _logaxis(ax, "x")
    ax.grid(axis="y", visible=False)
    return y


# Rate ratios here live in a narrow band around 1, where matplotlib's log ticking fails twice:
# the default LogFormatter renders minor ticks as "1.1 x 10^0", and LogLocator's decade
# subdivisions land outside the plotted range entirely, leaving the axis unlabelled above 1.
# An explicit ladder of readable ratio values, filtered to the view, fixes both.
_RATIO_TICKS = np.array([0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5,
                         1.6, 1.8, 2.0, 2.5, 3.0])


def _logaxis(ax, which="x"):
    """Log scale labelled with a fixed ladder of plain decimal ratios."""
    axis = ax.xaxis if which == "x" else ax.yaxis
    getattr(ax, f"set_{which}scale")("log")
    lo, hi = axis.get_view_interval()
    t = _RATIO_TICKS[(_RATIO_TICKS >= lo) & (_RATIO_TICKS <= hi)]
    if len(t) < 3:                      # very narrow range -- fall back to a denser ladder
        t = np.round(np.linspace(lo, hi, 6), 2)
    axis.set_major_locator(matplotlib.ticker.FixedLocator(t))
    axis.set_minor_locator(matplotlib.ticker.NullLocator())
    axis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    res = pd.read_csv(DATA / "regression_coefficients.csv")
    ex = json.loads((DATA / "metrics.json").read_text())

    # ---- Figure 1: THE DECISIVE PANEL. The grazing estimate is placed directly against the
    # negative control -- paddocks where stock are confined and cannot use paddock trees for
    # shelter. If shelter were the mechanism, the lower bar would sit at 1.
    r5 = res[res.run == "R005"]; nc = res[res.run == "R025"]
    if len(r5) and len(nc):
        fig, ax = plt.subplots(figsize=(8.2, 2.9))
        rows = [("Grazing paddocks\nshelter possible", r5, BLUE),
                ("Yards, feedlots, laneways\nshelter impossible", nc, ORANGE)]
        y = [1, 0]
        for yi, (lab, r, c) in zip(y, rows):
            ax.hlines(yi, r.RR_lo.iloc[0], r.RR_hi.iloc[0], color=c, lw=2, alpha=0.75)
            ax.plot(r.RR.iloc[0], yi, "o", ms=9, color=c, mec=SURFACE, mew=1.5, zorder=3)
            ax.annotate(f"{r.RR.iloc[0]:.2f}", (r.RR.iloc[0], yi), textcoords="offset points",
                        xytext=(0, 11), ha="center", fontsize=9, color=INK)
        ax.axvline(1.0, color=INK2, lw=1, ls="--", alpha=0.7)
        ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows])
        ax.set_ylim(-0.6, 1.6); ax.grid(axis="y", visible=False)
        _logaxis(ax, "x")
        ax.set_xlabel("Mortality rate ratio per +10 pp canopy cover  (1 = no association)")
        ax.set_title("The negative control reproduces the effect — so it is not shelter",
                     loc="left", fontsize=11, color=INK, pad=8)
        fig.tight_layout(); fig.savefig(FIG / "fig1_negative_control.png", dpi=200)
        plt.close(fig)

    # ---- Figure 2: confound-ablation coefficient trajectory (B3)
    steps = res[res.run.isin([f"R{i:03d}" for i in range(11, 18)])].copy()
    if len(steps):
        steps["short"] = steps["label"].str.replace(r"^R\d+ ", "", regex=True)
        fig, ax = plt.subplots(figsize=(8.2, 3.8))
        dotplot(ax, steps["short"].tolist(), steps.RR, steps.RR_lo, steps.RR_hi)
        ax.set_title("Positive association is stable across covariate adjustment",
                     loc="left", fontsize=11, color=INK, pad=8)
        ax.set_xlabel("Mortality rate ratio per +10 pp canopy cover  (1 = no association)")
        fig.tight_layout(); fig.savefig(FIG / "fig2_coefficient_trajectory.png", dpi=200)
        plt.close(fig)

    # ---- Figure 2: within vs between property (B2)
    m = ex.get("mundlak", {})
    r7 = res[res.run == "R007"]; r8 = res[res.run == "R008"]
    labs, rr, lo, hi, cols = [], [], [], [], []
    if len(r7):
        labs.append("Pooled — no property control"); rr.append(r7.RR.iloc[0])
        lo.append(r7.RR_lo.iloc[0]); hi.append(r7.RR_hi.iloc[0]); cols.append(ORANGE)
    if len(r8):
        labs.append("Within property (fixed effects)"); rr.append(r8.RR.iloc[0])
        lo.append(r8.RR_lo.iloc[0]); hi.append(r8.RR_hi.iloc[0]); cols.append(BLUE)
    if m:
        labs.append("Within property (Mundlak)"); rr.append(m["within_RR"])
        lo.append(m["within_ci"][0]); hi.append(m["within_ci"][1]); cols.append(BLUE)
    if labs:
        fig, ax = plt.subplots(figsize=(8.2, 2.9))
        y = np.arange(len(labs))[::-1]
        for i, c in enumerate(cols):
            ax.hlines(y[i], lo[i], hi[i], color=c, lw=2, alpha=0.75)
            ax.plot(rr[i], y[i], "o", ms=8, color=c, mec=SURFACE, mew=1.5, zorder=3)
        ax.axvline(1.0, color=INK2, lw=1, ls="--", alpha=0.7)
        ax.set_yticks(y); ax.set_yticklabels(labs); ax.grid(axis="y", visible=False)
        _logaxis(ax, "x")
        ax.set_xlabel("Mortality rate ratio per +10 pp canopy cover")
        ax.set_title("The contrast is within-property, not between districts",
                     loc="left", fontsize=11, color=INK, pad=10)
        fig.tight_layout(); fig.savefig(FIG / "fig3_within_between.png", dpi=200)
        plt.close(fig)

    # ---- Figure 3: dose-response (B3)
    dr = pd.read_csv(DATA / "dose_response.csv") if (DATA / "dose_response.csv").exists() else None
    if dr is not None and len(dr):
        ref = ex["dose_response"]["ref_quintile_median_cover_pp"]
        fig, ax = plt.subplots(figsize=(6.4, 3.8))
        x = np.r_[ref, dr["median_cover_pp"].values]
        yv = np.r_[1.0, dr["RR"].values]
        ylo = np.r_[np.nan, dr["lo"].values]; yhi = np.r_[np.nan, dr["hi"].values]
        ax.vlines(x[1:], ylo[1:], yhi[1:], color=BLUE, lw=2, alpha=0.75)
        ax.plot(x, yv, "-o", ms=8, lw=2, color=BLUE, mec=SURFACE, mew=1.5, zorder=3)
        ax.plot(x[0], 1.0, "o", ms=9, color=INK2, mec=SURFACE, mew=1.5, zorder=4)
        ax.annotate("reference\nquintile", (x[0], 1.0), textcoords="offset points",
                    xytext=(8, -26), fontsize=8, color=INK2)
        ax.axhline(1.0, color=INK2, lw=1, ls="--", alpha=0.7)
        _logaxis(ax, "y")
        ax.set_xlabel("Canopy cover (percentage points, quintile median)")
        ax.set_ylabel("Mortality rate ratio vs lowest-cover quintile")
        ax.set_title("Dose–response across canopy-cover quintiles", loc="left",
                     fontsize=11, color=INK, pad=10)
        fig.tight_layout(); fig.savefig(FIG / "fig4_dose_response.png", dpi=200)
        plt.close(fig)

    # ---- Figure A2: MAUP threshold x extent sweep (B4.4)
    sw = pd.read_csv(DATA / "maup_sweep.csv") if (DATA / "maup_sweep.csv").exists() else None
    if sw is not None and len(sw):
        fig, ax = plt.subplots(figsize=(8.2, 3.6))
        ext = list(dict.fromkeys(sw["extent"]))
        colors = {ext[0]: BLUE, ext[-1]: ORANGE}
        off = {ext[0]: -0.16, ext[-1]: 0.16}
        thr = sorted(sw["threshold_m"].unique())
        for e in ext:
            s = sw[sw.extent == e]
            y = np.array([thr.index(t) for t in s["threshold_m"]]) + off[e]
            ax.hlines(y, s["lo"], s["hi"], color=colors[e], lw=2, alpha=0.75)
            ax.plot(s["RR"], y, "o", ms=8, color=colors[e], mec=SURFACE, mew=1.5,
                    zorder=3, label=e)
        ax.axvline(1.0, color=INK2, lw=1, ls="--", alpha=0.7)
        ax.set_yticks(range(len(thr)))
        ax.set_yticklabels([f"canopy ≥ {t} m" for t in thr])
        ax.grid(axis="y", visible=False)
        _logaxis(ax, "x")
        ax.set_xlabel("Mortality rate ratio per +10 pp canopy cover")
        ax.set_title("Sensitivity to canopy threshold and measurement extent",
                     loc="left", fontsize=11, color=INK, pad=10)
        ax.legend(frameon=False, loc="upper left", fontsize=8, labelcolor=INK2,
                  bbox_to_anchor=(0.005, 1.0))
        fig.tight_layout(); fig.savefig(FIG / "figA2_maup_sensitivity.png", dpi=200)
        plt.close(fig)

    print("figures:", sorted(p.name for p in FIG.glob("*.png")))


if __name__ == "__main__":
    main()
