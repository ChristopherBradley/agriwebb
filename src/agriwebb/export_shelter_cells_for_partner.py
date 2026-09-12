#!/usr/bin/env python3
"""
The script the AgriWebb DB owner would run on their side, so that shelter x mortality can be
estimated on FAR more farms than our 37 without a single row of grower data leaving their control.

WHY THIS WORKS AT ALL -- the useful fact behind it
--------------------------------------------------
The pre-registered model is a negative-binomial RATE model:

    deaths ~ shade_class + farm + year + fourier(month) + log_area + log_stocking
             + offset(log(animal_days))

Every term in it is a GROUP LABEL or a group-level summary. A Poisson/NB likelihood over
paddock-months is IDENTICAL to the likelihood over the SUMS of deaths and animal-days within each
cell of (farm x month x shade_class x species x area band x stocking band). So the model can be
fitted exactly from aggregated cell counts -- the individual paddock-months are not needed.

That is a bigger deal than it sounds, because the usual objection to aggregate-only collaboration
("we lose the nuance") does not bite for THIS estimator. What is genuinely lost is the ability to
interrogate the nuances -- to notice a bulk record, a bookkeeping paddock, a mob that never moved --
which is exactly what our 37 beta farms are for. The intended division of labour:

    37 beta farms   -> understand the data, find the traps, fix the measurement, run the gates
    N partner farms -> the precision the 37 farms cannot provide

POWER, WHICH IS THE WHOLE POINT (src/agriwebb/power_vs_farm_count.py)
    30 farms (what we have)   power 0.37 at RR 0.8, 0.12 at RR 0.9
    90 farms                  power 0.80 at RR 0.8
    400 farms                 power 0.80 at RR 0.9
    1,440 (his MOB list)      power ~1.00 at RR 0.9, 0.73 even at 0.95
So the ask does not have to be "all of it". Roughly 100 farms already transforms the study.

WHAT WE NEED FROM THEM, IN TWO STEPS
------------------------------------
Step 1 (them -> us): paddock POLYGONS ONLY for the farms in scope -- geometry plus an opaque
    paddock id. No stock, no deaths, no dates, no names. We compute canopy from Global Canopy
    Height v2 (a global product; we already run it over ~9,300 paddocks) and send back a two-column
    table, paddock_id -> canopy_m2.
    If even polygons are too much, the fallback is a centroid plus area per paddock; canopy would
    then be a disc approximation and we would say so in the paper. Worse, but not fatal.

Step 2 (them, using THIS script): join our canopy table to their occupancy and death tables, derive
    the shade class per paddock-month, aggregate to cells, and return ONE CSV of counts. The script
    never writes a paddock id, a date, a farm name or an animal id into its output; farms appear as
    an opaque hashed key so that farm fixed effects still work.

DISCLOSURE CONTROL. Cells with fewer than MIN_CELL_PADDOCKS paddocks are suppressed and reported as
a suppressed-count total, so no cell can be traced back to a single grower.

    python3 export_shelter_cells_for_partner.py \
        --load-histories PADDOCK_LOAD_HISTORIES.csv \
        --deaths DEATH_RECORD_MOB.csv \
        --canopy canopy_by_paddock.csv \
        --paddocks paddock_attributes.csv \
        --out shelter_cells_for_anu.csv

Dependencies: pandas and numpy only. No geospatial libraries, no network access.
"""
import argparse
import hashlib
import json

import numpy as np
import pandas as pd

MIN_CELL_PADDOCKS = 3          # disclosure control
SHADE_THRESHOLDS = {"sheep": (0.4, 2.0), "cattle": (1.5, 3.0)}   # m2 canopy per head
AREA_BANDS = [0, 10, 50, 200, 1e9]
STOCK_BANDS = [0, 1, 5, 20, 1e9]                                  # head per hectare


def opaque(x, salt):
    """A stable, non-reversible key. Farm identity is needed for fixed effects; farm IDENTITY is
    not. The salt stays on their side, so even they can hand us the file without it being a
    re-identification vector for anyone else."""
    return hashlib.sha256((salt + str(x)).encode()).hexdigest()[:16]


def clean_spans(lh):
    """PADDOCK_LOAD_HISTORIES -> disjoint occupancy spans, using the conventions we validated on
    the beta cohort (see build_paddock_deaths.load_spans for the measurements behind each):
      - SELECT DISTINCT on the full key
      - null end_date coalesced from start_date + day_count
      - each stay's end trimmed to the next stay's start for the same livestock (a no-op on the
        pull we saw, kept because the next pull may differ)
      - the end day belongs to the stay UNLESS a following stay starts on it. NOT a strictly
        exclusive end: a stay ends when the animal leaves, and for an animal that left by dying
        that IS the death date. On our data a strictly exclusive end dropped 354 of 355 placeable
        individually-tracked deaths.
    """
    lh = lh.drop_duplicates().copy()
    for c in ("START_DATE", "END_DATE"):
        lh[c] = pd.to_datetime(lh[c].astype(str).str.slice(0, 19), errors="coerce")
    lh["S"] = lh["START_DATE"].dt.normalize()
    end = lh["END_DATE"].dt.normalize()
    lh["E"] = end.fillna(lh["S"] + pd.to_timedelta(lh["DAY_COUNT"], unit="D"))
    lh = lh.dropna(subset=["S", "E"])
    lh = lh.sort_values(["LIVESTOCK_ID", "S", "E"], kind="mergesort")
    nxt = lh.groupby("LIVESTOCK_ID", sort=False)["S"].shift(-1)
    lh["E"] = lh["E"].where(~(nxt.notna() & (nxt < lh["E"])), nxt)
    lh["end_closed"] = ~(nxt.notna() & (nxt == lh["E"]))
    lh["E_occ"] = lh["E"] + pd.to_timedelta(lh["end_closed"].astype(int), unit="D")
    return lh[(lh["E_occ"] > lh["S"]) & (lh["HEAD_COUNT"] > 0)]


def monthly_exposure(lh):
    """animal-days, occupied days and MEAN CONCURRENT HEAD per paddock-month.

    Concurrent head is reconstructed exactly (+HEAD at a stay's start, -HEAD at its end, cumulative
    sum, collapsed to constant-head segments) rather than read off individual stays. On our data
    73% of paddock-months hold more than one stay and 67% more than one mob, and the naive
    alternatives are biased in opposite directions -- summing stay-days over-counts concurrent
    mobs, taking the longest stay under-counts sequential ones by a median of 1.13x and 4x at the
    90th percentile. Either error lands straight in the shade class."""
    plus = lh[["PADDOCK_ID", "S", "HEAD_COUNT"]].rename(columns={"S": "t"})
    minus = lh[["PADDOCK_ID", "E_occ", "HEAD_COUNT"]].rename(columns={"E_occ": "t"})
    minus = minus.assign(HEAD_COUNT=-minus["HEAD_COUNT"])
    d = (pd.concat([plus, minus], ignore_index=True)
         .groupby(["PADDOCK_ID", "t"], as_index=False)["HEAD_COUNT"].sum()
         .sort_values(["PADDOCK_ID", "t"], kind="mergesort"))
    d["n_head"] = d.groupby("PADDOCK_ID", sort=False)["HEAD_COUNT"].cumsum().round(6)
    d["t_end"] = d.groupby("PADDOCK_ID", sort=False)["t"].shift(-1)
    seg = d.dropna(subset=["t_end"])
    seg = seg[seg["n_head"] > 0]

    rows = []
    for m in pd.period_range(seg["t"].min(), seg["t_end"].max(), freq="M"):
        ms, me = m.start_time, m.end_time.normalize() + pd.Timedelta(days=1)
        sub = seg[(seg.t < me) & (seg.t_end > ms)]
        if sub.empty:
            continue
        days = (np.minimum(sub.t_end.values, me.to_datetime64())
                - np.maximum(sub.t.values, ms.to_datetime64())
                ).astype("timedelta64[D]").astype(int)
        rows.append(pd.DataFrame({"PADDOCK_ID": sub.PADDOCK_ID.values, "month": str(m),
                                  "animal_days": sub.n_head.values * days,
                                  "occupied_days": days}))
    ex = (pd.concat(rows, ignore_index=True)
          .groupby(["PADDOCK_ID", "month"], as_index=False)
          .agg(animal_days=("animal_days", "sum"), occupied_days=("occupied_days", "sum")))
    ex["mean_head"] = ex.animal_days / ex.occupied_days.clip(lower=1)
    return ex


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--load-histories", required=True,
                    help="PADDOCK_LOAD_HISTORIES: FARM_ID, PADDOCK_ID, LIVESTOCK_ID, HEAD_COUNT, "
                         "START_DATE, END_DATE, DAY_COUNT")
    ap.add_argument("--deaths", required=True,
                    help="DEATH_RECORD_MOB: RECORD_ID, FARM_ID, ID_MOB, OBSERVATION_DATE, "
                         "HEAD_COUNT (+ FATE_DETAILS if available)")
    ap.add_argument("--canopy", required=True,
                    help="the two-column table we send back: PADDOCK_ID, canopy_m2")
    ap.add_argument("--paddocks", required=True,
                    help="paddock attributes: PADDOCK_ID, FARM_ID, area_ha, PASTURE_STATE, "
                         "TITLE (TITLE is used only to drop bookkeeping paddocks and is never "
                         "written out)")
    ap.add_argument("--species", default=None,
                    help="optional PADDOCK_ID -> species table; defaults to 'unknown', which uses "
                         "the sheep thresholds")
    ap.add_argument("--salt", default="agriwebb-shelter-2026",
                    help="hashing salt for farm ids; change it and keep it on your side")
    ap.add_argument("--out", default="shelter_cells_for_anu.csv")
    args = ap.parse_args()

    lh = clean_spans(pd.read_csv(args.load_histories))
    print(f"occupancy: {len(lh):,} cleaned stays, {lh.PADDOCK_ID.nunique():,} paddocks")
    ex = monthly_exposure(lh)
    print(f"exposure:  {len(ex):,} paddock-months")

    pad = pd.read_csv(args.paddocks)
    canopy = pd.read_csv(args.canopy)
    pad = pad.merge(canopy, on="PADDOCK_ID", how="left")

    # exclusions -- same rules as the beta pipeline, applied here so the cells are comparable
    title = pad.get("TITLE", pd.Series("", index=pad.index)).astype(str).str.lower()
    bookkeeping = title.str.contains(
        r"dead|death|pit|boneyard|sick|hospital|lost|stray|missing|holding", na=False)
    state = pad.get("PASTURE_STATE", pd.Series("", index=pad.index)).astype(str).str.lower()
    confined = state.str.contains("yard|pen|feedlot|laneway|lane way", na=False)
    pad["is_confined"] = confined
    pad["excluded"] = bookkeeping
    print(f"paddocks:  {len(pad):,} ({int(bookkeeping.sum()):,} bookkeeping-named excluded, "
          f"{int(confined.sum()):,} confined kept as the negative-control stratum)")

    if args.species:
        sp = pd.read_csv(args.species)[["PADDOCK_ID", "species"]]
        pad = pad.merge(sp, on="PADDOCK_ID", how="left")
    pad["species"] = pad.get("species", pd.Series(index=pad.index, dtype=object)).fillna("unknown")

    panel = ex.merge(pad, on="PADDOCK_ID", how="inner")
    panel = panel[~panel["excluded"]]

    # deaths -> paddock-month, via the same occupancy panel
    dth = pd.read_csv(args.deaths).drop_duplicates(subset=["RECORD_ID", "ID_MOB"])
    dth["D"] = pd.to_datetime(dth["OBSERVATION_DATE"], errors="coerce").dt.normalize()
    dth = dth.dropna(subset=["D"])
    L = lh[["LIVESTOCK_ID", "PADDOCK_ID", "S", "E", "end_closed"]]
    m = dth.merge(L, left_on="ID_MOB", right_on="LIVESTOCK_ID", how="inner")
    hit = m[(m.D >= m.S) & ((m.D < m.E) | (m.end_closed & (m.D == m.E)))]
    hit = hit.drop_duplicates(subset=["RECORD_ID", "ID_MOB"]).copy()
    hit["month"] = hit["D"].dt.to_period("M").astype(str)
    hit["HEAD_COUNT"] = hit["HEAD_COUNT"].fillna(1)
    print(f"deaths:    {len(dth):,} records, {len(hit):,} placed in a paddock "
          f"({len(hit) / max(len(dth), 1):.1%})")
    dpm = hit.groupby(["PADDOCK_ID", "month"], as_index=False).agg(
        deaths_head=("HEAD_COUNT", "sum"), death_records=("RECORD_ID", "nunique"))
    panel = panel.merge(dpm, on=["PADDOCK_ID", "month"], how="left")
    panel[["deaths_head", "death_records"]] = panel[["deaths_head", "death_records"]].fillna(0)

    # shade sufficiency, against the head actually present
    lo = panel["species"].map(lambda s: SHADE_THRESHOLDS.get(s, SHADE_THRESHOLDS["sheep"])[0])
    hi = panel["species"].map(lambda s: SHADE_THRESHOLDS.get(s, SHADE_THRESHOLDS["sheep"])[1])
    per_head = panel["canopy_m2"] / panel["mean_head"].clip(lower=1.0)
    panel["shade_class"] = np.where(per_head < lo, "none",
                                    np.where(per_head < hi, "limited", "ample"))
    panel.loc[panel["canopy_m2"].isna(), "shade_class"] = np.nan
    panel = panel.dropna(subset=["shade_class"])

    # cell structure: everything the model needs, nothing it does not
    panel["farm_key"] = panel["FARM_ID"].map(lambda x: opaque(x, args.salt))
    panel["area_band"] = pd.cut(panel["area_ha"], AREA_BANDS,
                                labels=["<10ha", "10-50", "50-200", ">200"])
    panel["stocking_band"] = pd.cut(panel["mean_head"] / panel["area_ha"].clip(lower=0.01),
                                    STOCK_BANDS, labels=["<1/ha", "1-5", "5-20", ">20"])
    keys = ["farm_key", "month", "shade_class", "species", "is_confined",
            "area_band", "stocking_band"]
    cells = panel.groupby(keys, observed=True, dropna=False).agg(
        n_paddocks=("PADDOCK_ID", "nunique"),
        animal_days=("animal_days", "sum"),
        deaths_head=("deaths_head", "sum"),
        death_records=("death_records", "sum"),
        mean_log_area=("area_ha", lambda x: float(np.log(x.clip(lower=0.01)).mean())),
    ).reset_index()

    small = cells["n_paddocks"] < MIN_CELL_PADDOCKS
    suppressed = {"cells": int(small.sum()),
                  "animal_days": float(cells.loc[small, "animal_days"].sum()),
                  "deaths_head": float(cells.loc[small, "deaths_head"].sum())}
    cells = cells[~small]

    cells.to_csv(args.out, index=False)
    summary = {
        "cells_returned": int(len(cells)),
        "farms": int(cells.farm_key.nunique()),
        "months": int(cells.month.nunique()),
        "animal_days": float(cells.animal_days.sum()),
        "deaths_head": float(cells.deaths_head.sum()),
        "death_records": float(cells.death_records.sum()),
        "suppressed_below_min_cell": suppressed,
        "min_cell_paddocks": MIN_CELL_PADDOCKS,
        "shade_thresholds_m2_per_head": SHADE_THRESHOLDS,
    }
    print("\n=== what leaves your side ===")
    print(json.dumps(summary, indent=2))
    print(f"\ncolumns written: {list(cells.columns)}")
    print("no paddock id, no animal id, no farm name, no date finer than a calendar month.")
    print(f"\n-> {args.out}")


if __name__ == "__main__":
    main()
