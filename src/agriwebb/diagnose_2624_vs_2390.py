#!/usr/bin/env python3
"""
Break down exactly why the mob attribution step's pre-filter paddock count (2,624 -- every
paddock that gets >=1 attributed mob death, any year, with or without known geometry) shrinks to
the gpkg's 2,390 (geometry known AND death year in 2021-2026). User asked for detail on what
2,624 means; this pins down the two reasons paddocks fall out between the two counts.

    python3 diagnose_2624_vs_2390.py
"""
from pathlib import Path

import pandas as pd

RAW = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb")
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


def main():
    mob_raw = pd.read_csv(RAW / f"death_records_mob_{DATE}.csv", parse_dates=["OBSERVATION_DATE"])
    mob = mob_raw.drop_duplicates(subset=["RECORD_ID"])

    print("loading paddock_load_histories...", flush=True)
    spans = load_spans()
    L = spans[spans["LIVESTOCK_TYPE"] == "mob"][["LIVESTOCK_ID", "PADDOCK_ID", "S", "E"]]

    d = mob.copy()
    d["D"] = d["OBSERVATION_DATE"].dt.normalize()
    m = d.merge(L, left_on="ID_MOB", right_on="LIVESTOCK_ID", how="left")
    hit = m[(m["D"] >= m["S"]) & (m["D"] <= m["E"])].drop_duplicates(subset=["RECORD_ID"])

    beta = pd.read_csv(RAW / f"beta_records_{DATE}.csv")
    with_geom = set(beta["ENCRYPTED_PADDOCK_ID"].dropna())

    all_paddocks = set(hit["PADDOCK_ID"].unique())
    print(f"\npre-filter (any year, geometry or not): {len(hit)} records, "
          f"{len(all_paddocks)} paddocks")

    no_geom_paddocks = all_paddocks - with_geom
    has_geom_paddocks = all_paddocks & with_geom
    print(f"  of which lack any known geometry (not in beta_records WKT): "
          f"{len(no_geom_paddocks)} paddocks")
    print(f"  of which have known geometry: {len(has_geom_paddocks)} paddocks")

    hit_geom = hit[hit["PADDOCK_ID"].isin(with_geom)].copy()
    yr = hit_geom["OBSERVATION_DATE"].dt.year
    in_range = hit_geom[(yr >= YEAR_MIN) & (yr <= YEAR_MAX)]
    out_range_paddocks = set(hit_geom["PADDOCK_ID"]) - set(in_range["PADDOCK_ID"])
    print(f"  of the {len(has_geom_paddocks)} with geometry: "
          f"{set(in_range['PADDOCK_ID']).__len__()} have >=1 death in [{YEAR_MIN}-{YEAR_MAX}], "
          f"{len(out_range_paddocks)} have geometry but ALL their attributed deaths fall "
          f"outside {YEAR_MIN}-{YEAR_MAX}")

    print(f"\nfinal (geometry + year filter): {len(in_range)} records, "
          f"{in_range['PADDOCK_ID'].nunique()} paddocks")

    print(f"\ncheck: {len(no_geom_paddocks)} (no geom) + {len(out_range_paddocks)} (geom but "
          f"wrong year) + {in_range['PADDOCK_ID'].nunique()} (final) = "
          f"{len(no_geom_paddocks) + len(out_range_paddocks) + in_range['PADDOCK_ID'].nunique()} "
          f"(should equal pre-filter {len(all_paddocks)})")


if __name__ == "__main__":
    main()
