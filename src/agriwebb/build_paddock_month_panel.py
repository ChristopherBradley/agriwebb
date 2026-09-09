#!/usr/bin/env python3
"""
The paddock x month analysis panel for the shelter x mortality pre-registration
(output/PREREGISTRATION_SHELTER_MORTALITY.md, from design notes Section 8 steps 1, 2 and 6).

Everything Stage 1 did was a CROSS-SECTION: one row per paddock, deaths summed over all time,
exposure summed over all time. That design cannot carry a time-varying covariate (drought, season,
stocking) and it cannot separate "this paddock had deaths" from "this paddock had deaths in the
month it was stocked". This builds the panel version.

GRAIN         paddock x calendar month
OUTCOME       death head and death records in that paddock-month, in FOUR pre-registered variants
              (the base clean set plus the three pre-death-move arms from build_paddock_deaths)
OFFSET        animal-days in that paddock-month, from PADDOCK_LOAD_HISTORIES cleaned with the DB
              owner's conventions (DISTINCT, coalesced null ends, stays trimmed to the next stay's
              start, exclusive end) -- the same rule the deaths were attributed under, so the
              numerator and the denominator finally agree about who was where
EXPOSURE      three-class shade sufficiency (none / limited / ample) computed against the head
              ACTUALLY PRESENT that month, not a time-averaged stocking figure; plus continuous
              pct_canopy and the shadow-free directional fraction as secondary axes

SHADE SUFFICIENCY THRESHOLDS are from the literature, not from our own quantiles (design notes
Section 7 explicitly warns against quantile thresholds; STATS_LEARNING_GUIDE task 1c):
  sheep   0.4 m2/head   welfare minimum for sheep in containment (NSW DPI / MLA guidance)
          2.0 m2/head   the provision used in shade-vs-no-shade sheep experiments that changed
                        respiration rate and behaviour (Saunders et al. 2024, 2 m2/sheep;
                        Knight et al. 2023, 18 m2 for 20 sheep = 0.9; Lopez et al. 2015, 3)
  cattle  1.5 m2/head   MLA feedlot minimum
          3.0 m2/head   the level that improved performance over 2.7 in feedlot heifers
                        (Aguilar-Quinones et al. 2022)
CAVEAT carried into the write-up: canopy area is not usable shade. Ginane et al. (2025) found
ewes in a pasture with ONE tree (0.8% canopy) spent 44% of scans in its shade -- so a low-canopy
paddock is not a no-shade paddock, and the "none" class is defined by the per-head ratio rather
than by a canopy percentage. Shadow geometry (this project's own shadow pilot) means canopy area
approximates shade area only near solar noon, which is when heat shade matters and is not when
cold shelter matters.

NEGATIVE CONTROL. `is_confined` marks paddocks the DB owner's PASTURE_STATE_GROUP puts in
yard/pen/feedlot/laneway classes, where trees cannot shelter grazing stock. Stage 1's confined
stratum returning the same RR (1.236) is how this project learned its cross-sectional association
was confounded; the panel keeps the stratum so the same test is available and mandatory.

    conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
    python3 src/agriwebb/build_paddock_month_panel.py [--start 2019-01] [--end 2026-06]
"""
import argparse
import json
import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

RAW = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb")
SUSTAIN = RAW / "sustainability"
DERIVED = Path("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb")
EXPDATA = Path("output/experiment/data")
OUT = Path("output/data-scoping")

# literature shade-sufficiency thresholds, m2 of canopy per head present
SHADE_THRESHOLDS = {"sheep": (0.4, 2.0), "cattle": (1.5, 3.0)}
CONFINED_GROUPS = ("yard", "pen", "feedlot", "laneway", "confinement", "nonagriculture")


def latest(pattern, root=RAW):
    matches = sorted(root.glob(pattern))
    if not matches:
        raise FileNotFoundError(f"no file matching {pattern!r} in {root}")
    return sorted(matches, key=lambda p: (re.search(r"(\d{4}-\d{2}-\d{2})", p.name) or
                                          re.match("", "")).group(0) if
                  re.search(r"(\d{4}-\d{2}-\d{2})", p.name) else "")[-1]


def trimmed_spans(path, keep_paddocks):
    """PADDOCK_LOAD_HISTORIES with the DB owner's cleaning conventions. Identical rule to
    build_paddock_deaths.load_spans, INCLUDING the closed-end correction -- the offset and the
    numerator have to be built from the same occupancy panel or a death lands in a paddock-month
    with no exposure. A stay's end day counts as occupied unless the next stay starts on it
    (`end_closed`); see that docstring for why a strictly exclusive end is wrong here."""
    cols = ["FARM_ID", "PADDOCK_ID", "LIVESTOCK_ID", "LIVESTOCK_TYPE", "HEAD_COUNT",
            "START_DATE", "END_DATE", "DAY_COUNT"]
    parts = []
    for ch in pd.read_csv(path, usecols=cols, chunksize=1_000_000):
        parts.append(ch[ch.PADDOCK_ID.isin(keep_paddocks)])
    lh = pd.concat(parts, ignore_index=True).drop_duplicates()
    for c in ("START_DATE", "END_DATE"):
        lh[c] = pd.to_datetime(lh[c].str.slice(0, 19))
    lh["S"] = lh["START_DATE"].dt.normalize()
    e = lh["END_DATE"].dt.normalize()
    lh["E"] = e.fillna(lh["S"] + pd.to_timedelta(lh["DAY_COUNT"], unit="D"))
    lh["E"] = lh["E"].fillna(pd.Timestamp("2026-09-07"))
    lh = lh.sort_values(["LIVESTOCK_ID", "S", "E"], kind="mergesort")
    nxt = lh.groupby("LIVESTOCK_ID", sort=False)["S"].shift(-1)
    lh["E"] = lh["E"].where(~(nxt.notna() & (nxt < lh["E"])), nxt)
    lh["end_closed"] = ~(nxt.notna() & (nxt == lh["E"]))
    # the occupied interval is [S, E) plus the end day when nothing else claims it
    lh["E_occ"] = lh["E"] + pd.to_timedelta(lh["end_closed"].astype(int), unit="D")
    lh = lh[(lh["E_occ"] > lh["S"]) & (lh["HEAD_COUNT"] > 0)].copy()
    print(f"  trimmed spans: {len(lh):,} stays over {lh.PADDOCK_ID.nunique():,} paddocks "
          f"({lh['end_closed'].mean():.1%} with an unclaimed end day)", flush=True)
    return lh


def head_segments(lh):
    """Collapse the per-stay table into per-paddock segments of CONSTANT total head, by the
    +HEAD at start / -HEAD at end cumulative-sum trick.

    Why this and not per-stay arithmetic: 73% of paddock-months contain more than one stay and 67%
    contain more than one distinct mob, so "how many head were here at once" cannot be read off a
    single stay. Summing stay-days over-counts when mobs are concurrent; taking the longest stay
    under-counts when they are sequential (median 1.13x, 4x at the 90th percentile). Both feed
    straight into the shade-sufficiency ratio and would move paddocks between exposure classes.
    Segments are exact for both cases and cost one sort."""
    plus = lh[["PADDOCK_ID", "S", "HEAD_COUNT"]].rename(columns={"S": "t"})
    minus = lh[["PADDOCK_ID", "E_occ", "HEAD_COUNT"]].rename(columns={"E_occ": "t"})
    minus = minus.assign(HEAD_COUNT=-minus["HEAD_COUNT"])
    d = (pd.concat([plus, minus], ignore_index=True)
         .groupby(["PADDOCK_ID", "t"], as_index=False)["HEAD_COUNT"].sum()
         .sort_values(["PADDOCK_ID", "t"], kind="mergesort"))
    d["n_head"] = d.groupby("PADDOCK_ID", sort=False)["HEAD_COUNT"].cumsum().round(6)
    d["t_end"] = d.groupby("PADDOCK_ID", sort=False)["t"].shift(-1)
    seg = d.dropna(subset=["t_end"])
    seg = seg[seg["n_head"] > 0][["PADDOCK_ID", "t", "t_end", "n_head"]]
    print(f"  head segments: {len(seg):,} constant-head intervals over "
          f"{seg.PADDOCK_ID.nunique():,} paddocks", flush=True)
    return seg


def monthly_exposure(seg, lo, hi):
    """animal-days, occupied days and MEAN CONCURRENT HEAD per paddock-month, by splitting the
    constant-head segments at month boundaries. occupied_days is the true union of occupied days
    and mean_head = animal_days / occupied_days is the head that actually had to share the shade
    on an average occupied day."""
    seg = seg[(seg.t_end > lo) & (seg.t <= hi)].copy()
    rows = []
    for m in pd.period_range(lo, hi, freq="M"):
        ms, me = m.start_time, m.end_time.normalize() + pd.Timedelta(days=1)
        sub = seg[(seg.t < me) & (seg.t_end > ms)]
        if sub.empty:
            continue
        days = (np.minimum(sub.t_end.values, me.to_datetime64())
                - np.maximum(sub.t.values, ms.to_datetime64())).astype("timedelta64[D]").astype(int)
        rows.append(pd.DataFrame({
            "PADDOCK_ID": sub.PADDOCK_ID.values,
            "month": m,
            "animal_days": sub.n_head.values * days,
            "occupied_days": days,
        }))
    ex = pd.concat(rows, ignore_index=True)
    g = ex.groupby(["PADDOCK_ID", "month"], as_index=False, observed=True).agg(
        animal_days=("animal_days", "sum"), occupied_days=("occupied_days", "sum"))
    g["mean_head"] = g.animal_days / g.occupied_days.clip(lower=1)
    return g


def paddock_species():
    """Sheep vs cattle share of head-days per paddock. PADDOCK_LOAD_HISTORIES has no species
    column, so this uses the project's own paddock_species pull (7,291 paddocks, 2015-2026)."""
    sp = pd.read_csv(RAW / "paddock_species_2026-08-26.csv",
                     usecols=["PADDOCK_ID", "SPECIES", "HEAD_DAYS"])
    w = sp.pivot_table(index="PADDOCK_ID", columns="SPECIES", values="HEAD_DAYS",
                       aggfunc="sum").fillna(0.0)
    for c in ("Sheep", "Cattle"):
        if c not in w:
            w[c] = 0.0
    tot = w[["Sheep", "Cattle"]].sum(axis=1)
    out = pd.DataFrame({
        "sheep_share": (w["Sheep"] / tot.replace(0, np.nan)),
        "species_headdays": tot,
    })
    out["species"] = np.where(out.sheep_share >= 0.9, "sheep",
                      np.where(out.sheep_share <= 0.1, "cattle", "mixed"))
    out.loc[out.species_headdays == 0, "species"] = "unknown"
    return out.reset_index()


def shade_class(canopy_m2, head, species):
    """Three-class shade sufficiency against the literature thresholds. Returns a categorical."""
    lo_t = np.where(species == "cattle", SHADE_THRESHOLDS["cattle"][0],
                    SHADE_THRESHOLDS["sheep"][0])
    hi_t = np.where(species == "cattle", SHADE_THRESHOLDS["cattle"][1],
                    SHADE_THRESHOLDS["sheep"][1])
    per_head = canopy_m2 / np.maximum(head, 1.0)
    out = np.where(per_head < lo_t, "none", np.where(per_head < hi_t, "limited", "ample"))
    return pd.Categorical(out, categories=["none", "limited", "ample"], ordered=True),  per_head


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2019-01")
    ap.add_argument("--end", default="2026-06")
    ap.add_argument("--events", default=None,
                    help="death_events parquet (default: newest in DERIVED)")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    lo = pd.Period(args.start, "M").start_time
    hi = pd.Period(args.end, "M").end_time.normalize()

    # ---- paddock frame: geometry, area, farm, exclusion flags from the deaths build ----------
    print("loading paddock frame...", flush=True)
    # NB: exclude the --limit smoke-test artefacts. They sort AFTER the real ones
    # ("..._2026-09-07_SMOKE400_SENSITIVE" > "..._2026-09-07_SENSITIVE"), so a plain sorted()[-1]
    # silently builds the whole panel from 400 death records.
    def newest(pattern):
        c = [f for f in DERIVED.glob(pattern) if "SMOKE" not in f.name]
        if not c:
            raise FileNotFoundError(f"no non-smoke file matching {pattern!r} in {DERIVED}")
        return sorted(c, key=lambda f: re.search(r"(\d{4}-\d{2}-\d{2})", f.name).group(1))[-1]

    ev_path = Path(args.events) if args.events else newest("death_events_*_SENSITIVE.parquet")
    pp_path = newest("deaths_per_paddock_2*_SENSITIVE.csv")
    print(f"  events: {ev_path.name}\n  paddock flags: {pp_path.name}", flush=True)
    pp = pd.read_csv(pp_path, low_memory=False)
    keep = ["ENCRYPTED_PADDOCK_ID", "PADDOCK_ID", "FARM_ID", "TITLE", "PASTURE_STATE",
            "pasture_state_group", "title_class", "excl_bookkeeping", "excl_nongrazing",
            "qualifying_farm", "area_ha", "status", "in_occupancy_universe"]
    pad = pp[[c for c in keep if c in pp.columns]].copy()
    pad = pad.rename(columns={"PADDOCK_ID": "PADDOCK_UUID",
                              "ENCRYPTED_PADDOCK_ID": "PADDOCK_ID"})
    pad = pad.dropna(subset=["PADDOCK_ID"])
    pad["PADDOCK_ID"] = pad["PADDOCK_ID"].str.lower()

    beta = pd.read_csv(latest("beta_records_*.csv"),
                       usecols=["PADDOCK_ID", "ENCRYPTED_PADDOCK_ID", "ENCRYPTED_FARM_ID"])
    beta = beta.dropna(subset=["ENCRYPTED_PADDOCK_ID"]).drop_duplicates("ENCRYPTED_PADDOCK_ID")
    pad = pad.merge(beta[["ENCRYPTED_PADDOCK_ID", "ENCRYPTED_FARM_ID"]]
                    .rename(columns={"ENCRYPTED_PADDOCK_ID": "PADDOCK_ID",
                                     "ENCRYPTED_FARM_ID": "farm"}),
                    on="PADDOCK_ID", how="left")
    pad["farm"] = pad["farm"].astype("string").str.upper()

    # confinement: the negative-control stratum
    grp = pad["pasture_state_group"].astype("string").str.lower().fillna("")
    state = pad["PASTURE_STATE"].astype("string").str.lower().fillna("")
    pad["is_confined"] = grp.isin(CONFINED_GROUPS) | state.str.contains(
        "yard|pen|feedlot|laneway|lane way", na=False)
    pad["is_grazing"] = (grp == "grazing") & ~pad["is_confined"]

    # ---- shelter exposure --------------------------------------------------------------------
    ds = pd.read_parquet(EXPDATA / "paddock_directional_shelter.parquet")
    ds["PADDOCK_ID"] = ds.PADDOCK_ID.str.lower()
    dz = pd.read_parquet(EXPDATA / "paddock_canopy_distance_zones.parquet")
    dz["PADDOCK_ID"] = dz.PADDOCK_ID.str.lower()
    pad = pad.merge(ds[["PADDOCK_ID", "pct_canopy", "pct_shadow_free_sheltered",
                        "pct_shadow_prone_sheltered"]], on="PADDOCK_ID", how="left")
    pad = pad.merge(dz[["PADDOCK_ID", "pct_b_0_20", "pct_b_20_40"]], on="PADDOCK_ID", how="left")
    pad["canopy_m2"] = pad["pct_canopy"] / 100.0 * pad["area_ha"] * 1e4
    print(f"  paddocks with a canopy extraction: {pad.pct_canopy.notna().sum():,} / {len(pad):,}",
          flush=True)

    # water metrics -- a confounder class this project never had
    wm = SUSTAIN / "paddock_water_metrics_2026-09-07.csv"
    if wm.exists():
        w = pd.read_csv(wm, usecols=["ENCRYPTED_PADDOCK_ID", "AVERAGE_DISTANCE", "MAX_DISTANCE",
                                     "NUM_WATER_SOURCES"])
        w["PADDOCK_ID"] = w.ENCRYPTED_PADDOCK_ID.astype(str).str.lower()
        pad = pad.merge(w.drop(columns="ENCRYPTED_PADDOCK_ID").drop_duplicates("PADDOCK_ID"),
                        on="PADDOCK_ID", how="left")
        print(f"  paddocks with water metrics: {pad.AVERAGE_DISTANCE.notna().sum():,}", flush=True)

    # ---- exposure panel ----------------------------------------------------------------------
    print("building the occupancy panel...", flush=True)
    lh = trimmed_spans(latest("paddock_load_histories_*.csv"), set(pad.PADDOCK_ID))
    ex = monthly_exposure(head_segments(lh), lo, hi)
    print(f"  paddock-months with exposure: {len(ex):,} "
          f"({ex.PADDOCK_ID.nunique():,} paddocks, {ex.month.nunique()} months)", flush=True)

    sp = paddock_species()
    pad = pad.merge(sp, on="PADDOCK_ID", how="left")
    pad["species"] = pad["species"].fillna("unknown")

    # ---- outcome ------------------------------------------------------------------------------
    ev = pd.read_parquet(ev_path)
    ev["PADDOCK_ID"] = ev.PADDOCK_ID.astype(str).str.lower()
    ev["month"] = ev["D"].dt.to_period("M")
    n_all, head_all = len(ev), float(ev["HEAD_COUNT"].sum())
    ev = ev[(ev["D"] >= lo) & (ev["D"] <= hi)]
    print(f"  death events: {len(ev):,} of {n_all:,} inside {args.start}..{args.end} "
          f"({ev['HEAD_COUNT'].sum():,.0f} of {head_all:,.0f} head)", flush=True)
    base_ok = ~(ev["excl_bulk_iam"].fillna(False) | ev["excl_text"].fillna(False))
    variants = {
        "clean": base_ok & ~ev["excl_same_day_move"].fillna(False),
        "arm1": base_ok & ~ev["excl_move_le1"].fillna(False),
        "arm7": base_ok & ~ev["excl_move_le7"].fillna(False),
        "raw": pd.Series(True, index=ev.index),
    }
    outcome = None
    for name, sel in variants.items():
        agg = (ev[sel].groupby(["PADDOCK_ID", "month"], observed=True)
               .agg(**{f"deaths_head_{name}": ("HEAD_COUNT", "sum"),
                       f"death_records_{name}": ("EVENT_ID", "nunique")}))
        outcome = agg if outcome is None else outcome.join(agg, how="outer")
    # arm7r: <=7-day deaths counted at the ORIGIN paddock instead of dropped
    r = ev[base_ok].copy()
    move7 = r["excl_move_le7"].fillna(False) & r["ORIGIN_PADDOCK"].notna()
    r["PADDOCK_ID"] = r["PADDOCK_ID"].where(~move7, r["ORIGIN_PADDOCK"].astype(str).str.lower())
    agg = (r.groupby(["PADDOCK_ID", "month"], observed=True)
           .agg(deaths_head_arm7r=("HEAD_COUNT", "sum"),
                death_records_arm7r=("EVENT_ID", "nunique")))
    outcome = outcome.join(agg, how="outer").reset_index()
    print(f"  paddock-months with >=1 death: {len(outcome):,}", flush=True)

    # ---- assemble ------------------------------------------------------------------------------
    panel = ex.merge(outcome, on=["PADDOCK_ID", "month"], how="left")
    for c in panel.columns:
        if c.startswith(("deaths_head_", "death_records_")):
            panel[c] = panel[c].fillna(0)
    panel = panel.merge(pad, on="PADDOCK_ID", how="left")

    # deaths recorded in a paddock-month with no occupancy row are dropped by the inner logic
    # above; count them, because a large number would mean the offset is wrong, not the outcome
    orphan = outcome.merge(ex[["PADDOCK_ID", "month"]], on=["PADDOCK_ID", "month"], how="left",
                           indicator=True)
    n_orphan = int((orphan["_merge"] == "left_only").sum())
    orphan_head = float(orphan.loc[orphan["_merge"] == "left_only", "deaths_head_clean"].sum())
    print(f"  paddock-months with deaths but NO occupancy row: {n_orphan:,} "
          f"({orphan_head:,.0f} head) -- these carry no offset and are excluded", flush=True)

    # ---- shade sufficiency ---------------------------------------------------------------------
    cls, per_head = shade_class(panel["canopy_m2"].to_numpy(float),
                                panel["mean_head"].to_numpy(float),
                                panel["species"].to_numpy(str))
    panel["shade_m2_per_head"] = per_head
    panel["shade_class"] = cls
    panel.loc[panel["canopy_m2"].isna(), "shade_class"] = np.nan
    panel["cover_pp10"] = panel["pct_canopy"] / 10.0
    panel["log_area"] = np.log(panel["area_ha"].clip(lower=0.01))
    panel["log_stocking"] = np.log((panel["mean_head"] / panel["area_ha"].clip(lower=0.01))
                                   .clip(lower=1e-3))
    panel["year"] = panel["month"].dt.year
    panel["mon"] = panel["month"].dt.month
    for k in (1, 2):
        panel[f"sin{k}"] = np.sin(2 * np.pi * k * panel["mon"] / 12)
        panel[f"cos{k}"] = np.cos(2 * np.pi * k * panel["mon"] / 12)

    # farm-month drought, for the step-5 drought x shelter arm
    spei_p = EXPDATA / "farm_monthly_spei.parquet"
    if spei_p.exists():
        sp3 = pd.read_parquet(spei_p)
        sp3["farm"] = sp3.FARM_ID.astype(str).str.upper()
        sp3["month"] = pd.PeriodIndex(
            pd.to_datetime(dict(year=sp3.year, month=sp3.month, day=1)), freq="M")
        panel = panel.merge(sp3[["farm", "month", "spei_3", "spei_6", "balance_mm"]],
                            on=["farm", "month"], how="left")
        print(f"  paddock-months with SPEI: {panel.spei_3.notna().mean():.1%}", flush=True)

    # rotational vs set-stocked management style (design notes 4.6 / step 6)
    stay_len = lh.assign(days=(lh.E_occ - lh.S).dt.days).groupby("PADDOCK_ID")["days"].mean()
    farm_of = pad.set_index("PADDOCK_ID")["farm"]
    fs = pd.DataFrame({"days": stay_len, "farm": farm_of}).dropna()
    farm_style = fs.groupby("farm")["days"].median().rename("farm_median_stay_days")
    panel = panel.merge(farm_style, left_on="farm", right_index=True, how="left")
    panel["management"] = np.where(panel.farm_median_stay_days <= 30, "rotational",
                            np.where(panel.farm_median_stay_days.notna(), "set_stocked", "unknown"))

    # ---- analysis flags -------------------------------------------------------------------------
    panel["analysis_ready"] = (
        panel["animal_days"].gt(0)
        & panel["shade_class"].notna()
        & ~panel["excl_bookkeeping"].fillna(False).astype(bool)
        & panel["is_grazing"].fillna(False).astype(bool)
        & panel["qualifying_farm"].fillna(False).astype(bool)
    )
    panel["negative_control"] = (
        panel["animal_days"].gt(0) & panel["shade_class"].notna()
        & panel["is_confined"].fillna(False).astype(bool))

    out_path = DERIVED / "paddock_month_panel_SENSITIVE.parquet"
    panel.to_parquet(out_path, index=False)

    # ---- report ---------------------------------------------------------------------------------
    A = panel[panel.analysis_ready]
    summary = {
        "window": f"{args.start} -> {args.end}",
        "events_file": ev_path.name,
        "panel_rows": int(len(panel)),
        "panel_paddocks": int(panel.PADDOCK_ID.nunique()),
        "panel_farms": int(panel.farm.nunique()),
        "orphan_death_paddock_months": n_orphan,
        "orphan_death_head": orphan_head,
        "analysis_ready_rows": int(len(A)),
        "analysis_ready_paddocks": int(A.PADDOCK_ID.nunique()),
        "analysis_ready_farms": int(A.farm.nunique()),
        "analysis_ready_animal_days": float(A.animal_days.sum()),
        "shade_thresholds_m2_per_head": SHADE_THRESHOLDS,
    }
    for v in ("raw", "clean", "arm1", "arm7", "arm7r"):
        summary[f"deaths_head_{v}"] = float(A[f"deaths_head_{v}"].sum())
        summary[f"death_records_{v}"] = int(A[f"death_records_{v}"].sum())

    print("\n=== analysis-ready panel ===")
    print(json.dumps(summary, indent=2, default=float))

    print("\n--- shade class x deaths (analysis-ready, primary arm1) ---")
    tab = A.groupby("shade_class", observed=False).agg(
        paddock_months=("PADDOCK_ID", "size"),
        paddocks=("PADDOCK_ID", "nunique"),
        farms=("farm", "nunique"),
        animal_days=("animal_days", "sum"),
        deaths_head=("deaths_head_arm1", "sum"),
        death_records=("death_records_arm1", "sum"))
    tab["deaths_per_1000_ad"] = (1000 * tab.deaths_head / tab.animal_days).round(4)
    print(tab.to_string())
    summary["shade_class_table"] = tab.reset_index().to_dict("records")

    print("\n--- how many FARMS have within-farm variation in shade class? ---")
    nv = A.groupby("farm")["shade_class"].nunique()
    print(f"  farms with >=2 shade classes present: {int((nv >= 2).sum())} of {len(nv)}")
    print(f"  farms with all 3: {int((nv == 3).sum())}")
    summary["farms_with_within_variation"] = int((nv >= 2).sum())
    summary["farms_total"] = int(len(nv))

    print("\n--- negative-control stratum (confined paddocks) ---")
    N = panel[panel.negative_control]
    ntab = N.groupby("shade_class", observed=False).agg(
        paddock_months=("PADDOCK_ID", "size"), paddocks=("PADDOCK_ID", "nunique"),
        animal_days=("animal_days", "sum"), deaths_head=("deaths_head_arm1", "sum"))
    print(ntab.to_string())
    summary["negative_control_rows"] = int(len(N))
    summary["negative_control_deaths_head"] = float(N.deaths_head_arm1.sum())
    summary["negative_control_table"] = ntab.reset_index().to_dict("records")

    print("\n--- management style ---")
    print(A.groupby("management").agg(farms=("farm", "nunique"),
                                      paddock_months=("PADDOCK_ID", "size"),
                                      deaths_head=("deaths_head_arm1", "sum")).to_string())

    (OUT / "paddock_month_panel_summary.json").write_text(
        json.dumps(summary, indent=2, default=float))
    print(f"\n-> {out_path}\n-> {OUT / 'paddock_month_panel_summary.json'}")


if __name__ == "__main__":
    main()
