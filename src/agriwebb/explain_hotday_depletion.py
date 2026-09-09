#!/usr/bin/env python3
"""
Design-notes Section 6 left a gate open: recorded deaths on our beta farms are DEPLETED on
heat-stress days (0.75x at THI>=79, 0.35x on 3-day heatwaves), which makes a heatwave x shelter
interaction uninterpretable until the depletion is explained. Step 5 of the pre-registration
(design notes Section 8) cannot be fixed without an answer, so this script tests the four
explanations the notes name, using only data already on disk.

  T1  DENOMINATOR.       explore_deaths_on_hot_days.py used FARM-DAYS as the denominator, which
                         assumes stocking does not track THI. Rebuilds the denominator as true
                         ANIMAL-DAYS per farm-day from the trimmed PADDOCK_LOAD_HISTORIES panel
                         (the DB owner's cleaning conventions, as adopted in build_paddock_deaths)
                         and recomputes the enrichment. If farms carry fewer animals in the hot
                         part of summer, part of the depletion is just a missing denominator.

  T2  REPORTING/WORK.    Is it deaths that are depleted on hot days, or FARM ACTIVITY? Uses mob
                         MOVEMENTS (stay starts in PADDOCK_LOAD_HISTORIES) as a negative-control
                         outcome: an event that is recorded when someone works stock, and whose
                         true rate has no reason to fall with heat the way a death rate would
                         rise. If movements are depleted as hard as deaths, the death series is
                         measuring when people work, not when animals die.

  T3  SPECIES.           Our beta deaths are 96% sheep by head on qualifying farms, and sheep are
                         less heat-sensitive than cattle. There is no mob -> species field in the
                         local pulls, so species is resolved two ways: (a) day-grain, splitting
                         farms by their own species composition (from his MONTHLY_FARM_EXPOSURE
                         animal-days) into sheep-dominant / cattle-dominant / mixed; (b)
                         farm-month grain, using his MONTHLY_FARM_DEATH_RATES_..._MOB view, which
                         IS species-resolved, against the count of hot days in that farm-month.

  T4  WITHIN-FARM.       The pooled comparison lets farm composition drive the result (31% of
                         THI>=79 death head sits on 2 farms). Repeats the contrast conditionally
                         within farm-month strata -- each death day compared only with other days
                         that same farm was stocked in that same month -- which is the exposure
                         side of the case-crossover the design would use.

Writes output/data-scoping/hotday_depletion_diagnosis_<date>.json and prints a verdict block.

    conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
    python3 src/agriwebb/explain_hotday_depletion.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

RAW = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb")
SUSTAIN = RAW / "sustainability"
OUT = Path("output/data-scoping")
TODAY = "2026-09-09"
THI_HOT = 79          # his "moderate-severe" band, the one Section 6 headlines
SUMMER = (12, 1, 2)


def beta_farm_map():
    br = pd.read_csv(RAW / "beta_records_2026-08-26.csv",
                     usecols=["FARM_ID", "ENCRYPTED_FARM_ID"]).drop_duplicates()
    uuid2hex = dict(zip(br.FARM_ID.astype(str), br.ENCRYPTED_FARM_ID.astype(str).str.upper()))
    return uuid2hex, set(uuid2hex.values())


def load_thi(beta):
    parts = []
    for ch in pd.read_csv(SUSTAIN / "aw_active_farms_thi_2026-09-07.csv", chunksize=2_000_000):
        ch["FARM_ID"] = ch.FARM_ID.astype(str).str.upper()
        parts.append(ch[ch.FARM_ID.isin(beta)])
    t = pd.concat(parts, ignore_index=True)
    t["DATE"] = pd.to_datetime(t.DATE)
    t = t.sort_values(["FARM_ID", "DATE"])
    hot = (t.MAX_TEMP_THI >= THI_HOT).astype(int)
    t["hot"] = hot.astype(bool)
    t["hw3"] = (hot.groupby(t.FARM_ID).rolling(3, min_periods=3).sum()
                .reset_index(level=0, drop=True) == 3)
    t["mon"] = t.DATE.dt.month
    t["dow"] = t.DATE.dt.dayofweek
    return t


def load_deaths(uuid2hex):
    d = pd.read_csv(RAW / "death_records_mob_2026-09-07.csv")
    d = d.drop_duplicates(subset=["RECORD_ID", "ID_MOB"])
    fid = d.FARM_ID.astype(str)
    d["FARM_HEX"] = (fid.map(uuid2hex) if fid.str.contains("-").mean() > 0.5
                     else fid.str.upper())
    d["DATE"] = (pd.to_datetime(d.OBSERVATION_DATE, errors="coerce", utc=True)
                 .dt.tz_convert(None).dt.normalize())
    return d.dropna(subset=["DATE", "FARM_HEX"])


def trimmed_stays(beta_hex_lower):
    """PADDOCK_LOAD_HISTORIES stays for beta farms, cleaned with the DB owner's conventions
    (see build_paddock_deaths.load_spans): DISTINCT, null end coalesced from DAY_COUNT, each
    stay's end trimmed to the next stay's start for the same livestock, zero-duration dropped,
    end exclusive. FARM_ID here is the lowercase uuid form, mapped to hex by the caller."""
    cols = ["FARM_ID", "PADDOCK_ID", "LIVESTOCK_ID", "HEAD_COUNT", "START_DATE", "END_DATE",
            "DAY_COUNT"]
    parts = []
    for ch in pd.read_csv(RAW / "paddock_load_histories_2026-09-07.csv", usecols=cols,
                          chunksize=1_000_000):
        parts.append(ch[ch.FARM_ID.astype(str).str.lower().isin(beta_hex_lower)])
    lh = pd.concat(parts, ignore_index=True).drop_duplicates()
    print(f"  PLH beta rows: {len(lh):,}", flush=True)
    for c in ("START_DATE", "END_DATE"):
        lh[c] = pd.to_datetime(lh[c].str.slice(0, 19))
    lh["S"] = lh["START_DATE"].dt.normalize()
    e = lh["END_DATE"].dt.normalize()
    lh["E"] = e.fillna(lh["S"] + pd.to_timedelta(lh["DAY_COUNT"], unit="D")).fillna(
        pd.Timestamp("2026-09-07"))
    lh = lh.sort_values(["LIVESTOCK_ID", "S", "E"], kind="mergesort")
    nxt = lh.groupby("LIVESTOCK_ID", sort=False)["S"].shift(-1)
    lh["E"] = lh["E"].where(~(nxt.notna() & (nxt < lh["E"])), nxt)
    lh = lh[(lh["E"] > lh["S"]) & (lh["HEAD_COUNT"] > 0)]
    return lh


def farm_day_animal_days(lh, _unused, index_dates):
    """Head present on each farm-day, by the +HEAD at start / -HEAD at end cumulative-sum trick
    rather than expanding every stay to daily rows. PADDOCK_LOAD_HISTORIES' FARM_ID is already
    the encrypted hex id (lowercase), not the uuid the death tables use."""
    lh = lh.copy()
    lh["FARM_HEX"] = lh.FARM_ID.astype(str).str.upper()
    lo, hi = index_dates
    lh = lh[(lh.E > lo) & (lh.S <= hi)]
    plus = lh[["FARM_HEX", "S", "HEAD_COUNT"]].rename(columns={"S": "DATE"})
    minus = lh[["FARM_HEX", "E", "HEAD_COUNT"]].rename(columns={"E": "DATE"})
    minus["HEAD_COUNT"] = -minus["HEAD_COUNT"]
    delta = (pd.concat([plus, minus], ignore_index=True)
             .groupby(["FARM_HEX", "DATE"], as_index=False)["HEAD_COUNT"].sum())
    frames = []
    for farm, sub in delta.groupby("FARM_HEX"):
        idx = pd.date_range(lo, hi, freq="D")
        s = sub.set_index("DATE")["HEAD_COUNT"].reindex(idx, fill_value=0).cumsum()
        frames.append(pd.DataFrame({"FARM_ID": farm, "DATE": idx, "head": s.values}))
    fd = pd.concat(frames, ignore_index=True)
    fd["head"] = fd["head"].clip(lower=0)
    return fd


def enrichment(deaths, days, cond_col, weight_col=None, head_col="HEAD_COUNT"):
    """Share of death head on `cond_col` days vs the share of EXPOSURE on those days.
    weight_col=None reproduces the design-notes denominator (each farm-day counts 1);
    weight_col='head' uses animal-days."""
    w = np.ones(len(days)) if weight_col is None else days[weight_col].to_numpy(float)
    tot_w = w.sum()
    if tot_w == 0:
        return None
    hot_w = w[days[cond_col].to_numpy(bool)].sum()
    dh = deaths[head_col].sum()
    hot_h = deaths.loc[deaths[cond_col].to_numpy(bool), head_col].sum()
    if dh == 0 or hot_w == 0:
        return None
    return {
        "death_records": int(deaths[cond_col].sum()),
        "death_head": float(hot_h),
        "pct_death_head": round(100 * hot_h / dh, 1),
        "pct_exposure": round(100 * hot_w / tot_w, 1),
        "enrichment": round((hot_h / dh) / (hot_w / tot_w), 3),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    res = {"date": TODAY, "thi_hot": THI_HOT}
    uuid2hex, beta = beta_farm_map()

    print("loading THI (2.1 GB, chunked)...", flush=True)
    thi = load_thi(beta)
    print(f"  THI: {len(thi):,} farm-days, {thi.FARM_ID.nunique()} beta farms, "
          f"{thi.DATE.min().date()} -> {thi.DATE.max().date()}", flush=True)

    deaths = load_deaths(uuid2hex)
    dj = deaths.merge(thi, left_on=["FARM_HEX", "DATE"], right_on=["FARM_ID", "DATE"],
                      how="inner", suffixes=("", "_t"))
    print(f"  deaths matched to a THI farm-day: {len(dj):,} records, "
          f"{int(dj.HEAD_COUNT.sum()):,} head", flush=True)

    # active-reporting restriction, as in the original exploration
    dj["fm"] = dj.FARM_HEX + "_" + dj.DATE.dt.to_period("M").astype(str)
    thi["fm"] = thi.FARM_ID + "_" + thi.DATE.dt.to_period("M").astype(str)
    active = set(dj.fm)
    ta = thi[thi.fm.isin(active)].copy()
    print(f"  farm-days in active-reporting farm-months: {len(ta):,}", flush=True)

    # ---------------- T1: animal-day denominator -------------------------------------------
    print("\nT1  rebuilding the denominator as true animal-days...", flush=True)
    lh = trimmed_stays({f.lower() for f in beta})
    fd = farm_day_animal_days(lh, uuid2hex, (thi.DATE.min(), thi.DATE.max()))
    ta = ta.merge(fd, on=["FARM_ID", "DATE"], how="left")
    ta["head"] = ta["head"].fillna(0)
    print(f"  farm-days stocked: {(ta['head'] > 0).mean():.1%}", flush=True)

    t1 = {}
    for label, sub_d, sub_t in (("all year", dj, ta),
                                ("summer", dj[dj.mon.isin(SUMMER)], ta[ta.mon.isin(SUMMER)])):
        for cond in ("hot", "hw3"):
            t1[f"{label} | {cond} | farm-days"] = enrichment(sub_d, sub_t, cond)
            t1[f"{label} | {cond} | animal-days"] = enrichment(sub_d, sub_t, cond, "head")
    res["T1_denominator"] = t1
    print(pd.DataFrame(t1).T.to_string())

    # is stocking itself lower on hot days?
    stocked = ta[ta["head"] > 0]
    res["T1_stocking_on_hot_days"] = {
        "mean_head_hot": round(float(stocked.loc[stocked.hot, "head"].mean()), 1),
        "mean_head_not_hot": round(float(stocked.loc[~stocked.hot, "head"].mean()), 1),
        "summer_mean_head_hot": round(float(
            stocked.loc[stocked.hot & stocked.mon.isin(SUMMER), "head"].mean()), 1),
        "summer_mean_head_not_hot": round(float(
            stocked.loc[~stocked.hot & stocked.mon.isin(SUMMER), "head"].mean()), 1),
    }
    print("\n  stocking on hot vs not-hot days:",
          json.dumps(res["T1_stocking_on_hot_days"]))

    # ---------------- T2: movements as a negative-control outcome ---------------------------
    print("\nT2  mob movements as a negative-control outcome...", flush=True)
    mv = lh.copy()
    mv["FARM_HEX"] = mv.FARM_ID.astype(str).str.upper()
    mv = mv[["FARM_HEX", "S", "HEAD_COUNT"]].rename(columns={"S": "DATE"})
    mvj = mv.merge(thi, left_on=["FARM_HEX", "DATE"], right_on=["FARM_ID", "DATE"], how="inner")
    mvj = mvj[mvj.fm.isin(active)]
    t2 = {}
    for label, sel in (("all year", slice(None)), ("summer", mvj.mon.isin(SUMMER))):
        sub_m = mvj if label == "all year" else mvj[sel]
        sub_t = ta if label == "all year" else ta[ta.mon.isin(SUMMER)]
        sub_d = dj if label == "all year" else dj[dj.mon.isin(SUMMER)]
        for cond in ("hot", "hw3"):
            t2[f"{label} | {cond} | MOVES (records)"] = enrichment(
                sub_m.assign(one=1), sub_t, cond, "head", head_col="one")
            t2[f"{label} | {cond} | DEATHS (head)"] = enrichment(sub_d, sub_t, cond, "head")
    res["T2_movement_negative_control"] = t2
    print(pd.DataFrame(t2).T.to_string())

    # weekday, to separate "hot" from "nobody works today"
    dow_moves = mvj.groupby("dow").size() / len(mvj)
    dow_deaths = dj.groupby("dow").HEAD_COUNT.sum() / dj.HEAD_COUNT.sum()
    dow_days = ta.groupby("dow").size() / len(ta)
    res["T2_weekday_share"] = {
        "moves": dow_moves.round(3).to_dict(),
        "death_head": dow_deaths.round(3).to_dict(),
        "farm_days": dow_days.round(3).to_dict(),
    }
    print("\n  weekday share (0=Mon):",
          json.dumps(res["T2_weekday_share"], default=float))

    # enrichment restricted to weekdays only, so a weekend effect cannot drive it
    wd_d = dj[dj.dow < 5]
    wd_t = ta[ta.dow < 5]
    res["T2_weekdays_only"] = {
        c: enrichment(wd_d, wd_t, c, "head") for c in ("hot", "hw3")}
    print("  weekdays-only, animal-day denominator:",
          json.dumps(res["T2_weekdays_only"]))

    # ---------------- T3: species -----------------------------------------------------------
    print("\nT3  species...", flush=True)
    # SOURCE NOTE (checked 2026-09-09): MONTHLY_FARM_EXPOSURE covers exactly ONE of our 37
    # qualifying farms, so it cannot give farm species composition here despite being the
    # natural-looking table. MONTHLY_FARM_DEATH_RATES_..._MOB carries TOTAL_ANIMAL_DAYS for all
    # 37 and is species-resolved, so composition comes from its denominator.
    mdr_all = pd.read_csv(
        SUSTAIN / "monthly_farm_death_rates_mortality_study_mob_2026-09-07.csv",
        usecols=["FARM_ID", "CALENDAR_MONTH", "SPECIES", "TOTAL_ANIMAL_DAYS", "DEATH_COUNT"],
        dtype={"FARM_ID": "string"})
    mdr_all["FARM_ID"] = mdr_all.FARM_ID.astype(str).str.upper()
    exp = mdr_all[mdr_all.FARM_ID.isin(beta)].copy()
    exp["SPECIES"] = exp.SPECIES.astype(str).str.strip().str.capitalize()
    comp = (exp.groupby(["FARM_ID", "SPECIES"]).TOTAL_ANIMAL_DAYS.sum().unstack(fill_value=0))
    for c in ("Sheep", "Cattle"):
        if c not in comp:
            comp[c] = 0.0
    comp["sheep_share"] = comp["Sheep"] / comp[["Sheep", "Cattle"]].sum(axis=1).replace(0, np.nan)
    def klass(x):
        if pd.isna(x):
            return "unknown"
        return "sheep_dominant" if x >= 0.8 else ("cattle_dominant" if x <= 0.2 else "mixed")
    comp["klass"] = comp.sheep_share.map(klass)
    res["T3_farm_composition"] = comp.klass.value_counts().to_dict()
    print("  farm species classes:", res["T3_farm_composition"])

    dj["klass"] = dj.FARM_HEX.map(comp.klass)
    ta["klass"] = ta.FARM_ID.map(comp.klass)
    t3a = {}
    for k in ("sheep_dominant", "cattle_dominant", "mixed"):
        sd, st = dj[dj.klass == k], ta[ta.klass == k]
        if len(sd) < 20 or len(st) < 200:
            t3a[k] = {"note": f"too few ({len(sd)} death records, {len(st)} farm-days)"}
            continue
        t3a[k] = {"hot": enrichment(sd, st, "hot", "head"),
                  "hw3": enrichment(sd, st, "hw3", "head"),
                  "n_farms": int(sd.FARM_HEX.nunique())}
    res["T3_by_farm_species_class"] = t3a
    print(json.dumps(t3a, indent=2, default=float))

    # (b) farm-month grain on his species-resolved view
    mdr = exp.copy()
    mdr["CALENDAR_MONTH"] = pd.to_datetime(mdr.CALENDAR_MONTH).dt.to_period("M")
    fm = (mdr.groupby(["FARM_ID", "CALENDAR_MONTH", "SPECIES"], as_index=False)
          [["TOTAL_ANIMAL_DAYS", "DEATH_COUNT"]].sum())
    thi["CALENDAR_MONTH"] = thi.DATE.dt.to_period("M")
    hotm = (thi.groupby(["FARM_ID", "CALENDAR_MONTH"])
            .agg(hot_days=("hot", "sum"), n_days=("hot", "size"),
                 mean_thi=("MAX_TEMP_THI", "mean")).reset_index())
    fm = fm.merge(hotm, on=["FARM_ID", "CALENDAR_MONTH"], how="inner")
    fm = fm[fm.TOTAL_ANIMAL_DAYS >= 30]
    fm["rate1000"] = 1000 * fm.DEATH_COUNT / fm.TOTAL_ANIMAL_DAYS
    fm["hot_band"] = pd.cut(fm.hot_days, [-1, 0, 2, 5, 100],
                            labels=["0 hot days", "1-2", "3-5", "6+"])
    t3b = {}
    for sp in ("Sheep", "Cattle"):
        s = fm[fm.SPECIES == sp]
        if len(s) < 50:
            continue
        g = s.groupby("hot_band", observed=False).apply(
            lambda x: pd.Series({
                "farm_months": len(x),
                "deaths": int(x.DEATH_COUNT.sum()),
                "animal_days": int(x.TOTAL_ANIMAL_DAYS.sum()),
                "deaths_per_1000_ad": round(1000 * x.DEATH_COUNT.sum()
                                            / max(x.TOTAL_ANIMAL_DAYS.sum(), 1), 4)}),
            include_groups=False)
        t3b[sp] = g.to_dict("index")
        print(f"\n  {sp}, farm-months by count of THI>={THI_HOT} days:")
        print(g.to_string())
    res["T3_farm_month_by_hot_days"] = t3b

    # ---------------- T4: within farm-month --------------------------------------------------
    print("\nT4  within farm-month (conditional on the days that farm was stocked)...",
          flush=True)
    # per farm-month: observed death head on hot days vs expected under the farm-month's own
    # hot-day share, weighted by animal-days. Sum over strata -> an O/E ratio that no
    # between-farm composition can drive.
    ta["ad"] = ta["head"]
    strat = (ta[ta.ad > 0].groupby("fm")
             .apply(lambda x: pd.Series({"p_hot": np.average(x.hot, weights=x.ad),
                                         "p_hw3": np.average(x.hw3, weights=x.ad)}),
                    include_groups=False))
    dd = dj.groupby("fm").agg(head=("HEAD_COUNT", "sum"),
                              head_hot=("HEAD_COUNT", lambda s: 0.0),
                              ).drop(columns="head_hot")
    dd["head_hot"] = dj[dj.hot].groupby("fm").HEAD_COUNT.sum().reindex(dd.index).fillna(0)
    dd["head_hw3"] = dj[dj.hw3 == True].groupby("fm").HEAD_COUNT.sum().reindex(dd.index).fillna(0)
    j = dd.join(strat, how="inner")
    t4 = {}
    for cond in ("hot", "hw3"):
        obs = j[f"head_{cond}"].sum()
        expd = (j["head"] * j[f"p_{cond}"]).sum()
        n_str = int((j[f"p_{cond}"] > 0).sum())
        t4[cond] = {"strata_with_exposure": n_str,
                    "observed_head": round(float(obs), 1),
                    "expected_head": round(float(expd), 1),
                    "O/E": round(float(obs / expd), 3) if expd > 0 else None}
        # same on records rather than head, so one bulk record cannot drive it
        obs_r = int(dj[dj[cond] == True].fm.isin(j.index).sum())
        expd_r = (dj[dj.fm.isin(j.index)].groupby("fm").size() * j[f"p_{cond}"]).sum()
        t4[cond]["O/E_records"] = round(float(obs_r / expd_r), 3) if expd_r > 0 else None
    res["T4_within_farm_month"] = t4
    print(json.dumps(t4, indent=2))

    out = OUT / f"hotday_depletion_diagnosis_{TODAY}.json"
    out.write_text(json.dumps(res, indent=2, default=float))
    print(f"\n-> {out}")


if __name__ == "__main__":
    main()
