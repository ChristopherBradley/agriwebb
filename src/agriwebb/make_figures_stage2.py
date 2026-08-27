#!/usr/bin/env python3
"""Figures for the confound investigation (R035-R041) and the cold-stress case-crossover (B6)."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).parent))
from make_figures import BLUE, ORANGE, AQUA, SURFACE, INK, INK2, GRID, _logaxis

DATA = Path("output/experiment/data")
FIG = Path("output/experiment/figures")

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "text.color": INK,
    "xtick.color": INK2, "ytick.color": INK2, "font.size": 9,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "grid.alpha": 0.9,
})


def fig5_distance_moderation():
    c = json.loads((DATA / "confound_test.json").read_text())
    l = json.loads((DATA / "confound_test_landquality.json").read_text())
    j = l.get("R041b_joint_strata", [])
    if not j:
        return
    fig, ax = plt.subplots(figsize=(8.2, 3.4))
    labs, rr, lo, hi, cols = [], [], [], [], []
    for row in j:
        labs.append(f"{row['pasture']} pasture\n{'far from' if row['far_from_infrastructure'] else 'near'} operational core")
        rr.append(row["RR"]); lo.append(row["lo"]); hi.append(row["hi"])
        cols.append(ORANGE if row["far_from_infrastructure"] else BLUE)
    y = np.arange(len(labs))[::-1]
    for i in range(len(labs)):
        ax.hlines(y[i], lo[i], hi[i], color=cols[i], lw=2, alpha=0.75)
        ax.plot(rr[i], y[i], "o", ms=8, color=cols[i], mec=SURFACE, mew=1.5, zorder=3)
        ax.annotate(f"{rr[i]:.2f}", (rr[i], y[i]), textcoords="offset points",
                    xytext=(0, 10), ha="center", fontsize=8, color=INK)
    ax.axvline(1.0, color=INK2, lw=1, ls="--", alpha=0.7)
    ax.set_yticks(y); ax.set_yticklabels(labs, fontsize=8)
    ax.set_ylim(-0.6, len(labs) - 0.25)   # headroom so the top value label clears the title
    ax.grid(axis="y", visible=False)
    _logaxis(ax, "x")
    ax.set_xlabel("Mortality rate ratio per +10 pp canopy cover  (1 = no association)")
    ax.set_title("The whole effect sits in paddocks far from the operational core",
                 loc="left", fontsize=11, color=INK, pad=8)
    fig.tight_layout(); fig.savefig(FIG / "fig5_distance_moderation.png", dpi=200)
    plt.close(fig)


def fig6_coldstress():
    f = DATA / "coldstress_results.json"
    if not f.exists():
        return
    r = json.loads(f.read_text())
    specs = [("R042_primary", "All deaths (3-day chill)"),
             ("R045_sheep_only", "Sheep-only paddocks"),
             ("R046_cattle_only", "Cattle-only paddocks"),
             ("R047_cold_season", "Cold season (May–Sep)"),
             ("R048_multihead_events", "Multi-head events (≥5 head)")]
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.4), sharey=True)
    for ax, key, ttl, col in (
            (axes[0], "chill_z", "Does cold stress raise mortality odds?", BLUE),
            (axes[1], "chill_x_cover", "Does tree cover blunt it?", ORANGE)):
        labs, o, lo, hi = [], [], [], []
        for k, lab in specs:
            v = r.get(k)
            if not v or "skipped" in v or key not in v:
                continue
            labs.append(lab); o.append(v[key]["OR"])
            lo.append(v[key]["lo"]); hi.append(v[key]["hi"])
        if not labs:
            continue
        y = np.arange(len(labs))[::-1]
        ax.hlines(y, lo, hi, color=col, lw=2, alpha=0.75)
        ax.plot(o, y, "o", ms=8, color=col, mec=SURFACE, mew=1.5, zorder=3)
        ax.axvline(1.0, color=INK2, lw=1, ls="--", alpha=0.7)
        ax.set_yticks(y); ax.set_yticklabels(labs, fontsize=8)
        ax.grid(axis="y", visible=False)
        _logaxis(ax, "x")
        ax.set_title(ttl, loc="left", fontsize=10, color=INK, pad=8)
    axes[0].set_xlabel("Odds ratio per +1 SD chill index")
    axes[1].set_xlabel("Interaction OR per +10 pp cover\n(<1 = shelter blunts cold stress)")
    fig.tight_layout(); fig.savefig(FIG / "fig6_coldstress_casecrossover.png", dpi=200)
    plt.close(fig)


def fig7_recording_artefact():
    """The weekday signature that shows `OBSERVATION_DATE` is a data-entry date.

    Form: a magnitude across seven ordered categories with a meaningful zero -- a bar chart, with
    the flat-if-weather-driven expectation drawn as the reference. One series, so no legend; the
    title names it.
    """
    import pandas as pd
    d = pd.read_csv("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb/"
                    "deaths_attributed_mob_2026-08-26_SENSITIVE.csv",
                    parse_dates=["OBSERVATION_DATE"], usecols=["OBSERVATION_DATE", "HEAD_COUNT"])
    share = d["OBSERVATION_DATE"].dt.dayofweek.value_counts(normalize=True).sort_index() * 100
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    fig, ax = plt.subplots(figsize=(7.0, 3.4))
    x = np.arange(7)
    cols = [BLUE] * 5 + [ORANGE] * 2
    ax.bar(x, share.reindex(range(7)).values, width=0.78, color=cols,
           edgecolor=SURFACE, linewidth=2)
    ax.axhline(100 / 7, color=INK2, lw=1, ls="--", alpha=0.8)
    # top-right is the only region free of bars, so the reference caption goes there rather than
    # on the line itself, where it collided with the Friday value label
    ax.annotate("dashed line = 14.3%, the flat share\nweather-driven deaths would give",
                (6.45, 20.6), ha="right", va="top", fontsize=8, color=INK2)
    for xi, v in zip(x, share.reindex(range(7)).values):
        ax.annotate(f"{v:.1f}", (xi, v), textcoords="offset points", xytext=(0, 4),
                    ha="center", fontsize=8, color=INK)
    ax.set_xticks(x); ax.set_xticklabels(names)
    ax.set_ylabel("Share of recorded deaths (%)")
    ax.grid(axis="x", visible=False)
    ax.set_axisbelow(True)          # grid behind the bars, not printed across them
    ax.set_ylim(0, 22)
    ax.set_title("Death dates carry a working-week signature — they are entry dates",
                 loc="left", fontsize=11, color=INK, pad=8)
    fig.tight_layout(); fig.savefig(FIG / "fig7_recording_artefact.png", dpi=200)
    plt.close(fig)


def fig8_lambing_season():
    """The one positive, correctly-measured finding: canopy cover is protective in lambing
    season once exposure is measured against true species-specific monthly stocking rather than
    an annual approximation. Two paired estimates (RR with CI) across two exposure measurements
    -- a dot-and-interval comparison, consistent with fig1/fig3's form."""
    import json
    appr = json.loads((DATA / "predation_lambing_results.json").read_text())["R061_R062_season_split"]
    true = json.loads((DATA / "monthly_exposure_results.json").read_text())["R069_R070_true_monthly_exposure"]
    rows = [
        ("Lambing season\napproximate (annual/2) exposure", appr[0], BLUE, 0.35),
        ("Lambing season\nTRUE monthly exposure", true[0], BLUE, -0.35),
        ("Other months\napproximate (annual/2) exposure", appr[1], ORANGE, 0.35),
        ("Other months\nTRUE monthly exposure", true[1], ORANGE, -0.35),
    ]
    fig, ax = plt.subplots(figsize=(8.6, 3.6))
    y = np.array([1, 1, 0, 0], dtype=float)
    for i, (lab, r, col, off) in enumerate(rows):
        yi = y[i] + off * 0.5
        ax.hlines(yi, r["lo"], r["hi"], color=col, lw=2, alpha=0.4 if "approximate" in lab else 0.85)
        marker = "o" if "TRUE" in lab else "s"
        ax.plot(r["RR"], yi, marker, ms=9 if "TRUE" in lab else 7, color=col,
                mec=SURFACE, mew=1.5, zorder=3, alpha=1.0 if "TRUE" in lab else 0.55)
        ax.annotate(f"{r['RR']:.2f}", (r["RR"], yi), textcoords="offset points",
                    xytext=(0, 9 if off > 0 else -14), ha="center", fontsize=8, color=INK)
    ax.axvline(1.0, color=INK2, lw=1, ls="--", alpha=0.7)
    ax.set_yticks([1, 0]); ax.set_yticklabels(["Lambing season\n(Jul–Nov)", "Other months"])
    ax.set_ylim(-0.5, 1.5); ax.grid(axis="y", visible=False)
    _logaxis(ax, "x")
    ax.set_xlabel("Mortality rate ratio per +10 pp canopy cover  (1 = no association)")
    ax.set_title("Correcting the exposure measurement reveals a protective lambing-season effect",
                 loc="left", fontsize=11, color=INK, pad=8)
    from matplotlib.lines import Line2D
    leg = [Line2D([0], [0], marker="s", color=BLUE, alpha=0.55, mec=SURFACE, mew=1.5, ms=7,
                  lw=2, linestyle="-", label="approximate exposure (annual total / 2)"),
           Line2D([0], [0], marker="o", color=BLUE, mec=SURFACE, mew=1.5, ms=9, lw=2,
                  linestyle="-", label="true monthly, species-specific exposure")]
    ax.legend(handles=leg, frameon=False, loc="upper left", fontsize=8, labelcolor=INK2)
    fig.tight_layout(); fig.savefig(FIG / "fig8_lambing_season_exposure_fix.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    fig5_distance_moderation()
    fig6_coldstress()
    fig7_recording_artefact()
    fig8_lambing_season()
    print("figures:", sorted(p.name for p in FIG.glob("fig[5678]*.png")))
