#!/usr/bin/env python3
"""
Does LIVESTOCK_SOURCE.PADDOCK_DURATION_MOB (see pull_paddock_duration.py,
test_paddock_duration_attribution.py -- 45.0% alone, ~matching the existing 44.0% baseline) catch
a DIFFERENT subset of mob deaths than the existing PADDOCK_LOAD_HISTORIES occupancy join
(attribute_deaths_to_paddocks.py), or is it redundant? If complementary, the union beats either
method alone -- that's the real test of whether the DB owner's tip resolves this project's
paddock-attribution problem for the death/weight-gain outcome families.

Replicates attribute_deaths_to_paddocks.py's LIVESTOCK_ID + day-resolution window logic (including
its "far-future sentinel for a null/open END_DATE" fix) directly against
output/experiment/data/paddock_load_histories_beta.parquet, rather than fixing that script's stale
data/raw/agriwebb path (pre-restart convention, no longer present at repo root).

Run via PBS, not the login node -- even a bare parquet read got OOM-killed directly on the login
node this session (shared machine, heavily loaded by other users at the time; see
paddock_duration_attr PBS job for the same lesson on the ID_MOB merge).

    qsub pbs_scripts/compare_paddock_duration_vs_load_histories.pbs
"""
import pandas as pd

RAW = "/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb"
LOAD_HIST_PARQUET = "output/experiment/data/paddock_load_histories_beta.parquet"


def hexify_col(s):
    if s.map(lambda x: isinstance(x, (bytes, bytearray))).any():
        return s.apply(lambda x: x.hex().upper() if isinstance(x, (bytes, bytearray)) else x)
    return s.str.upper()


def main():
    deaths = pd.read_csv(f"{RAW}/death_records_mob_2026-08-26.csv", parse_dates=["OBSERVATION_DATE"])
    deaths["ID_MOB"] = deaths["ID_MOB"].str.upper()
    deaths["D"] = deaths["OBSERVATION_DATE"].dt.normalize()
    print(f"deaths: {len(deaths):,} records, {deaths['ID_MOB'].nunique():,} unique ID_MOB")

    # --- Method A: PADDOCK_DURATION_MOB (this session's new pull) ---
    dur = pd.read_csv(f"{RAW}/paddock_duration_mob_2026-08-31.csv")
    dur["ID_MOB"] = dur["ID_MOB"].str.upper()
    dur = dur[dur["ID_MOB"].isin(deaths["ID_MOB"])].copy()
    dur["S"] = pd.to_datetime(dur["SOURCE_PADDOCK_ENTRY_DATE"], errors="coerce").dt.normalize()
    dur["E"] = pd.to_datetime(dur["SOURCE_PADDOCK_EXIT_DATE"], errors="coerce").dt.normalize()

    in_window = dur.dropna(subset=["SOURCE_LOCATION_ID"])[["ID_MOB", "SOURCE_LOCATION_ID", "S", "E"]]
    mA1 = deaths.merge(in_window, on="ID_MOB", how="left")
    hitA1 = mA1[(mA1["D"] >= mA1["S"]) & (mA1["D"] <= mA1["E"])].drop_duplicates(subset=["RECORD_ID"])
    last_row = dur.sort_values("E").groupby("ID_MOB").tail(1)[["ID_MOB", "DESTINATION_LOCATION_ID", "E"]]
    mA2 = deaths.merge(last_row, on="ID_MOB", how="left")
    hitA2 = mA2[mA2["D"] > mA2["E"]]
    hitA2 = hitA2[~hitA2["RECORD_ID"].isin(hitA1["RECORD_ID"])].drop_duplicates(subset=["RECORD_ID"])
    hitA_ids = set(hitA1["RECORD_ID"]) | set(hitA2["RECORD_ID"])
    print(f"\nMethod A (PADDOCK_DURATION_MOB): {len(hitA_ids):,} ({len(hitA_ids) / len(deaths):.1%})")

    # --- Method B: existing PADDOCK_LOAD_HISTORIES occupancy join (attribute_deaths_to_paddocks.py) ---
    load = pd.read_parquet(LOAD_HIST_PARQUET, columns=["LIVESTOCK_ID", "PADDOCK_ID", "LIVESTOCK_TYPE",
                                                          "START_DATE", "END_DATE"])
    load = load[load["LIVESTOCK_TYPE"].str.lower() == "mob"].copy()
    load["ID_MOB"] = hexify_col(load["LIVESTOCK_ID"])
    load = load[load["ID_MOB"].isin(deaths["ID_MOB"])].copy()
    # trap 1 (attribute_deaths_to_paddocks.py): strip tz offset, don't convert -- utc=True shifts
    # local time back and silently drops a day off every span.
    for c in ("START_DATE", "END_DATE"):
        if pd.api.types.is_datetime64tz_dtype(load[c]):
            load[c] = load[c].dt.tz_localize(None)
    load["S"] = load["START_DATE"].dt.normalize()
    # trap (attribute_deaths_to_paddocks.py): an open-ended span (null END_DATE) is still current.
    load["E"] = load["END_DATE"].dt.normalize().fillna(pd.Timestamp("2099-01-01"))
    print(f"load-history rows for those mobs: {len(load):,}")

    mB = deaths.merge(load[["ID_MOB", "PADDOCK_ID", "S", "E"]], on="ID_MOB", how="left")
    hitB = mB[(mB["D"] >= mB["S"]) & (mB["D"] <= mB["E"])].drop_duplicates(subset=["RECORD_ID"])
    hitB_ids = set(hitB["RECORD_ID"])
    print(f"Method B (PADDOCK_LOAD_HISTORIES): {len(hitB_ids):,} ({len(hitB_ids) / len(deaths):.1%})")

    both = hitA_ids & hitB_ids
    a_only = hitA_ids - hitB_ids
    b_only = hitB_ids - hitA_ids
    union = hitA_ids | hitB_ids
    print(f"\nboth methods agree:  {len(both):,}")
    print(f"A only (new source):  {len(a_only):,}")
    print(f"B only (old source):  {len(b_only):,}")
    print(f"UNION (either):       {len(union):,} ({len(union) / len(deaths):.1%})")
    print(f"neither:              {len(deaths) - len(union):,} ({1 - len(union) / len(deaths):.1%})")


if __name__ == "__main__":
    main()
