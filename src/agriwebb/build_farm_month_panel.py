#!/usr/bin/env python3
"""
The farm x month outcome table for the shelter x mortality pre-registration (design notes
Section 8 step 1, first half). This is the arm that is directly comparable to the AgriWebb DB
owner's own IAM cattle GLMM: same grain, same offset, same cohort factors, same model family --
so that when we hand him a number he can put it next to his.

GRAIN     farm x calendar month x species x age class x sex x breed, from his
          MONTHLY_FARM_DEATH_RATES_MORTALITY_STUDY_MOB view restricted to our beta farms on his
          MOB qualifying list. His view already IS this table; what this script adds is
          (a) the restriction and the join keys, (b) the covariates he does not carry, and
          (c) the checks that decide what the table can be used for.

ADDS      farm-month THI summaries from AW_ACTIVE_FARMS_THI (his daily farm-level table; use the
          raw THI, not his cattle-breed severity labels, which cover only 25 of our farms and have
          no sheep thresholds)
          farm-month SPEI-3/6 from this project's own construction (94/110 properties)
          a FARM-LEVEL shade summary: share of the farm's grazing paddocks in each shade
          sufficiency class, and area-weighted mean canopy

WHAT IT IS FOR, AND NOT FOR. The shade variable here is a BETWEEN-farm exposure: treed farms
differ from untreed farms in climate, terrain, enterprise and reporting habit, and no farm-month
model can difference that out. Section 5 of the design notes measured a 20-fold spread in baseline
mortality across farms against a plausible shelter effect of 0.8-0.9. This table is therefore
pre-registered for (i) the baseline/seasonality/comparability role, (ii) drought x shelter as an
explicitly farm-level interaction with named confounders, and NOT for a farm-level shelter main
effect. The within-farm shelter contrast lives in build_paddock_month_panel.py.

    conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
    python3 src/agriwebb/build_farm_month_panel.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb")
SUSTAIN = RAW / "sustainability"
DERIVED = Path("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb")
EXPDATA = Path("output/experiment/data")
OUT = Path("output/data-scoping")
THI_BANDS = (68, 72, 79, 86)
SHADE_THRESHOLDS = {"sheep": (0.4, 2.0), "cattle": (1.5, 3.0)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {}

    beta = pd.read_csv(RAW / "beta_records_2026-08-26.csv",
                       usecols=["FARM_ID", "ENCRYPTED_FARM_ID", "PADDOCK_ID",
                                "ENCRYPTED_PADDOCK_ID"])
    beta["farm"] = beta.ENCRYPTED_FARM_ID.astype(str).str.upper()
    beta_farms = set(beta.farm.dropna())
    qual = set(pd.read_csv(SUSTAIN / "mob_mortality_study_qualifying_farms_2026-09-07.csv")
               ["FARM_ID"].astype(str).str.upper())
    ours = beta_farms & qual
    print(f"beta farms {len(beta_farms)}, on his MOB qualifying list {len(ours)}", flush=True)
    summary["beta_farms"] = len(beta_farms)
    summary["qualifying_beta_farms"] = len(ours)

    # ---- outcome ---------------------------------------------------------------------------
    mdr = pd.read_csv(SUSTAIN / "monthly_farm_death_rates_mortality_study_mob_2026-09-07.csv",
                      dtype={"POST_CODE": "string"})
    mdr["farm"] = mdr.FARM_ID.astype(str).str.upper()
    panel = mdr[mdr.farm.isin(ours)].copy()
    panel["month"] = pd.PeriodIndex(pd.to_datetime(panel.CALENDAR_MONTH), freq="M")
    panel = panel.drop(columns=["FARM_ID", "CALENDAR_MONTH"])
    print(f"outcome rows: {len(panel):,} farm-month-cohorts, "
          f"{panel.month.min()} -> {panel.month.max()}", flush=True)

    # his own sparse-cohort rule (spec: TOTAL_ANIMAL_DAYS < 30 dropped in R)
    panel["sparse_cohort"] = panel.TOTAL_ANIMAL_DAYS < 30
    print(f"  sparse cohort-months (<30 animal-days): {panel.sparse_cohort.mean():.1%}",
          flush=True)

    # ---- THI -----------------------------------------------------------------------------
    print("loading THI (chunked)...", flush=True)
    parts = []
    for ch in pd.read_csv(SUSTAIN / "aw_active_farms_thi_2026-09-07.csv", chunksize=2_000_000):
        ch["farm"] = ch.FARM_ID.astype(str).str.upper()
        parts.append(ch[ch.farm.isin(ours)])
    t = pd.concat(parts, ignore_index=True)
    t["DATE"] = pd.to_datetime(t.DATE)
    t = t.sort_values(["farm", "DATE"])
    t["month"] = pd.PeriodIndex(t.DATE, freq="M")
    agg = {"thi_mean": ("MAX_TEMP_THI", "mean"), "thi_max": ("MAX_TEMP_THI", "max"),
           "tmax_mean": ("MAX_TEMP", "mean"), "tmin_mean": ("MIN_TEMP", "mean"),
           "n_days": ("MAX_TEMP_THI", "size")}
    for b in THI_BANDS:
        t[f"hot{b}"] = t.MAX_TEMP_THI >= b
        agg[f"days_thi_ge{b}"] = (f"hot{b}", "sum")
    hot79 = t.hot79.astype(int)
    t["hw3"] = (hot79.groupby(t.farm).rolling(3, min_periods=3).sum()
                .reset_index(level=0, drop=True) == 3)
    agg["days_heatwave3"] = ("hw3", "sum")
    t["frost"] = t.MIN_TEMP <= 0
    agg["days_frost"] = ("frost", "sum")
    thi_m = t.groupby(["farm", "month"], as_index=False).agg(**agg)
    panel = panel.merge(thi_m, on=["farm", "month"], how="left")
    print(f"  farm-months with THI: {panel.thi_mean.notna().mean():.1%} "
          f"({thi_m.farm.nunique()} farms)", flush=True)
    summary["thi_coverage"] = float(panel.thi_mean.notna().mean())

    # ---- drought --------------------------------------------------------------------------
    spei_p = EXPDATA / "farm_monthly_spei.parquet"
    if spei_p.exists():
        sp = pd.read_parquet(spei_p)
        sp["farm"] = sp.FARM_ID.astype(str).str.upper()
        sp["month"] = pd.PeriodIndex(
            pd.to_datetime(dict(year=sp.year, month=sp.month, day=1)), freq="M")
        panel = panel.merge(sp[["farm", "month", "spei_3", "spei_6", "balance_mm"]],
                            on=["farm", "month"], how="left")
        print(f"  farm-months with SPEI-3: {panel.spei_3.notna().mean():.1%}", flush=True)
        summary["spei_coverage"] = float(panel.spei_3.notna().mean())

    # ---- farm-level shade summary ------------------------------------------------------------
    ds = pd.read_parquet(EXPDATA / "paddock_directional_shelter.parquet")
    ds["PADDOCK_ID"] = ds.PADDOCK_ID.str.lower()
    pp_path = sorted(DERIVED.glob("deaths_per_paddock_2*_SENSITIVE.csv"))[-1]
    pp = pd.read_csv(pp_path, low_memory=False)
    pp["PADDOCK_ID"] = pp["ENCRYPTED_PADDOCK_ID"].astype(str).str.lower()
    pp = pp.merge(beta[["ENCRYPTED_PADDOCK_ID", "farm"]]
                  .assign(PADDOCK_ID=lambda x: x.ENCRYPTED_PADDOCK_ID.astype(str).str.lower())
                  [["PADDOCK_ID", "farm"]].drop_duplicates("PADDOCK_ID"),
                  on="PADDOCK_ID", how="left")
    g = pp.merge(ds[["PADDOCK_ID", "pct_canopy", "pct_shadow_free_sheltered"]],
                 on="PADDOCK_ID", how="inner")
    g = g[g.farm.isin(ours) & (g.get("excl_nongrazing", False) != True)]
    g["canopy_ha"] = g.pct_canopy / 100 * g.area_ha
    fs = g.groupby("farm").apply(lambda x: pd.Series({
        "n_paddocks": len(x),
        "farm_area_ha": x.area_ha.sum(),
        "farm_canopy_ha": x.canopy_ha.sum(),
        "farm_pct_canopy": 100 * x.canopy_ha.sum() / max(x.area_ha.sum(), 1e-9),
        "share_paddocks_canopy_lt0p5pct": float((x.pct_canopy < 0.5).mean()),
        "mean_shadow_free_pct": float(x.pct_shadow_free_sheltered.mean()),
    }), include_groups=False)
    panel = panel.merge(fs, left_on="farm", right_index=True, how="left")
    print(f"  farms with a shade summary: {fs.shape[0]}", flush=True)
    summary["farms_with_shade_summary"] = int(fs.shape[0])

    # ---- derived model columns ----------------------------------------------------------------
    panel["year"] = panel.month.dt.year
    panel["mon"] = panel.month.dt.month
    for k in (1, 2):
        panel[f"sin{k}"] = np.sin(2 * np.pi * k * panel.mon / 12)
        panel[f"cos{k}"] = np.cos(2 * np.pi * k * panel.mon / 12)
    panel["log_animal_days"] = np.log(panel.TOTAL_ANIMAL_DAYS.clip(lower=1))
    panel["merino"] = panel.BREED.astype("string").str.lower().str.contains("merino", na=False)

    out_path = DERIVED / "farm_month_panel_SENSITIVE.parquet"
    panel.to_parquet(out_path, index=False)

    # ---- report ---------------------------------------------------------------------------------
    A = panel[~panel.sparse_cohort]
    print("\n=== baseline, non-sparse cohort-months ===")
    tab = A.groupby("SPECIES").agg(
        deaths=("DEATH_COUNT", "sum"), animal_days=("TOTAL_ANIMAL_DAYS", "sum"),
        farms=("farm", "nunique"), rows=("farm", "size"))
    tab["head_years"] = (tab.animal_days / 365.25).round(0)
    tab["annual_pct"] = (100 * tab.deaths / tab.head_years).round(2)
    print(tab.to_string())
    summary["baseline_by_species"] = tab.reset_index().to_dict("records")

    print("\n=== power: deaths available for a heat-stratified contrast ===")
    sheep = A[A.SPECIES == "Sheep"]
    for lab, sel in (("all farm-months", sheep.index == sheep.index),
                     ("farm-months with >=1 THI>=79 day", sheep.days_thi_ge79 > 0),
                     ("farm-months with >=1 3-day heatwave", sheep.days_heatwave3 > 0),
                     ("farm-months with SPEI-3 <= -1 (drought)", sheep.spei_3 <= -1)):
        s = sheep[sel]
        print(f"  {lab:42s}: {len(s):6,} rows, {int(s.DEATH_COUNT.sum()):7,} deaths, "
              f"{s.farm.nunique():3d} farms")
        summary[f"power_{lab}"] = {"rows": int(len(s)), "deaths": int(s.DEATH_COUNT.sum()),
                                   "farms": int(s.farm.nunique())}

    print("\n=== between-farm shade variation (what a farm-level shelter term would use) ===")
    fv = A.groupby("farm").agg(pct_canopy=("farm_pct_canopy", "first"),
                               deaths=("DEATH_COUNT", "sum"),
                               animal_days=("TOTAL_ANIMAL_DAYS", "sum")).dropna()
    fv["annual_pct"] = 100 * fv.deaths / (fv.animal_days / 365.25)
    print(f"  {len(fv)} farms; farm canopy % quartiles: "
          f"{fv.pct_canopy.quantile([.25, .5, .75]).round(2).to_dict()}")
    print(f"  farm annual mortality % quartiles: "
          f"{fv.annual_pct.quantile([.25, .5, .75]).round(2).to_dict()}")
    print(f"  Spearman(farm canopy %, farm annual mortality %) = "
          f"{fv.pct_canopy.corr(fv.annual_pct, method='spearman'):.3f}  "
          f"[descriptive only -- confounded by design, see the module docstring]")
    summary["n_farms_with_canopy_and_deaths"] = int(len(fv))

    (OUT / "farm_month_panel_summary.json").write_text(json.dumps(summary, indent=2, default=float))
    print(f"\n-> {out_path}\n-> {OUT / 'farm_month_panel_summary.json'}")


if __name__ == "__main__":
    main()
