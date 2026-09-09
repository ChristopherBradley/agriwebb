#!/usr/bin/env python3
"""
Post-B0.4 follow-up (user-directed, 2026-08-30): B0.4 flagged the cover_pp10 x drought interaction
as likely contaminated (survives on a mechanism-impossible stratum; predicts the satellite's own
BARE classification). This re-runs the SAME contamination-battery checks with cover_pp10 replaced
by paddock-level distance-from-canopy zone fractions (from compute_canopy_distance_zones.py,
Global Canopy Height v2), to test whether the contamination is specifically a near-canopy
retrieval artefact that a "far enough to avoid shadow, close enough for shelter" exposure zone can
avoid.

Two exposures tested, both as % of paddock area (not just % of non-canopy area, so they're
directly comparable in scale to cover_pp10):
  - near_pct  = pct_b_0_20 + pct_b_20_40   ("close enough to plausibly share an 80m CIBO cell
                with canopy, or fall in cast shadow" -- the artefact-risk zone)
  - shelter_pct = pct_b_40_80 + pct_b_80_160  ("far enough that direct shadow/mixed-pixel
                contamination is implausible, close enough that a wind-shelter microclimate effect
                remains physically plausible per shelterbelt literature")
Pre-declared before looking at results, matching this project's own convention of not tuning
thresholds post-hoc (see EXPERIMENT_PLAN.md's Risks section on numeric thresholds).

If near_pct reproduces B0.4(b)/(c)'s contamination signature while shelter_pct does not, that is
direct, spatially-resolved evidence for the shadow/mixed-pixel story and would make shelter_pct a
candidate clean exposure for a real C1 test. If BOTH show the same signature, the contamination is
not specifically about proximity to canopy and a distance-based exposure will not rescue C1.
"""
import json

import numpy as np
import pandas as pd
import pyfixest as pf

CIBO = "output/experiment/data/cibo_tsdm_v3_beta.parquet"
ZONES = "output/experiment/data/paddock_canopy_distance_zones.parquet"
SPEI = "output/experiment/data/farm_monthly_spei.parquet"
LOADS = "output/experiment/data/paddock_load_histories_beta.parquet"
BETA_RECORDS = "/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_records_2026-08-26.csv"
OUT_JSON = "output/experiment/data/b0_4_distance_zone_recheck.json"

SPEI_DROUGHT_THRESHOLD = -1.0
VALID_FRAC_MIN = 0.8


def build_panel():
    cibo = pd.read_parquet(CIBO)
    cibo["ENCRYPTED_PADDOCK_ID"] = cibo["ENCRYPTED_PADDOCK_ID"].str.lower()
    cibo["ENCRYPTED_FARM_ID"] = cibo["ENCRYPTED_FARM_ID"].str.lower()
    cibo["OBSERVATION_DATE"] = pd.to_datetime(cibo["OBSERVATION_DATE"])
    cibo["year"] = cibo["OBSERVATION_DATE"].dt.year
    cibo["month"] = cibo["OBSERVATION_DATE"].dt.month

    panel = cibo.groupby(["ENCRYPTED_PADDOCK_ID", "ENCRYPTED_FARM_ID", "year", "month"]).agg(
        sum_tsdm=("SUM_TSDM", "sum"), valid_tsdm=("COUNT_VALID_TSDM", "sum"),
        zero_tsdm=("COUNT_ZERO_TSDM", "sum"),
        sum_bare=("SUM_BARE", "sum"), sum_green=("SUM_GREEN", "sum"),
        sum_nongreen=("SUM_NON_GREEN", "sum"), valid_fc=("COUNT_VALID_FC", "sum"),
    ).reset_index()
    panel["total_px"] = panel["valid_tsdm"] + panel["zero_tsdm"]
    panel = panel[panel["total_px"] > 0].copy()
    panel["valid_frac"] = panel["valid_tsdm"] / panel["total_px"]
    panel = panel[panel["valid_frac"] >= VALID_FRAC_MIN].copy()

    panel["tsdm"] = panel["sum_tsdm"] / panel["valid_tsdm"].replace(0, np.nan)
    panel["mean_bare"] = panel["sum_bare"] / panel["valid_fc"].replace(0, np.nan)
    panel["mean_green"] = panel["sum_green"] / panel["valid_fc"].replace(0, np.nan)
    panel["mean_nongreen"] = panel["sum_nongreen"] / panel["valid_fc"].replace(0, np.nan)
    panel["period"] = panel["year"] * 12 + panel["month"]

    zones = pd.read_parquet(ZONES)
    zones["PADDOCK_ID"] = zones["PADDOCK_ID"].str.lower()
    zones["near_pct"] = zones["pct_b_0_20"] + zones["pct_b_20_40"]
    zones["shelter_pct"] = zones["pct_b_40_80"] + zones["pct_b_80_160"]
    panel = panel.merge(
        zones[["PADDOCK_ID", "pct_canopy", "near_pct", "shelter_pct"]]
        .rename(columns={"PADDOCK_ID": "ENCRYPTED_PADDOCK_ID"}),
        on="ENCRYPTED_PADDOCK_ID", how="left")

    spei = pd.read_parquet(SPEI)
    spei["FARM_ID"] = spei["FARM_ID"].str.lower()
    panel = panel.merge(
        spei[["FARM_ID", "year", "month", "spei_3"]].rename(columns={"FARM_ID": "ENCRYPTED_FARM_ID"}),
        on=["ENCRYPTED_FARM_ID", "year", "month"], how="left")
    panel["drought"] = (panel["spei_3"] <= SPEI_DROUGHT_THRESHOLD).astype(float)

    beta = pd.read_csv(BETA_RECORDS)
    beta["ENCRYPTED_PADDOCK_ID"] = beta["ENCRYPTED_PADDOCK_ID"].str.lower()
    pasture_state = beta.set_index("ENCRYPTED_PADDOCK_ID")["PASTURE_STATE"].to_dict()
    panel["pasture_state"] = panel["ENCRYPTED_PADDOCK_ID"].map(pasture_state)

    loads = pd.read_parquet(LOADS)
    loads["PADDOCK_ID"] = loads["PADDOCK_ID"].str.lower()
    stocked = set(loads.loc[loads["HEAD_COUNT"] > 0, "PADDOCK_ID"].unique())
    panel["never_stocked"] = ~panel["ENCRYPTED_PADDOCK_ID"].isin(stocked)
    panel["mechanism_impossible"] = (panel["pasture_state"] != "Grazing") | panel["never_stocked"]

    return panel.dropna(subset=["near_pct", "shelter_pct", "spei_3", "tsdm"])


def fit_pair(df, dv, exposure, label, cluster="ENCRYPTED_FARM_ID"):
    formula = f"{dv} ~ {exposure} + drought + {exposure}:drought | ENCRYPTED_PADDOCK_ID + period"
    out = {"label": label, "dv": dv, "exposure": exposure, "n_obs": int(len(df)),
           "n_paddocks": int(df["ENCRYPTED_PADDOCK_ID"].nunique()),
           "n_properties": int(df[cluster].nunique())}
    try:
        mp = pf.fepois(formula, data=df, vcov={"CRV1": cluster})
        term = f"{exposure}:drought"
        out["ppml"] = {"coef": float(mp.coef()[term]), "se": float(mp.se()[term]),
                        "p": float(mp.pvalue()[term])}
    except Exception as e:
        out["ppml"] = {"error": str(e)}
    return out


def main():
    panel = build_panel()
    print(f"Panel with distance-zone exposures: {len(panel):,} paddock-months, "
          f"{panel['ENCRYPTED_PADDOCK_ID'].nunique():,} paddocks, "
          f"{panel['ENCRYPTED_FARM_ID'].nunique()} properties")
    print("\nnear_pct vs shelter_pct vs pct_canopy correlation:")
    print(panel[["pct_canopy", "near_pct", "shelter_pct"]].corr())

    results = {}
    stratum = panel[panel["mechanism_impossible"]]
    print(f"\nMechanism-impossible stratum: {len(stratum):,} paddock-months")

    for exposure in ["near_pct", "shelter_pct"]:
        print(f"\n{'=' * 60}\nEXPOSURE: {exposure}\n{'=' * 60}")

        r_full = fit_pair(panel, "tsdm", exposure, f"full panel, TSDM ~ {exposure}")
        print("(a) full panel, TSDM:", json.dumps(r_full, indent=2))

        r_stratum = fit_pair(stratum, "tsdm", exposure, f"mechanism-impossible, TSDM ~ {exposure}")
        print("(b) mechanism-impossible stratum:", json.dumps(r_stratum, indent=2))

        r_bare = fit_pair(panel.dropna(subset=["mean_bare"]), "mean_bare", exposure,
                           f"BARE ~ {exposure}")
        print("(c) BARE:", json.dumps(r_bare, indent=2))

        results[exposure] = {"a_full_panel_tsdm": r_full, "b_mechanism_impossible": r_stratum,
                              "c_bare": r_bare}

    def sig(r):
        return r.get("ppml", {}).get("p", 1.0) < 0.05

    verdict = {
        exp: {
            "b_mechanism_impossible_signature": bool(sig(results[exp]["b_mechanism_impossible"])),
            "c_bare_signature": bool(sig(results[exp]["c_bare"])),
        }
        for exp in ["near_pct", "shelter_pct"]
    }
    print("\nVERDICT:", json.dumps(verdict, indent=2))
    results["verdict"] = verdict

    with open(OUT_JSON, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nWrote {OUT_JSON}")


if __name__ == "__main__":
    main()
