#!/usr/bin/env python3
"""
B0.4 of output/EXPERIMENT_PLAN.md: interaction-shaped contamination battery, run before Block 1's
full pre-registered/binned/controlled spec is worth investing in. Tests a lightweight preview of
C1's interaction (TSDM ~ cover_pp10 x DroughtPeriod, paddock + month-of-sample FE, property-
clustered SE) for three artefact signatures:

  (a) identity-link (OLS/levels) vs PPML (Poisson) on the same spec -- gamma present in PPML but
      absent in levels signals a multiplicative artefact from a roughly-constant additive canopy
      offset (an offset matters proportionally more when biomass is low, i.e. in drought, which
      would fabricate an interaction on the log/multiplicative scale but not on raw levels).
  (b) same PPML spec on a mechanism-impossible stratum: non-grazing PASTURE_STATE or paddocks that
      never appear in PADDOCK_LOAD_HISTORIES with HEAD_COUNT>0 (never stocked). No real shelter-
      productivity mechanism should operate here (nothing grazing the shelter), so a significant
      interaction in this stratum signals a retrieval artefact, not the real effect.
  (c) same PPML spec with MEAN_BARE / MEAN_GREEN / MEAN_NON_GREEN (fractional ground cover) as the
      outcome instead of TSDM -- if cover x drought predicts these classification bands the same
      way it predicts TSDM, the TSDM effect may just be a cover-classification artefact.

This is a preliminary check, not Block 1's full pre-registered binned/controlled anchor spec
(terrain, pasture-type, leverage-trimming, NRM-region clustering) -- cover_pp10 enters linearly
here, matching C1b's simpler form, and drought is the same SPEI-3 <= -1.0 binary R003 already used.

Success criterion (EXPERIMENT_PLAN.md): no contamination signature across (a)-(c). Failure ->
stop, report as a measurement-artefact finding (a valid, useful result on its own).
"""
import json

import numpy as np
import pandas as pd
import pyfixest as pf

CIBO = "output/experiment/data/cibo_tsdm_v3_beta.parquet"
COVER_CSV = ("output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/"
             "cover_canopy_height_v2_interior.csv")
SPEI = "output/experiment/data/farm_monthly_spei.parquet"
LOADS = "output/experiment/data/paddock_load_histories_beta.parquet"
BETA_RECORDS = "/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_records_2026-08-26.csv"
OUT_JSON = "output/experiment/data/b0_4_contamination_battery.json"

SPEI_DROUGHT_THRESHOLD = -1.0
VALID_FRAC_MIN = 0.8  # R003-confirmed neutral cut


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
    panel = panel[panel["valid_frac"] >= VALID_FRAC_MIN].copy()  # R003-confirmed neutral cut

    panel["tsdm"] = panel["sum_tsdm"] / panel["valid_tsdm"].replace(0, np.nan)
    panel["mean_bare"] = panel["sum_bare"] / panel["valid_fc"].replace(0, np.nan)
    panel["mean_green"] = panel["sum_green"] / panel["valid_fc"].replace(0, np.nan)
    panel["mean_nongreen"] = panel["sum_nongreen"] / panel["valid_fc"].replace(0, np.nan)
    panel["period"] = panel["year"] * 12 + panel["month"]

    cover = pd.read_csv(COVER_CSV)
    cover["PADDOCK_ID"] = cover["PADDOCK_ID"].str.lower()
    cover["cover_pp10"] = cover["cover_2m"] * 10
    panel = panel.merge(
        cover[["PADDOCK_ID", "cover_pp10"]].rename(columns={"PADDOCK_ID": "ENCRYPTED_PADDOCK_ID"}),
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

    return panel.dropna(subset=["cover_pp10", "spei_3", "tsdm"])


def fit_pair(df, dv, label, cluster="ENCRYPTED_FARM_ID"):
    formula = f"{dv} ~ cover_pp10 + drought + cover_pp10:drought | ENCRYPTED_PADDOCK_ID + period"
    n_paddocks = df["ENCRYPTED_PADDOCK_ID"].nunique()
    n_props = df[cluster].nunique()
    out = {"label": label, "dv": dv, "n_obs": int(len(df)), "n_paddocks": int(n_paddocks),
           "n_properties": int(n_props)}
    try:
        mp = pf.fepois(formula, data=df, vcov={"CRV1": cluster})
        out["ppml"] = {"coef": float(mp.coef()["cover_pp10:drought"]),
                        "se": float(mp.se()["cover_pp10:drought"]),
                        "p": float(mp.pvalue()["cover_pp10:drought"])}
    except Exception as e:
        out["ppml"] = {"error": str(e)}
    try:
        ml = pf.feols(formula, data=df, vcov={"CRV1": cluster})
        out["levels_ols"] = {"coef": float(ml.coef()["cover_pp10:drought"]),
                              "se": float(ml.se()["cover_pp10:drought"]),
                              "p": float(ml.pvalue()["cover_pp10:drought"])}
    except Exception as e:
        out["levels_ols"] = {"error": str(e)}
    return out


def main():
    panel = build_panel()
    print(f"Analysis panel: {len(panel):,} paddock-months, {panel['ENCRYPTED_PADDOCK_ID'].nunique():,} "
          f"paddocks, {panel['ENCRYPTED_FARM_ID'].nunique()} properties")

    results = {}

    # ---- (a) PPML vs identity-link/levels on full panel
    res_a = fit_pair(panel, "tsdm", "B0.4(a) full panel: PPML vs levels")
    print("\n(a) PPML vs levels, full panel:")
    print(json.dumps(res_a, indent=2))
    results["a_ppml_vs_levels"] = res_a

    # ---- (b) mechanism-impossible stratum, PPML
    stratum = panel[panel["mechanism_impossible"]]
    print(f"\nMechanism-impossible stratum: {len(stratum):,} paddock-months, "
          f"{stratum['ENCRYPTED_PADDOCK_ID'].nunique():,} paddocks "
          f"(non-grazing or never-stocked)")
    res_b = fit_pair(stratum, "tsdm", "B0.4(b) mechanism-impossible stratum")
    print(json.dumps(res_b, indent=2))
    results["b_mechanism_impossible_stratum"] = res_b

    # ---- (c) fractional-cover bands, PPML, full panel
    res_c = {}
    for dv, label in [("mean_bare", "BARE"), ("mean_green", "GREEN"), ("mean_nongreen", "NON_GREEN")]:
        sub = panel.dropna(subset=[dv])
        r = fit_pair(sub, dv, f"B0.4(c) fractional cover: {label}")
        print(f"\n(c) {label}:")
        print(json.dumps(r, indent=2))
        res_c[label] = r
    results["c_fractional_cover_bands"] = res_c

    # ---- verdicts
    def sig(r, model="ppml"):
        return r.get(model, {}).get("p", 1.0) < 0.05

    a_flag = sig(res_a, "ppml") and not sig(res_a, "levels_ols")
    b_flag = sig(res_b, "ppml")
    c_flag = any(sig(res_c[k], "ppml") for k in res_c)

    verdict = {
        "a_multiplicative_artefact_signature": bool(a_flag),
        "b_mechanism_impossible_signature": bool(b_flag),
        "c_fractional_cover_signature": bool(c_flag),
        "any_contamination_signature": bool(a_flag or b_flag or c_flag),
    }
    print("\nVERDICT:", json.dumps(verdict, indent=2))
    results["verdict"] = verdict

    with open(OUT_JSON, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nWrote {OUT_JSON}")


if __name__ == "__main__":
    main()
