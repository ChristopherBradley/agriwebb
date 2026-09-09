#!/usr/bin/env python3
"""
Does PADDOCK_DURATION have the same overlapping-window ambiguity problem PADDOCK_LOAD_HISTORIES
has (see diagnose_lh_overlap_pattern.py: 84.8% of mob disagreements trace to PADDOCK_LOAD_HISTORIES
itself having >=2 distinct candidate paddocks covering the death date)? Answers the open question
from the "should we switch to paddock-duration as primary" discussion by running the SAME
ambiguity check against PADDOCK_DURATION's explicit SOURCE_PADDOCK_ENTRY/EXIT_DATE windows,
on the full death-record set (not just the disagreement subset), so the two sources are compared
on equal footing.

Also checks a second, PADDOCK_DURATION-specific failure mode: the "last known location" fallback
(used when a death falls after a mob/animal's last recorded move) takes the single row with the
max SOURCE_PADDOCK_EXIT_DATE for that ID_MOB/ID_IAM -- if two rows are TIED for that max exit
date with different DESTINATION_LOCATION_ID, the choice between them is exactly as arbitrary as
load-histories' tie-break.

    conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
    python3 src/agriwebb/diagnose_dur_ambiguity.py
"""
from pathlib import Path

import pandas as pd

from build_paddock_deaths import latest, load_spans


def check_stream(deaths, spans, dur, id_col, livestock_type, name):
    L = spans[spans["LIVESTOCK_TYPE"] == livestock_type][["LIVESTOCK_ID", "PADDOCK_ID", "S", "E"]]
    m = deaths[["RECORD_ID", id_col, "D"]].merge(L, left_on=id_col, right_on="LIVESTOCK_ID", how="left")
    hit_lh = m[(m["D"] >= m["S"]) & (m["D"] <= m["E"])]
    lh_amb = hit_lh.groupby("RECORD_ID")["PADDOCK_ID"].nunique()
    lh_attributed = lh_amb.index
    print(f"\n=== {name}: load-histories explicit-window ambiguity ===")
    print(f"records with >=1 load-histories candidate: {len(lh_attributed)}")
    print(f"  of which >=2 DISTINCT candidate paddocks (ambiguous): "
          f"{(lh_amb > 1).sum()} ({(lh_amb > 1).mean():.1%})")

    deaths_upper = deaths.copy()
    deaths_upper[id_col] = deaths_upper[id_col].str.upper()
    dur = dur.copy()
    dur[id_col] = dur[id_col].str.upper()
    dur["S"] = pd.to_datetime(dur["SOURCE_PADDOCK_ENTRY_DATE"], errors="coerce").dt.normalize()
    dur["E"] = pd.to_datetime(dur["SOURCE_PADDOCK_EXIT_DATE"], errors="coerce").dt.normalize()
    in_window = dur.dropna(subset=["SOURCE_LOCATION_ID"])[[id_col, "SOURCE_LOCATION_ID", "S", "E"]]
    m2 = deaths_upper[["RECORD_ID", id_col, "D"]].merge(in_window, on=id_col, how="left")
    hit_dur = m2[(m2["D"] >= m2["S"]) & (m2["D"] <= m2["E"])]
    dur_amb = hit_dur.groupby("RECORD_ID")["SOURCE_LOCATION_ID"].nunique()
    print(f"\n=== {name}: paddock-duration explicit-window ambiguity ===")
    print(f"records with >=1 duration candidate (explicit window): {len(dur_amb)}")
    print(f"  of which >=2 DISTINCT candidate paddocks (ambiguous): "
          f"{(dur_amb > 1).sum()} ({(dur_amb > 1).mean():.1%})")

    # --- fallback tie-check: does this ID_MOB/ID_IAM's "last row" have a tie on max E? ---
    last_e = dur.groupby(id_col)["E"].transform("max")
    at_last = dur[dur["E"] == last_e]
    tie = at_last.groupby(id_col)["DESTINATION_LOCATION_ID"].nunique()
    n_ids = dur[id_col].nunique()
    print(f"\n=== {name}: fallback 'last known location' tie-check ===")
    print(f"distinct {id_col} values in duration table: {n_ids}")
    print(f"  of which have a TIE for max exit date with >=2 distinct DESTINATION_LOCATION_ID: "
          f"{(tie > 1).sum()} ({(tie > 1).mean():.2%})")

    return lh_amb, dur_amb


def main():
    death_mob_path = latest("death_records_mob_*.csv")
    death_iam_path = latest("death_records_iam_*.csv")
    load_hist_path = latest("paddock_load_histories_*.csv")
    dur_mob_path = latest("paddock_duration_mob_*.csv")
    dur_iam_path = latest("paddock_duration_iam_*.csv")

    mob = pd.read_csv(death_mob_path, parse_dates=["OBSERVATION_DATE"]).drop_duplicates(subset=["RECORD_ID"])
    iam = pd.read_csv(death_iam_path, parse_dates=["OBSERVATION_DATE"]).drop_duplicates(subset=["RECORD_ID"])
    mob["D"] = mob["OBSERVATION_DATE"].dt.normalize()
    iam["D"] = iam["OBSERVATION_DATE"].dt.normalize()

    print("loading paddock_load_histories...", flush=True)
    spans = load_spans(load_hist_path)
    print("loading paddock_duration_mob...", flush=True)
    dur_mob = pd.read_csv(dur_mob_path)
    print("loading paddock_duration_iam (large)...", flush=True)
    dur_iam = pd.read_csv(dur_iam_path)

    check_stream(mob, spans, dur_mob, "ID_MOB", "mob", "MOB")
    check_stream(iam, spans, dur_iam, "ID_IAM", "iam", "IAM")


if __name__ == "__main__":
    main()
