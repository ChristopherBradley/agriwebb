#!/usr/bin/env python3
"""
IAM counterpart to compare_paddock_duration_vs_load_histories.py, now that
paddock_duration_iam_2026-08-31.csv completed (2,227,880 rows, pulled via the copyq PBS queue --
see nci-pbs-not-login-node memory for why copyq, not normal, was needed for Snowflake access).

Existing baseline (attribute_deaths_to_paddocks.py docstring): iam attribution via
PADDOCK_LOAD_HISTORIES is only 9.8% -- individual animals are largely not location-tracked in this
cohort. This checks whether PADDOCK_DURATION_IAM does any better, and by how much the two methods
overlap.

Run via PBS, not the login node (local-only, no Snowflake -- see nci-pbs-not-login-node memory on
why even pure pandas work needs PBS on this shared login node).

    qsub pbs_scripts/compare_paddock_duration_vs_load_histories_iam.pbs
"""
import pandas as pd

RAW = "/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb"
LOAD_HIST_PARQUET = "output/experiment/data/paddock_load_histories_beta.parquet"


def hexify_col(s):
    if s.map(lambda x: isinstance(x, (bytes, bytearray))).any():
        return s.apply(lambda x: x.hex().upper() if isinstance(x, (bytes, bytearray)) else x)
    return s.str.upper()


def main():
    deaths = pd.read_csv(f"{RAW}/death_records_iam_2026-08-26.csv", parse_dates=["OBSERVATION_DATE"])
    deaths["ID_IAM"] = deaths["ID_IAM"].str.upper()
    deaths["D"] = deaths["OBSERVATION_DATE"].dt.normalize()
    print(f"deaths: {len(deaths):,} records, {deaths['ID_IAM'].nunique():,} unique ID_IAM")

    # --- Method A: PADDOCK_DURATION_IAM ---
    dur = pd.read_csv(f"{RAW}/paddock_duration_iam_2026-08-31.csv")
    dur["ID_IAM"] = dur["ID_IAM"].str.upper()
    dur = dur[dur["ID_IAM"].isin(deaths["ID_IAM"])].copy()
    dur["S"] = pd.to_datetime(dur["SOURCE_PADDOCK_ENTRY_DATE"], errors="coerce").dt.normalize()
    dur["E"] = pd.to_datetime(dur["SOURCE_PADDOCK_EXIT_DATE"], errors="coerce").dt.normalize()
    print(f"duration rows for those iam: {len(dur):,}")

    in_window = dur.dropna(subset=["SOURCE_LOCATION_ID"])[["ID_IAM", "SOURCE_LOCATION_ID", "S", "E"]]
    mA1 = deaths.merge(in_window, on="ID_IAM", how="left")
    hitA1 = mA1[(mA1["D"] >= mA1["S"]) & (mA1["D"] <= mA1["E"])].drop_duplicates(subset=["RECORD_ID"])
    last_row = dur.sort_values("E").groupby("ID_IAM").tail(1)[["ID_IAM", "DESTINATION_LOCATION_ID", "E"]]
    mA2 = deaths.merge(last_row, on="ID_IAM", how="left")
    hitA2 = mA2[mA2["D"] > mA2["E"]]
    hitA2 = hitA2[~hitA2["RECORD_ID"].isin(hitA1["RECORD_ID"])].drop_duplicates(subset=["RECORD_ID"])
    hitA_ids = set(hitA1["RECORD_ID"]) | set(hitA2["RECORD_ID"])
    print(f"\nMethod A (PADDOCK_DURATION_IAM): {len(hitA_ids):,} ({len(hitA_ids) / len(deaths):.1%})")
    print(f"  case 1 (within window): {len(hitA1):,}, case 2 (still at last dest): {len(hitA2):,}")

    # --- Method B: existing PADDOCK_LOAD_HISTORIES occupancy join ---
    load = pd.read_parquet(LOAD_HIST_PARQUET, columns=["LIVESTOCK_ID", "PADDOCK_ID", "LIVESTOCK_TYPE",
                                                          "START_DATE", "END_DATE"])
    load = load[load["LIVESTOCK_TYPE"].str.lower() == "iam"].copy()
    load["ID_IAM"] = hexify_col(load["LIVESTOCK_ID"])
    load = load[load["ID_IAM"].isin(deaths["ID_IAM"])].copy()
    for c in ("START_DATE", "END_DATE"):
        if pd.api.types.is_datetime64tz_dtype(load[c]):
            load[c] = load[c].dt.tz_localize(None)
    load["S"] = load["START_DATE"].dt.normalize()
    load["E"] = load["END_DATE"].dt.normalize().fillna(pd.Timestamp("2099-01-01"))
    print(f"load-history rows for those iam: {len(load):,}")

    mB = deaths.merge(load[["ID_IAM", "PADDOCK_ID", "S", "E"]], on="ID_IAM", how="left")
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
