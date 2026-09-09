#!/usr/bin/env python3
"""
Re-run attribute_deaths_to_paddocks.py's join, but starting from RECORD_ID-deduplicated
DEATH_RECORD_MOB / DEATH_RECORD_IAM inputs.

WHY THIS EXISTS: probe_death_dedup.py confirmed (2026-09-03) that both death views fan out into
exact-duplicate rows for the 114-beta-farm-scoped pull, not just the unscoped national one:
  mob: 32,976 raw rows -> 15,394 distinct RECORD_ID (2.14x)
  iam:  6,942 raw rows ->    758 distinct RECORD_ID (9.16x)
attribute_deaths_to_paddocks.py's own attribute() already deduplicates its OUTPUT on RECORD_ID
(so the numerator it reports was always correct), but the denominator it prints for the
attribution-rate percentage was len(mob)/len(iam) -- the raw, undeduplicated row count. Every
"44.0% mob / 9.8% iam" figure quoted in LIVESTOCK_DEATHS.md and downstream memory is therefore
built on an inflated denominator. This script dedupes the input up front so every number it
reports, including the printed rate, is correct on both sides of the fraction.

Everything else (timezone-strip trap, day-resolution join, exposure calc, year filter) is
identical to attribute_deaths_to_paddocks.py -- see that file's docstring for why each exists.

    python3 attribute_deaths_to_paddocks_corrected.py
"""
from pathlib import Path

import pandas as pd

RAW = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb")
DERIVED = Path("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb")
DATE = "2026-08-26"
YEAR_MIN, YEAR_MAX = 2021, 2026


def load_spans():
    load = pd.read_csv(
        RAW / f"paddock_load_histories_{DATE}.csv",
        dtype={
            "FARM_ID": "string", "PADDOCK_ID": "string", "LIVESTOCK_ID": "string",
            "LIVESTOCK_TYPE": "category", "HEAD_COUNT": "float64", "DAY_COUNT": "float64",
        },
    )
    for c in ("START_DATE", "END_DATE"):
        load[c] = pd.to_datetime(load[c].str.slice(0, 19))
    load["S"] = load["START_DATE"].dt.normalize()
    load["E"] = load["END_DATE"].dt.normalize().fillna(pd.Timestamp("2099-01-01"))
    return load


def attribute(deaths, spans, id_col, livestock_type):
    L = spans[spans["LIVESTOCK_TYPE"] == livestock_type][["LIVESTOCK_ID", "PADDOCK_ID", "S", "E"]]
    d = deaths.copy()
    d["D"] = d["OBSERVATION_DATE"].dt.normalize()
    m = d.merge(L, left_on=id_col, right_on="LIVESTOCK_ID", how="left")
    hit = m[(m["D"] >= m["S"]) & (m["D"] <= m["E"])]
    return hit.drop_duplicates(subset=["RECORD_ID"])


def main():
    DERIVED.mkdir(parents=True, exist_ok=True)

    mob_raw = pd.read_csv(RAW / f"death_records_mob_{DATE}.csv", parse_dates=["OBSERVATION_DATE"])
    iam_raw = pd.read_csv(RAW / f"death_records_iam_{DATE}.csv", parse_dates=["OBSERVATION_DATE"])
    mob = mob_raw.drop_duplicates(subset=["RECORD_ID"])
    iam = iam_raw.drop_duplicates(subset=["RECORD_ID"])
    print(f"mob: {len(mob_raw)} raw rows -> {len(mob)} distinct RECORD_ID "
          f"({len(mob_raw) / len(mob):.2f}x)")
    print(f"iam: {len(iam_raw)} raw rows -> {len(iam)} distinct RECORD_ID "
          f"({len(iam_raw) / len(iam):.2f}x)")

    print("\nloading paddock_load_histories (2.66M rows)...", flush=True)
    spans = load_spans()

    beta = pd.read_csv(RAW / f"beta_records_{DATE}.csv")
    with_geom = set(beta["ENCRYPTED_PADDOCK_ID"].dropna())

    hit_mob = attribute(mob, spans, "ID_MOB", "mob")
    hit_iam = attribute(iam, spans, "ID_IAM", "iam")
    print("\nCORRECTED attribution rate (deduplicated numerator AND denominator):")
    for name, hit, total in (("mob", hit_mob, len(mob)), ("iam", hit_iam, len(iam))):
        print(f"  {name}: attributed {len(hit)}/{total} ({len(hit) / total:.1%}), "
              f"{hit['PADDOCK_ID'].nunique()} paddocks")

    hit_mob = hit_mob[hit_mob["PADDOCK_ID"].isin(with_geom)]
    yr = hit_mob["OBSERVATION_DATE"].dt.year
    hit_mob = hit_mob[(yr >= YEAR_MIN) & (yr <= YEAR_MAX)]
    print(f"\nmob after geometry + year [{YEAR_MIN}-{YEAR_MAX}] filter: "
          f"{len(hit_mob)} records, {hit_mob['PADDOCK_ID'].nunique()} paddocks")

    deaths_per_paddock = (hit_mob.groupby("PADDOCK_ID")
                          .agg(deaths_head=("HEAD_COUNT", "sum"),
                               death_records=("RECORD_ID", "nunique"),
                               farm_id=("FARM_ID", "first")))

    ex = spans[spans["PADDOCK_ID"].isin(with_geom)].copy()
    ex_yr = ex["START_DATE"].dt.year
    ex = ex[(ex_yr >= YEAR_MIN) & (ex_yr <= YEAR_MAX)]
    ex["animal_days"] = ex["HEAD_COUNT"] * ex["DAY_COUNT"].clip(lower=0)
    exposure = ex.groupby("PADDOCK_ID").agg(animal_days=("animal_days", "sum"))

    out = exposure.join(deaths_per_paddock, how="left")
    out["deaths_head"] = out["deaths_head"].fillna(0).astype(int)
    out["death_records"] = out["death_records"].fillna(0).astype(int)
    out["deaths_per_1000_animal_days"] = (
        out["deaths_head"] / out["animal_days"].where(out["animal_days"] > 0) * 1000)

    out_path = DERIVED / f"deaths_per_paddock_{DATE}_corrected_SENSITIVE.csv"
    out.to_csv(out_path)
    print(f"\n{len(out)} paddocks -> {out_path}")
    print(f"  with >=1 attributed death: {(out['deaths_head'] > 0).sum()}")
    print(f"  total animal-days: {int(out['animal_days'].sum()):,}")

    hit_mob.to_csv(DERIVED / f"deaths_attributed_mob_{DATE}_corrected_SENSITIVE.csv", index=False)


if __name__ == "__main__":
    main()
