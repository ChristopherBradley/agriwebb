#!/usr/bin/env python3
"""
Revision 3, Block 1' (R024-R029) of output/EXPERIMENT_PLAN.md: directional shelter-drought
interaction anchor (C1') plus its re-run contamination battery and the C2 tree-source moderator.

Directly adapted from `run_b04_contamination_battery.py`'s proven panel-build + PPML/levels
`fit_pair` pattern (same CIBO TSDM source, same valid-pixel filter, same SPEI drought threshold,
same paddock-FE + period-FE + property-clustered spec) -- the ONLY change from that script is the
exposure variable: `cover_pp10` (isotropic, blunt canopy-height-threshold cover) is replaced by
`pct_shadow_free_sheltered` / `pct_shadow_prone_sheltered` (from R022,
paddock_directional_shelter.parquet -- GCH v2-direct distance+bearing, capped 160m, split by compass
sector per the shadow-distance pilot's Phase B3 logic).

**Scope note (pre-registered as a preliminary reading, not the full original Block 1 spec)**: this
uses a LINEAR exposure term, matching B0.4's own "lightweight preview" scope, not original Block 1's
full pre-declared BINNED exposure with terrain/pasture-type controls, stocking-rate placebo, and
drought-timing randomization inference -- those were never implemented as code either (Block 1 was
gated before running). Given the overnight time budget, this script answers the central new
methodological question (does the shelter effect differ between the shadow-free and shadow-prone
compass sectors) with the fastest proven-correct estimator; the fuller binned/controlled spec is
listed as a follow-up in EXPERIMENT_RESULT.md if pursued further.

R024: C1' anchor -- PPML, shadow-free-sector exposure.
R025: comparison arm -- identical spec, shadow-prone-sector exposure.
R026: contamination re-test (a) -- identity-link vs PPML, on R024's exposure (built into fit_pair).
R027: contamination re-test (b) -- CORRECTED mechanism-impossible stratum (genuinely non-vegetated
      PASTURE_STATE only: Yard/Feedlot/Laneway/Pen/NonAgriculture/Badland/ErosionZone/Erosion_zone --
      per the 2026-08-31 finding that R005's original "non-grazing OR never-stocked" definition
      imported the wrong mechanism and still included vegetated PASTURE_STATE categories
      (Vegetation/Rangeland/RestorationZone/Wetland) -- see agriwebb-shadow-distance-pilot memory).
R028: contamination re-test (c) -- BARE/GREEN/NON_GREEN fractional-cover bands, R024's exposure.
R029: C2 -- three-way ShelterBin x Drought x TreeSourceLinear (from R023, pct_sheltered_linear vs.
      pct_sheltered_nonlinear as a continuous linear-fraction moderator).
"""
import json

import numpy as np
import pandas as pd
import pyfixest as pf

CIBO = "output/experiment/data/cibo_tsdm_v3_beta.parquet"
DIRECTIONAL = "output/experiment/data/paddock_directional_shelter.parquet"
TREE_SOURCE = "output/experiment/data/paddock_tree_source_typing.parquet"
SPEI = "output/experiment/data/farm_monthly_spei.parquet"
LOADS = "output/experiment/data/paddock_load_histories_beta.parquet"
BETA_RECORDS = "/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_records_2026-08-26.csv"
OUT_JSON = "output/experiment/data/block1_prime_directional_battery.json"

SPEI_DROUGHT_THRESHOLD = -1.0
VALID_FRAC_MIN = 0.8

# Genuinely non-vegetated PASTURE_STATE categories only -- the CORRECTED stratum (2026-08-31
# finding). Excludes Vegetation/Rangeland/RestorationZone/Wetland/Hay/ConversionZone, which are
# vegetated and where a genuine (even if unlikely) shelter-microclimate mechanism could still
# operate -- unlike the archived investigation's livestock-shelter mechanism, this project's C1'
# mechanism (drought-buffering plant microclimate, Hernandez-Salmeron et al. 2022) needs no grazing
# at all, so "non-grazing" was never the right exclusion criterion.
NON_VEGETATED_STATES = {"Yard", "Feedlot", "Laneway", "Pen", "NonAgriculture", "Badland",
                         "ErosionZone", "Erosion_zone"}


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

    directional = pd.read_parquet(DIRECTIONAL)
    panel = panel.merge(
        directional[["PADDOCK_ID", "pct_shadow_free_sheltered", "pct_shadow_prone_sheltered"]]
            .rename(columns={"PADDOCK_ID": "ENCRYPTED_PADDOCK_ID"}),
        on="ENCRYPTED_PADDOCK_ID", how="left")

    try:
        tree_source = pd.read_parquet(TREE_SOURCE)
        panel = panel.merge(
            tree_source[["PADDOCK_ID", "pct_sheltered_linear", "pct_sheltered_nonlinear"]]
                .rename(columns={"PADDOCK_ID": "ENCRYPTED_PADDOCK_ID"}),
            on="ENCRYPTED_PADDOCK_ID", how="left")
        has_tree_source = True
    except FileNotFoundError:
        has_tree_source = False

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
    panel["mechanism_impossible_corrected"] = panel["pasture_state"].isin(NON_VEGETATED_STATES)

    return panel.dropna(subset=["pct_shadow_free_sheltered", "pct_shadow_prone_sheltered",
                                 "spei_3", "tsdm"]), has_tree_source


def fit_pair(df, dv, exposure, label, cluster="ENCRYPTED_FARM_ID"):
    formula = f"{dv} ~ {exposure} + drought + {exposure}:drought | ENCRYPTED_PADDOCK_ID + period"
    term = f"{exposure}:drought"
    out = {"label": label, "dv": dv, "exposure": exposure, "n_obs": int(len(df)),
           "n_paddocks": int(df["ENCRYPTED_PADDOCK_ID"].nunique()),
           "n_properties": int(df[cluster].nunique())}
    try:
        mp = pf.fepois(formula, data=df, vcov={"CRV1": cluster})
        out["ppml"] = {"coef": float(mp.coef()[term]), "se": float(mp.se()[term]),
                        "p": float(mp.pvalue()[term])}
    except Exception as e:
        out["ppml"] = {"error": str(e)}
    try:
        ml = pf.feols(formula, data=df, vcov={"CRV1": cluster})
        out["levels_ols"] = {"coef": float(ml.coef()[term]), "se": float(ml.se()[term]),
                              "p": float(ml.pvalue()[term])}
    except Exception as e:
        out["levels_ols"] = {"error": str(e)}
    return out


def main():
    panel, has_tree_source = build_panel()
    print(f"Analysis panel: {len(panel):,} paddock-months, {panel['ENCRYPTED_PADDOCK_ID'].nunique():,} "
          f"paddocks, {panel['ENCRYPTED_FARM_ID'].nunique()} properties. Tree-source data: {has_tree_source}")

    results = {}

    # R024: C1' anchor, shadow-free-sector exposure
    res_024 = fit_pair(panel, "tsdm", "pct_shadow_free_sheltered", "R024: C1' shadow-free-sector anchor")
    print("\nR024 (C1', shadow-free sector):")
    print(json.dumps(res_024, indent=2))
    results["R024_shadow_free"] = res_024

    # R025: comparison arm, shadow-prone-sector exposure
    res_025 = fit_pair(panel, "tsdm", "pct_shadow_prone_sheltered", "R025: shadow-prone-sector comparison arm")
    print("\nR025 (comparison, shadow-prone sector):")
    print(json.dumps(res_025, indent=2))
    results["R025_shadow_prone"] = res_025

    # R026 is res_024's ppml-vs-levels comparison, already computed above.
    results["R026_identity_link_check"] = {
        "ppml_significant": res_024["ppml"].get("p", 1.0) < 0.05,
        "levels_significant": res_024["levels_ols"].get("p", 1.0) < 0.05,
        "multiplicative_artefact_signature": (res_024["ppml"].get("p", 1.0) < 0.05
                                               and res_024["levels_ols"].get("p", 1.0) >= 0.05),
    }

    # R027: CORRECTED mechanism-impossible stratum
    stratum = panel[panel["mechanism_impossible_corrected"]]
    print(f"\nCorrected mechanism-impossible stratum: {len(stratum):,} paddock-months, "
          f"{stratum['ENCRYPTED_PADDOCK_ID'].nunique():,} paddocks "
          f"(PASTURE_STATE in {sorted(NON_VEGETATED_STATES)})")
    if len(stratum) > 0 and stratum["ENCRYPTED_PADDOCK_ID"].nunique() > 5:
        res_027 = fit_pair(stratum, "tsdm", "pct_shadow_free_sheltered",
                            "R027: corrected mechanism-impossible stratum")
        print(json.dumps(res_027, indent=2))
    else:
        res_027 = {"note": "stratum too small to fit (n_paddocks<=5 or empty)",
                    "n_obs": int(len(stratum)),
                    "n_paddocks": int(stratum["ENCRYPTED_PADDOCK_ID"].nunique())}
        print(json.dumps(res_027, indent=2))
    results["R027_corrected_mechanism_impossible"] = res_027

    # R028: BARE/GREEN/NON_GREEN re-test, shadow-free exposure
    res_028 = {}
    for dv, label in [("mean_bare", "BARE"), ("mean_green", "GREEN"), ("mean_nongreen", "NON_GREEN")]:
        sub = panel.dropna(subset=[dv])
        r = fit_pair(sub, dv, "pct_shadow_free_sheltered", f"R028: fractional cover {label}")
        print(f"\nR028 ({label}):")
        print(json.dumps(r, indent=2))
        res_028[label] = r
    results["R028_fractional_cover_bands"] = res_028

    # R029: C2 tree-source moderator (continuous linear-fraction interaction)
    if has_tree_source:
        panel_c2 = panel.dropna(subset=["pct_sheltered_linear"])
        formula_c2 = ("tsdm ~ pct_shadow_free_sheltered + drought + pct_shadow_free_sheltered:drought "
                      "+ pct_sheltered_linear + pct_shadow_free_sheltered:drought:pct_sheltered_linear "
                      "| ENCRYPTED_PADDOCK_ID + period")
        term_c2 = "pct_shadow_free_sheltered:drought:pct_sheltered_linear"
        try:
            mc2 = pf.fepois(formula_c2, data=panel_c2, vcov={"CRV1": "ENCRYPTED_FARM_ID"})
            res_029 = {"n_obs": int(len(panel_c2)), "n_paddocks": int(panel_c2["ENCRYPTED_PADDOCK_ID"].nunique()),
                       "ppml": {"coef": float(mc2.coef()[term_c2]), "se": float(mc2.se()[term_c2]),
                                "p": float(mc2.pvalue()[term_c2])}}
        except Exception as e:
            res_029 = {"error": str(e)}
        print("\nR029 (C2, tree-source moderator):")
        print(json.dumps(res_029, indent=2))
    else:
        res_029 = {"note": "R023 (tree-source typing) not yet available -- rerun once it lands"}
        print("\nR029: SKIPPED,", res_029["note"])
    results["R029_C2_tree_source_moderator"] = res_029

    # ---- overall reading
    shadow_free_sig = res_024["ppml"].get("p", 1.0) < 0.05
    shadow_prone_sig = res_025["ppml"].get("p", 1.0) < 0.05
    shadow_free_coef = res_024["ppml"].get("coef")
    shadow_prone_coef = res_025["ppml"].get("coef")
    battery_clean = (not results["R026_identity_link_check"]["multiplicative_artefact_signature"]
                      and not (isinstance(res_027, dict) and res_027.get("ppml", {}).get("p", 1.0) < 0.05)
                      and not any(res_028[k].get("ppml", {}).get("p", 1.0) < 0.05 for k in res_028))
    results["reading"] = {
        "shadow_free_significant": bool(shadow_free_sig),
        "shadow_prone_significant": bool(shadow_prone_sig),
        "shadow_free_coef": shadow_free_coef, "shadow_prone_coef": shadow_prone_coef,
        "contamination_battery_clean_on_new_exposure": bool(battery_clean),
        "note": "This is a first, LINEAR-exposure reading -- see script docstring for what a fuller "
                "binned/controlled Block 1' spec would still add. Interpret per EXPERIMENT_PLAN.md's "
                "Revision 3 Block 1' success/failure criteria, not in isolation.",
    }
    print("\nREADING:", json.dumps(results["reading"], indent=2))

    with open(OUT_JSON, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nWrote {OUT_JSON}")


if __name__ == "__main__":
    main()
