#!/usr/bin/env python3
"""
Attribute AgriWebb death records to the paddock the stock were in when they died, and compute
the matching exposure denominator (animal-days per paddock). Output is the paddock-level table
the tree-cover comparison runs against.

See output/LIVESTOCK_DEATHS.md for what this data can and cannot support. Short version: use the
MOB stream (44 % attribute to a paddock, vs 9.8 % for IAM — individual animals are largely not
location-tracked in this cohort), and treat cause-of-death as mostly missing (71 % blank).

TWO TRAPS, BOTH ALREADY PAID FOR ONCE:

1. TIMEZONES. PADDOCK_LOAD_HISTORIES dates are TIMESTAMP_TZ in Australian local time; the death
   views are TIMESTAMP_NTZ (naive, already local). Parsing the load dates with utc=True shifts
   them back 10 h and silently costs a day of every span — attribution drops 44 % -> 37.5 %.
   The offset is STRIPPED here, never converted.

2. THE DEATH CLOSES THE OCCUPANCY SPAN. A death timestamp sits hours after its span's midnight
   end (for IAM, 703 of 710 fall after the last window, median 0 days). Comparison is therefore
   at DAY resolution. Timestamp resolution drops IAM attribution to 0.1 %.

Exposure is HEAD_COUNT * DAY_COUNT summed per paddock, so mortality can be expressed as a rate.
Without it the analysis is confounded by paddocks simply holding more stock for longer.

    python3 attribute_deaths_to_paddocks.py --date 2026-08-26 --year-min 2021
"""
import argparse
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
RAW = REPO / "data" / "raw" / "agriwebb"
DERIVED = REPO / "data" / "derived" / "agriwebb"

# Coverage grows steeply (275 paddocks in 2016 -> 4,918 in 2024); earlier years are a small,
# non-random slice of farms. Spans also run into 2027 (forward-planned moves) and must be clipped.
DEFAULT_YEAR_MIN = 2021
DEFAULT_YEAR_MAX = 2026


def load_spans(date):
    """Occupancy spans, with the timezone offset stripped rather than converted (trap 1)."""
    load = pd.read_csv(RAW / f"paddock_load_histories_{date}.csv")
    for c in ("START_DATE", "END_DATE"):
        load[c] = pd.to_datetime(load[c].str.slice(0, 19))
    load["S"] = load["START_DATE"].dt.normalize()
    # An open-ended span is still current; a far-future sentinel keeps it joinable.
    load["E"] = load["END_DATE"].dt.normalize().fillna(pd.Timestamp("2099-01-01"))
    return load


def attribute(deaths, spans, id_col, livestock_type):
    """One paddock per death record, matched at DAY resolution (trap 2)."""
    L = spans[spans["LIVESTOCK_TYPE"] == livestock_type][["LIVESTOCK_ID", "PADDOCK_ID", "S", "E"]]
    d = deaths.copy()
    d["D"] = d["OBSERVATION_DATE"].dt.normalize()
    m = d.merge(L, left_on=id_col, right_on="LIVESTOCK_ID", how="left")
    hit = m[(m["D"] >= m["S"]) & (m["D"] <= m["E"])]
    return hit.drop_duplicates(subset=["RECORD_ID"])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--date", default="2026-08-26", help="date stamp on the raw CSVs")
    p.add_argument("--year-min", type=int, default=DEFAULT_YEAR_MIN)
    p.add_argument("--year-max", type=int, default=DEFAULT_YEAR_MAX)
    args = p.parse_args()
    DERIVED.mkdir(parents=True, exist_ok=True)

    spans = load_spans(args.date)
    beta = pd.read_csv(RAW / f"beta_records_{args.date}.csv")
    with_geom = set(beta["ENCRYPTED_PADDOCK_ID"].dropna())

    mob = pd.read_csv(RAW / f"death_records_mob_{args.date}.csv", parse_dates=["OBSERVATION_DATE"])
    iam = pd.read_csv(RAW / f"death_records_iam_{args.date}.csv", parse_dates=["OBSERVATION_DATE"])

    hit_mob = attribute(mob, spans, "ID_MOB", "mob")
    hit_iam = attribute(iam, spans, "ID_IAM", "iam")
    for name, hit, total in (("mob", hit_mob, len(mob)), ("iam", hit_iam, len(iam))):
        print(f"{name}: attributed {len(hit)}/{total} ({len(hit)/total:.1%}), "
              f"{hit['PADDOCK_ID'].nunique()} paddocks")

    # Keep only paddocks whose boundary we actually have, and the well-covered year range.
    hit_mob = hit_mob[hit_mob["PADDOCK_ID"].isin(with_geom)]
    yr = hit_mob["OBSERVATION_DATE"].dt.year
    hit_mob = hit_mob[(yr >= args.year_min) & (yr <= args.year_max)]

    deaths_per_paddock = (hit_mob.groupby("PADDOCK_ID")
                          .agg(deaths_head=("HEAD_COUNT", "sum"),
                               death_records=("RECORD_ID", "nunique"),
                               farm_id=("FARM_ID", "first")))

    ex = spans[spans["PADDOCK_ID"].isin(with_geom)].copy()
    ex_yr = ex["START_DATE"].dt.year
    ex = ex[(ex_yr >= args.year_min) & (ex_yr <= args.year_max)]
    # DAY_COUNT can be negative on malformed spans; a negative exposure is not meaningful.
    ex["animal_days"] = ex["HEAD_COUNT"] * ex["DAY_COUNT"].clip(lower=0)
    exposure = ex.groupby("PADDOCK_ID").agg(animal_days=("animal_days", "sum"))

    out = exposure.join(deaths_per_paddock, how="left")
    out["deaths_head"] = out["deaths_head"].fillna(0).astype(int)
    out["death_records"] = out["death_records"].fillna(0).astype(int)
    # Paddocks that never held stock cannot have a mortality rate — leave NaN, do not call it 0.
    out["deaths_per_1000_animal_days"] = (
        out["deaths_head"] / out["animal_days"].where(out["animal_days"] > 0) * 1000)

    out_path = DERIVED / f"deaths_per_paddock_{args.date}_SENSITIVE.csv"
    out.to_csv(out_path)
    print(f"\n{len(out)} paddocks -> {out_path}")
    print(f"  with >=1 attributed death: {(out['deaths_head'] > 0).sum()}")
    print(f"  total animal-days: {int(out['animal_days'].sum()):,}")

    hit_mob.to_csv(DERIVED / f"deaths_attributed_mob_{args.date}_SENSITIVE.csv", index=False)


if __name__ == "__main__":
    main()
