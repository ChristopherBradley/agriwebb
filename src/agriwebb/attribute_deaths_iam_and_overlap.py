#!/usr/bin/env python3
"""
Extend attribute_deaths_to_paddocks_corrected.py: run IAM through the same geometry + year
filter as mob (that script only took mob that far), then cross-tab mob-attributed vs
iam-attributed paddocks against the full beta-cohort paddock inventory (paddocks.gpkg, 9,283
paddocks) and the 7,168-paddock occupancy-history universe.

    python3 attribute_deaths_iam_and_overlap.py
"""
from pathlib import Path

import geopandas as gpd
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


def per_paddock(hit, with_geom, id_col):
    hit = hit[hit["PADDOCK_ID"].isin(with_geom)].copy()
    yr = hit["OBSERVATION_DATE"].dt.year
    hit = hit[(yr >= YEAR_MIN) & (yr <= YEAR_MAX)]
    if "HEAD_COUNT" not in hit.columns:
        # DEATH_RECORD_IAM has no HEAD_COUNT -- one record IS one animal by definition.
        hit["HEAD_COUNT"] = 1
    return hit, (hit.groupby("PADDOCK_ID")
                    .agg(deaths_head=("HEAD_COUNT", "sum"),
                         death_records=("RECORD_ID", "nunique")))


def main():
    mob_raw = pd.read_csv(RAW / f"death_records_mob_{DATE}.csv", parse_dates=["OBSERVATION_DATE"])
    iam_raw = pd.read_csv(RAW / f"death_records_iam_{DATE}.csv", parse_dates=["OBSERVATION_DATE"])
    mob = mob_raw.drop_duplicates(subset=["RECORD_ID"])
    iam = iam_raw.drop_duplicates(subset=["RECORD_ID"])

    print("loading paddock_load_histories (2.66M rows)...", flush=True)
    spans = load_spans()

    beta = pd.read_csv(RAW / f"beta_records_{DATE}.csv")
    with_geom = set(beta["ENCRYPTED_PADDOCK_ID"].dropna())

    hit_mob_all = attribute(mob, spans, "ID_MOB", "mob")
    hit_iam_all = attribute(iam, spans, "ID_IAM", "iam")
    hit_mob, mob_pp = per_paddock(hit_mob_all, with_geom, "ID_MOB")
    hit_iam, iam_pp = per_paddock(hit_iam_all, with_geom, "ID_IAM")

    print(f"\nmob (geom+year filtered): {len(hit_mob)} records, {mob_pp.index.nunique()} paddocks, "
          f"{int(mob_pp['deaths_head'].sum())} head")
    print(f"iam (geom+year filtered): {len(hit_iam)} records, {iam_pp.index.nunique()} paddocks, "
          f"{int(iam_pp['deaths_head'].sum())} head")

    iam_pp.to_csv(DERIVED / f"deaths_per_paddock_iam_{DATE}_corrected_SENSITIVE.csv")

    # exposure universe: every paddock with any occupancy history, either livestock type
    ex = spans[spans["PADDOCK_ID"].isin(with_geom)].copy()
    ex_yr = ex["START_DATE"].dt.year
    ex = ex[(ex_yr >= YEAR_MIN) & (ex_yr <= YEAR_MAX)]
    occupancy_paddocks = set(ex["PADDOCK_ID"].unique())

    total_gpkg = gpd.read_file(RAW / "paddocks.gpkg", layer="PADDOCK_ID", ignore_geometry=True)
    total_all = len(total_gpkg)  # keyed on raw UUID PADDOCK_ID, not ENCRYPTED_PADDOCK_ID

    mob_set = set(mob_pp.index)
    iam_set = set(iam_pp.index)
    both = mob_set & iam_set
    mob_only = mob_set - iam_set
    iam_only = iam_set - mob_set
    union = mob_set | iam_set

    print("\n=== overlap (encrypted-paddock-id space, within the 7,168 occupancy universe) ===")
    print(f"paddocks with occupancy history: {len(occupancy_paddocks)}")
    print(f"total beta paddocks (paddocks.gpkg, raw UUID space): {total_all}")
    print(f"mob-attributed paddocks: {len(mob_set)}")
    print(f"iam-attributed paddocks: {len(iam_set)}")
    print(f"both mob AND iam: {len(both)}")
    print(f"mob only: {len(mob_only)}")
    print(f"iam only (iam has a death here, mob does not): {len(iam_only)}")
    print(f"union (mob or iam): {len(union)}")

    hit_iam.to_csv(DERIVED / f"deaths_attributed_iam_{DATE}_corrected_SENSITIVE.csv", index=False)

    import json
    summary = {
        "total_beta_paddocks_paddocks_gpkg": total_all,
        "paddocks_with_occupancy_history": len(occupancy_paddocks),
        "mob_attributed_paddocks": len(mob_set),
        "iam_attributed_paddocks": len(iam_set),
        "both_mob_and_iam": len(both),
        "mob_only": len(mob_only),
        "iam_only": len(iam_only),
        "union_mob_or_iam": len(union),
        "mob_records_geom_year_filtered": len(hit_mob),
        "iam_records_geom_year_filtered": len(hit_iam),
        "mob_head_total": int(mob_pp["deaths_head"].sum()),
        "iam_head_total": int(iam_pp["deaths_head"].sum()),
    }
    with open(DERIVED / f"mob_iam_overlap_{DATE}_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\nsummary -> {DERIVED / f'mob_iam_overlap_{DATE}_summary.json'}")


if __name__ == "__main__":
    main()
