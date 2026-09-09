#!/usr/bin/env python3
"""
Rebuild the same paddock-level breakdown as attribute_deaths_all_years.py, but using
PADDOCK_DURATION_MOB/_IAM as the occupancy/attribution source instead of PADDOCK_LOAD_HISTORIES
-- replicating compare_paddock_duration_vs_load_histories.py's / _iam.py's Method A join
(explicit SOURCE_LOCATION_ID window, plus a fallback to DESTINATION_LOCATION_ID after the mob's
last recorded move, since PADDOCK_DURATION only logs completed moves). Also computes the union
of both attribution sources (PADDOCK_LOAD_HISTORIES from attribute_deaths_all_years.py's saved
output + this script's PADDOCK_DURATION result), to check whether combining sources adds
coverage beyond either alone.

CASE TRAP: PADDOCK_DURATION's SOURCE_LOCATION_ID/DESTINATION_LOCATION_ID are UPPERCASE hex;
beta_records' ENCRYPTED_PADDOCK_ID (and PADDOCK_LOAD_HISTORIES' PADDOCK_ID) are lowercase hex.
compare_paddock_duration_vs_load_histories.py never hit this because it only compared RECORD_ID
sets, never joined the attributed paddock ID against beta_records/paddocks.gpkg. Lowercase before
any such join here.

    python3 attribute_deaths_paddock_duration.py
"""
from pathlib import Path

import geopandas as gpd
import pandas as pd

RAW = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb")
DERIVED = Path("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb")
DATE = "2026-08-26"


def duration_attribute(deaths, dur, id_col):
    """Replicates compare_paddock_duration_vs_load_histories.py's Method A exactly."""
    dur = dur.copy()
    dur[id_col] = dur[id_col].str.upper()
    dur["S"] = pd.to_datetime(dur["SOURCE_PADDOCK_ENTRY_DATE"], errors="coerce").dt.normalize()
    dur["E"] = pd.to_datetime(dur["SOURCE_PADDOCK_EXIT_DATE"], errors="coerce").dt.normalize()

    in_window = dur.dropna(subset=["SOURCE_LOCATION_ID"])[[id_col, "SOURCE_LOCATION_ID", "S", "E"]]
    m1 = deaths.merge(in_window, on=id_col, how="left")
    hit1 = m1[(m1["D"] >= m1["S"]) & (m1["D"] <= m1["E"])].drop_duplicates(subset=["RECORD_ID"])
    hit1 = hit1.rename(columns={"SOURCE_LOCATION_ID": "PADDOCK_ID_HEX"})

    last_row = dur.sort_values("E").groupby(id_col).tail(1)[[id_col, "DESTINATION_LOCATION_ID", "E"]]
    m2 = deaths.merge(last_row, on=id_col, how="left")
    hit2 = m2[m2["D"] > m2["E"]]
    hit2 = hit2[~hit2["RECORD_ID"].isin(hit1["RECORD_ID"])].drop_duplicates(subset=["RECORD_ID"])
    hit2 = hit2.rename(columns={"DESTINATION_LOCATION_ID": "PADDOCK_ID_HEX"})

    hit = pd.concat([hit1, hit2], ignore_index=True)
    hit["PADDOCK_ID"] = hit["PADDOCK_ID_HEX"].str.lower()  # case trap fix
    return hit


def per_paddock(hit):
    if "HEAD_COUNT" not in hit.columns:
        hit = hit.copy()
        hit["HEAD_COUNT"] = 1
    return (hit.groupby("PADDOCK_ID")
               .agg(deaths_head=("HEAD_COUNT", "sum"), death_records=("RECORD_ID", "nunique")))


def main():
    mob_raw = pd.read_csv(RAW / f"death_records_mob_{DATE}.csv", parse_dates=["OBSERVATION_DATE"])
    iam_raw = pd.read_csv(RAW / f"death_records_iam_{DATE}.csv", parse_dates=["OBSERVATION_DATE"])
    mob = mob_raw.drop_duplicates(subset=["RECORD_ID"])
    iam = iam_raw.drop_duplicates(subset=["RECORD_ID"])
    mob["ID_MOB"] = mob["ID_MOB"].str.upper()
    iam["ID_IAM"] = iam["ID_IAM"].str.upper()
    mob["D"] = mob["OBSERVATION_DATE"].dt.normalize()
    iam["D"] = iam["OBSERVATION_DATE"].dt.normalize()

    print("loading paddock_duration_mob...", flush=True)
    dur_mob = pd.read_csv(RAW / "paddock_duration_mob_2026-08-31.csv")
    print("loading paddock_duration_iam (976MB, 2.2M rows)...", flush=True)
    dur_iam = pd.read_csv(RAW / "paddock_duration_iam_2026-08-31.csv")

    hit_mob = duration_attribute(mob, dur_mob, "ID_MOB")
    hit_iam = duration_attribute(iam, dur_iam, "ID_IAM")
    print(f"\nmob via PADDOCK_DURATION_MOB: {len(hit_mob)}/{len(mob)} "
          f"({len(hit_mob)/len(mob):.1%}), {hit_mob['PADDOCK_ID'].nunique()} paddocks")
    print(f"iam via PADDOCK_DURATION_IAM: {len(hit_iam)}/{len(iam)} "
          f"({len(hit_iam)/len(iam):.1%}), {hit_iam['PADDOCK_ID'].nunique()} paddocks")

    mob_pp = per_paddock(hit_mob).rename(
        columns={"deaths_head": "deaths_head_mob", "death_records": "death_records_mob"})
    iam_pp = per_paddock(hit_iam).rename(
        columns={"deaths_head": "deaths_head_iam", "death_records": "death_records_iam"})

    # PADDOCK_DURATION's own occupancy universe: every distinct location ID appearing anywhere
    # in the table for these beta farms (source or destination), lowercased to match.
    dur_locations = set()
    for dur in (dur_mob, dur_iam):
        dur_locations |= set(dur["SOURCE_LOCATION_ID"].dropna().str.lower())
        dur_locations |= set(dur["DESTINATION_LOCATION_ID"].dropna().str.lower())
    print(f"\nPADDOCK_DURATION occupancy universe (union of source+dest locations): "
          f"{len(dur_locations)} distinct location IDs")

    total_gpkg = gpd.read_file(RAW / "paddocks.gpkg", layer="PADDOCK_ID", ignore_geometry=True)
    total_all = len(total_gpkg)
    beta = pd.read_csv(RAW / f"beta_records_{DATE}.csv")
    with_geom = set(beta["ENCRYPTED_PADDOCK_ID"].dropna())
    # how many of the duration-table locations are recognised paddock IDs at all
    dur_locations_known = dur_locations & with_geom
    print(f"  of which match a known ENCRYPTED_PADDOCK_ID: {len(dur_locations_known)}")

    mob_set = set(mob_pp.index)
    iam_set = set(iam_pp.index)
    both = mob_set & iam_set
    iam_only = iam_set - mob_set
    union_dur = mob_set | iam_set
    zero_dur = dur_locations_known - union_dur
    no_join_dur = total_all - len(dur_locations_known)

    print("\n=== PADDOCK_DURATION breakdown (all years, mob+iam combined) ===")
    print(f"total beta paddocks (paddocks.gpkg): {total_all}")
    print(f"never a location in PADDOCK_DURATION_MOB/_IAM: {no_join_dur}")
    print(f"PADDOCK_DURATION occupancy universe (known paddock IDs): {len(dur_locations_known)}")
    print(f"mob-attributed: {len(mob_set)}  head: {int(mob_pp['deaths_head_mob'].sum())}")
    print(f"iam-attributed: {len(iam_set)}  head: {int(iam_pp['deaths_head_iam'].sum())}")
    print(f"both: {len(both)}")
    print(f"iam only: {len(iam_only)}")
    print(f"union (mob or iam): {len(union_dur)}")
    print(f"zero (in universe, no death either stream): {len(zero_dur)}")
    print(f"check: {len(mob_set)} + {len(iam_only)} + {len(zero_dur)} + {no_join_dur} = "
          f"{len(mob_set) + len(iam_only) + len(zero_dur) + no_join_dur} (should be {total_all})")

    dur_pp = pd.DataFrame(index=sorted(union_dur))
    dur_pp = dur_pp.join(mob_pp).join(iam_pp)
    for c in ("deaths_head_mob", "death_records_mob", "deaths_head_iam", "death_records_iam"):
        dur_pp[c] = dur_pp[c].fillna(0).astype(int)
    dur_pp["deaths_head"] = dur_pp["deaths_head_mob"] + dur_pp["deaths_head_iam"]
    dur_pp["death_records"] = dur_pp["death_records_mob"] + dur_pp["death_records_iam"]
    dur_pp.to_csv(DERIVED / f"deaths_per_paddock_paddockduration_{DATE}_SENSITIVE.csv")

    # --- combine with the already-saved PADDOCK_LOAD_HISTORIES result ---
    lh_path = DERIVED / f"deaths_per_paddock_{DATE}_allyears_SENSITIVE.csv"
    lh = pd.read_csv(lh_path, index_col="PADDOCK_ID")
    lh_union = set(lh[lh["deaths_head"] > 0].index)

    both_sources = lh_union & union_dur
    lh_only = lh_union - union_dur
    dur_only = union_dur - lh_union
    grand_union = lh_union | union_dur

    grand_head = (lh.reindex(grand_union)["deaths_head"].fillna(0)
                  .add(dur_pp.reindex(grand_union)["deaths_head"].fillna(0), fill_value=0))
    # avoid double counting head where both sources hit the SAME death record -- approximate via
    # taking the max of the two sources' head per paddock as a lower bound on true unique head,
    # since we don't have a record-level cross-source id map here.
    grand_head_lowerbound = pd.concat(
        [lh.reindex(grand_union)["deaths_head"].fillna(0),
         dur_pp.reindex(grand_union)["deaths_head"].fillna(0)], axis=1).max(axis=1)

    print("\n=== PADDOCK_LOAD_HISTORIES vs PADDOCK_DURATION: paddock-level union ===")
    print(f"PADDOCK_LOAD_HISTORIES attributed (>=1 death, any stream): {len(lh_union)}")
    print(f"PADDOCK_DURATION attributed (>=1 death, any stream): {len(union_dur)}")
    print(f"both sources agree on paddock: {len(both_sources)}")
    print(f"load-histories only: {len(lh_only)}")
    print(f"paddock-duration only (NEW coverage): {len(dur_only)}")
    print(f"grand union: {len(grand_union)}")
    print(f"lift from combining vs load-histories alone: "
          f"{len(grand_union) - len(lh_union)} paddocks "
          f"(+{(len(grand_union)/len(lh_union) - 1):.1%})")


if __name__ == "__main__":
    main()
