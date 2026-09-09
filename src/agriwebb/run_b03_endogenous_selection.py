#!/usr/bin/env python3
"""
B0.3 of output/EXPERIMENT_PLAN.md: before applying the >=80% valid-pixel-count quality filter,
test whether valid-pixel fraction itself responds to cover x drought. If it does, the filter is an
endogenous selection on the interaction margin C1 will estimate (masking is greenness-dependent),
not a neutral quality cut, and must be reported as such rather than silently applied.

Inputs (all local, no Duo needed):
- output/experiment/data/cibo_tsdm_v3_beta.parquet -- paddock-date TSDM w/ valid/zero pixel counts
- output/archive/.../cover_canopy_height_v2_interior.csv -- per-paddock tree cover (cover_pp10 =
  cover_2m * 10, matching build_analysis_table.py's convention from the archived investigation)
- output/experiment/data/farm_monthly_spei.parquet -- property-month SPEI-3/6 (short-baseline
  caveat, see EXPERIMENT_PLAN.md's Block 1 correction)

ID join keys: cibo's ENCRYPTED_PADDOCK_ID/ENCRYPTED_FARM_ID are Snowflake HEX_ENCODE'd (uppercase);
the cover CSV's PADDOCK_ID and the SPEI parquet's FARM_ID are lowercase. Both lowercased before
joining (verified >75% paddock overlap, ~85% farm overlap before committing to this).

Design: valid_frac ~ cover_pp10 x DroughtPeriod, paddock fixed effects (via within-paddock
demeaning -- cover_pp10 is time-invariant per paddock so its main effect is fully absorbed,
mirroring how C1's own paddock-FE spec will treat it), property-clustered SEs. DroughtPeriod =
SPEI-3 <= -1.0, the plan's own pre-declared threshold.
"""
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

CIBO = "output/experiment/data/cibo_tsdm_v3_beta.parquet"
COVER_CSV = ("output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/"
             "cover_canopy_height_v2_interior.csv")
SPEI = "output/experiment/data/farm_monthly_spei.parquet"
OUT_JSON = "output/experiment/data/b0_3_endogenous_selection.json"

SPEI_DROUGHT_THRESHOLD = -1.0


def main():
    cibo = pd.read_parquet(CIBO)
    cibo["ENCRYPTED_PADDOCK_ID"] = cibo["ENCRYPTED_PADDOCK_ID"].str.lower()
    cibo["ENCRYPTED_FARM_ID"] = cibo["ENCRYPTED_FARM_ID"].str.lower()
    cibo["OBSERVATION_DATE"] = pd.to_datetime(cibo["OBSERVATION_DATE"])
    cibo["year"] = cibo["OBSERVATION_DATE"].dt.year
    cibo["month"] = cibo["OBSERVATION_DATE"].dt.month

    # ---- paddock-month panel: valid-pixel fraction, pixel-count weighted across dates in month
    panel = cibo.groupby(["ENCRYPTED_PADDOCK_ID", "ENCRYPTED_FARM_ID", "year", "month"]).agg(
        valid_px=("COUNT_VALID_TSDM", "sum"),
        zero_px=("COUNT_ZERO_TSDM", "sum"),
        n_dates=("OBSERVATION_DATE", "count"),
    ).reset_index()
    panel["total_px"] = panel["valid_px"] + panel["zero_px"]
    panel = panel[panel["total_px"] > 0].copy()
    panel["valid_frac"] = panel["valid_px"] / panel["total_px"]

    # ---- cover_pp10
    cover = pd.read_csv(COVER_CSV)
    cover["PADDOCK_ID"] = cover["PADDOCK_ID"].str.lower()
    cover["cover_pp10"] = cover["cover_2m"] * 10
    panel = panel.merge(
        cover[["PADDOCK_ID", "cover_pp10"]].rename(columns={"PADDOCK_ID": "ENCRYPTED_PADDOCK_ID"}),
        on="ENCRYPTED_PADDOCK_ID", how="left")

    # ---- SPEI-3 drought period
    spei = pd.read_parquet(SPEI)
    spei["FARM_ID"] = spei["FARM_ID"].str.lower()
    panel = panel.merge(
        spei[["FARM_ID", "year", "month", "spei_3"]].rename(columns={"FARM_ID": "ENCRYPTED_FARM_ID"}),
        on=["ENCRYPTED_FARM_ID", "year", "month"], how="left")
    panel["drought"] = (panel["spei_3"] <= SPEI_DROUGHT_THRESHOLD).astype(float)

    n_before = len(panel)
    reg = panel.dropna(subset=["cover_pp10", "spei_3", "valid_frac"]).copy()
    print(f"Panel: {n_before:,} paddock-months total; {len(reg):,} with cover_pp10 + SPEI-3 both "
          f"present ({reg['ENCRYPTED_PADDOCK_ID'].nunique():,} paddocks, "
          f"{reg['ENCRYPTED_FARM_ID'].nunique()} properties)")

    # ---- descriptive: valid_frac >= 0.8 rate by cover tercile x drought
    reg["cover_tercile"] = pd.qcut(reg["cover_pp10"], 3, labels=["low", "mid", "high"], duplicates="drop")
    desc = reg.groupby(["cover_tercile", "drought"], observed=True)["valid_frac"].agg(
        mean="mean", pct_ge80=lambda s: (s >= 0.8).mean(), n="count").reset_index()
    print("\nValid-fraction by cover tercile x drought:")
    print(desc.to_string(index=False))

    # ---- within-paddock-FE regression via demeaning (cover_pp10 is time-invariant per paddock,
    # so its main effect is absorbed identically to how C1's own paddock-FE spec will treat it)
    reg["interaction"] = reg["cover_pp10"] * reg["drought"]
    for col in ["valid_frac", "drought", "interaction"]:
        reg[f"{col}_dm"] = reg[col] - reg.groupby("ENCRYPTED_PADDOCK_ID")[col].transform("mean")

    model = smf.ols("valid_frac_dm ~ drought_dm + interaction_dm", data=reg).fit(
        cov_type="cluster", cov_kwds={"groups": reg["ENCRYPTED_FARM_ID"]})
    print("\nWithin-paddock-FE regression (property-clustered SE):")
    print(model.summary())

    coef = model.params["interaction_dm"]
    se = model.bse["interaction_dm"]
    p = model.pvalues["interaction_dm"]
    verdict = ("CONTAMINATION SIGNATURE -- valid-pixel fraction responds to cover x drought "
               "(p<0.05); the >=80% filter is an endogenous selection on the interaction margin, "
               "must be reported as such" if p < 0.05 else
               "No contamination signature detected at p<0.05 -- filter treated as neutral quality "
               "cut, proceeding to apply it")
    print(f"\nVERDICT: {verdict}")

    result = {
        "n_paddock_months_in_panel": int(n_before),
        "n_paddock_months_in_regression": int(len(reg)),
        "n_paddocks": int(reg["ENCRYPTED_PADDOCK_ID"].nunique()),
        "n_properties": int(reg["ENCRYPTED_FARM_ID"].nunique()),
        "spei_drought_threshold": SPEI_DROUGHT_THRESHOLD,
        "interaction_coef": float(coef),
        "interaction_se": float(se),
        "interaction_pvalue": float(p),
        "n_obs_model": int(model.nobs),
        "verdict": verdict,
        "descriptive_by_cover_tercile_x_drought": desc.assign(
            drought=desc["drought"].astype(int)).to_dict(orient="records"),
    }
    import json
    with open(OUT_JSON, "w") as f:
        json.dump(result, f, indent=2, default=str)
    print(f"\nWrote {OUT_JSON}")


if __name__ == "__main__":
    main()
