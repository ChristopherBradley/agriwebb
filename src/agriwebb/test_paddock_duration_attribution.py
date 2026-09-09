#!/usr/bin/env python3
"""
Local-only (no Snowflake) test of whether LIVESTOCK_SOURCE.PADDOCK_DURATION_MOB improves on the
existing PADDOCK_LOAD_HISTORIES-based death-attribution rate (attribute_deaths_to_paddocks.py:
44% mob / 9.8% iam). See pull_paddock_duration.py for how paddock_duration_mob_2026-08-31.csv
was pulled.

STRUCTURAL DIFFERENCE FROM PADDOCK_LOAD_HISTORIES, discovered while diagnosing an initial 0% then
32% match rate: every PADDOCK_DURATION_MOB row has a populated (non-null) SOURCE_PADDOCK_EXIT_DATE
-- unlike PADDOCK_LOAD_HISTORIES, there is no explicit "still open / ongoing" row. This table only
logs completed moves, so a death after a mob's LAST recorded move has no window to fall into. Two
manually-inspected unmatched cases (both with a valid ID_MOB match but no window hit) confirmed
this: the death date fell strictly after the mob's last logged SOURCE_PADDOCK_EXIT_DATE in both.
Fix: treat the DESTINATION_LOCATION_ID of a mob's most recent row as an open-ended "still there"
location, same idea as attribute_deaths_to_paddocks.py's far-future sentinel for
PADDOCK_LOAD_HISTORIES's null END_DATE.

Run via PBS, not the login node -- a naive ID_MOB merge across the full un-pre-filtered duration
table got OOM-killed twice directly on the login node (which was independently at 138/250GB used
by other users at the time). Pre-filtering the duration table to only the ID_MOB values that
appear in deaths, before any merge, keeps this well within a modest PBS allocation regardless.

    qsub pbs_scripts/test_paddock_duration_attribution.pbs
"""
import pandas as pd

RAW = "/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb"


def main():
    deaths = pd.read_csv(f"{RAW}/death_records_mob_2026-08-26.csv", parse_dates=["OBSERVATION_DATE"])
    deaths["ID_MOB"] = deaths["ID_MOB"].str.upper()
    deaths["D"] = deaths["OBSERVATION_DATE"].dt.normalize()

    dur = pd.read_csv(f"{RAW}/paddock_duration_mob_2026-08-31.csv")
    dur["ID_MOB"] = dur["ID_MOB"].str.upper()
    # Pre-filter to only the mobs that actually appear in the death table, before any merge --
    # this is what made the naive version OOM on the login node.
    dur = dur[dur["ID_MOB"].isin(deaths["ID_MOB"])].copy()
    dur["SOURCE_PADDOCK_ENTRY_DATE"] = pd.to_datetime(dur["SOURCE_PADDOCK_ENTRY_DATE"], errors="coerce")
    dur["SOURCE_PADDOCK_EXIT_DATE"] = pd.to_datetime(dur["SOURCE_PADDOCK_EXIT_DATE"], errors="coerce")
    dur["S"] = dur["SOURCE_PADDOCK_ENTRY_DATE"].dt.normalize()
    dur["E"] = dur["SOURCE_PADDOCK_EXIT_DATE"].dt.normalize()

    print(f"deaths: {len(deaths):,} records, {deaths['ID_MOB'].nunique():,} unique ID_MOB")
    print(f"duration rows for those mobs: {len(dur):,}")

    # Case 1: death date falls within a logged [entry, exit] window at SOURCE_LOCATION_ID.
    in_window = dur.dropna(subset=["SOURCE_LOCATION_ID"])[["ID_MOB", "SOURCE_LOCATION_ID", "S", "E"]]
    m1 = deaths.merge(in_window, on="ID_MOB", how="left")
    hit1 = m1[(m1["D"] >= m1["S"]) & (m1["D"] <= m1["E"])].drop_duplicates(subset=["RECORD_ID"])
    hit1 = hit1.rename(columns={"SOURCE_LOCATION_ID": "PADDOCK_ID"})[["RECORD_ID", "PADDOCK_ID"]]

    # Case 2: death date is after the mob's last recorded exit -> still at DESTINATION_LOCATION_ID
    # (open-ended stay, no further move logged before the death).
    last_row = dur.sort_values("E").groupby("ID_MOB").tail(1)[["ID_MOB", "DESTINATION_LOCATION_ID", "E"]]
    m2 = deaths.merge(last_row, on="ID_MOB", how="left")
    hit2 = m2[m2["D"] > m2["E"]]
    hit2 = hit2[~hit2["RECORD_ID"].isin(hit1["RECORD_ID"])].drop_duplicates(subset=["RECORD_ID"])
    hit2 = hit2.rename(columns={"DESTINATION_LOCATION_ID": "PADDOCK_ID"})[["RECORD_ID", "PADDOCK_ID"]]

    hit = pd.concat([hit1, hit2])
    print(f"\nTotal mob death records: {len(deaths):,}")
    print(f"  case 1 (within a logged window):          {len(hit1):,} ({len(hit1) / len(deaths):.1%})")
    print(f"  case 2 (after last move, still there):    {len(hit2):,} ({len(hit2) / len(deaths):.1%})")
    print(f"  TOTAL attributed via PADDOCK_DURATION_MOB: {len(hit):,} ({len(hit) / len(deaths):.1%})")
    print(f"  unique paddocks covered: {hit['PADDOCK_ID'].nunique():,}")
    print("\nprevious baseline (PADDOCK_LOAD_HISTORIES occupancy join): 44%")

    out = "output/data-scoping/paddock_duration_mob_attribution_test.csv"
    hit.to_csv(out, index=False)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
