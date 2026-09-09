#!/usr/bin/env python3
"""
Root-cause investigation for the 1,383 mob death records where PADDOCK_LOAD_HISTORIES and
PADDOCK_DURATION independently name a different paddock for the same death (see
diagnose_source_disagreement.py for the discovery, build_paddock_deaths.py for where the
agreement/disagreement columns live in production). This script looks upstream of both tables to
characterise WHY they disagree, not just that they do.

For every disagreeing mob record, checks:
  - same_farm: do PADDOCK_ID_LH and PADDOCK_ID_DUR belong to the same FARM_ID at all (a
    cross-farm disagreement would point at an ID/farm-transfer bug, not a boundary timing issue)?
  - lh_ambiguous: did MULTIPLE overlapping PADDOCK_LOAD_HISTORIES spans for this ID_MOB match the
    death date, naming more than one distinct candidate paddock (a data-quality issue purely on
    the load-histories side, independent of PADDOCK_DURATION)?
  - lh_span_open: was the matched load-histories span still open-ended (no END_DATE logged) at
    the death date, i.e. AgriWebb's occupancy tracker had no record the mob ever left?
  - dur_path: did PADDOCK_DURATION's answer come from an explicit SOURCE_PADDOCK_ENTRY/EXIT_DATE
    window covering the death date, or from the "assume they're still at the last recorded
    DESTINATION_LOCATION_ID" fallback (PADDOCK_DURATION only logs completed moves)?
  - dur_days_since_last_move: for fallback cases, how long before the death was PADDOCK_DURATION's
    last logged move -- days, not just "stale vs current".
  - dur_knows_lh_paddock / lh_knows_dur_paddock: does the OTHER table have ANY record at all
    (any date) of this ID_MOB ever being linked to the paddock the FIRST table picked? If yes,
    it suggests a genuine reporting-lag between two systems tracking the same real move rather
    than two systems with no shared knowledge at all.

    conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
    python3 src/agriwebb/diagnose_mob_paddock_disagreement.py
"""
from pathlib import Path

import pandas as pd

from build_paddock_deaths import attribute_combined, latest, load_spans

RAW = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb")
OUT = Path("output/data-scoping")


def main():
    death_mob_path = latest("death_records_mob_*.csv")
    load_hist_path = latest("paddock_load_histories_*.csv")
    dur_mob_path = latest("paddock_duration_mob_*.csv")
    beta_path = latest("beta_records_*.csv")

    mob = pd.read_csv(death_mob_path, parse_dates=["OBSERVATION_DATE"]).drop_duplicates(subset=["RECORD_ID"])
    mob["D"] = mob["OBSERVATION_DATE"].dt.normalize()

    print("loading paddock_load_histories...", flush=True)
    spans = load_spans(load_hist_path)
    spans_mob = spans[spans["LIVESTOCK_TYPE"] == "mob"]

    print("loading paddock_duration_mob...", flush=True)
    dur = pd.read_csv(dur_mob_path)
    dur["ID_MOB"] = dur["ID_MOB"].str.upper()
    dur["S"] = pd.to_datetime(dur["SOURCE_PADDOCK_ENTRY_DATE"], errors="coerce").dt.normalize()
    dur["E"] = pd.to_datetime(dur["SOURCE_PADDOCK_EXIT_DATE"], errors="coerce").dt.normalize()

    beta = pd.read_csv(beta_path)
    enc_to_farm = (beta.dropna(subset=["ENCRYPTED_PADDOCK_ID"])
                       .drop_duplicates(subset=["ENCRYPTED_PADDOCK_ID"])
                       .set_index("ENCRYPTED_PADDOCK_ID")["FARM_ID"])

    print("re-running attribution to find disagreements...", flush=True)
    hit = attribute_combined(mob, spans, dur, "ID_MOB", "mob")
    disagree = hit[hit["agreement"] == "disagree"].copy()
    print(f"{len(disagree)} disagreeing mob records", flush=True)

    disagree = disagree.merge(mob[["RECORD_ID", "ID_MOB", "D", "FARM_ID"]], on="RECORD_ID", how="left",
                               suffixes=("", "_death"))

    print("indexing spans/duration by ID_MOB for fast lookup...", flush=True)
    spans_by_mob = {k: v for k, v in spans_mob.groupby("LIVESTOCK_ID")}
    dur_by_mob = {k: v for k, v in dur.groupby("ID_MOB")}
    empty_spans = spans_mob.iloc[0:0]
    empty_dur = dur.iloc[0:0]

    rows = []
    for _, r in disagree.iterrows():
        id_mob_native = r["ID_MOB"]  # matches spans' LIVESTOCK_ID as-pulled (native case)
        id_mob_upper = id_mob_native.upper()  # matches PADDOCK_DURATION's ID_MOB (always uppercase)
        D = r["D"]
        pid_lh = r["PADDOCK_ID_LH"]
        pid_dur = r["PADDOCK_ID_DUR"]

        # --- load-histories side: every span for this mob covering D ---
        L = spans_by_mob.get(id_mob_native, empty_spans)
        matches = L[(L["S"] <= D) & (D <= L["E"])]
        lh_candidates = sorted(matches["PADDOCK_ID"].unique())
        lh_ambiguous = len(lh_candidates) > 1
        chosen_span = matches.iloc[0] if len(matches) else None
        lh_span_open = bool(chosen_span is not None and chosen_span["E"] >= pd.Timestamp("2099-01-01"))
        lh_span_start = chosen_span["S"] if chosen_span is not None else pd.NaT

        # --- duration side: explicit window vs last-move fallback ---
        Ddur = dur_by_mob.get(id_mob_upper, empty_dur)
        in_window = Ddur.dropna(subset=["SOURCE_LOCATION_ID"])
        win_hit = in_window[(in_window["S"] <= D) & (D <= in_window["E"])]
        if len(win_hit):
            dur_path = "explicit_window"
            dur_days_since_last_move = 0
            dur_move_date = win_hit.iloc[0]["S"]
        else:
            dur_path = "fallback_last_location"
            last_row = Ddur.sort_values("E").tail(1)
            dur_move_date = last_row["E"].iloc[0] if len(last_row) else pd.NaT
            dur_days_since_last_move = (D - dur_move_date).days if pd.notna(dur_move_date) else None

        dur_knows_lh_paddock = bool(
            ((Ddur["SOURCE_LOCATION_ID"].str.lower() == pid_lh) |
             (Ddur["DESTINATION_LOCATION_ID"].str.lower() == pid_lh)).any())
        lh_knows_dur_paddock = bool((L["PADDOCK_ID"] == pid_dur).any())

        same_farm = enc_to_farm.get(pid_lh) is not None and enc_to_farm.get(pid_lh) == enc_to_farm.get(pid_dur)

        rows.append({
            "RECORD_ID": r["RECORD_ID"], "ID_MOB": id_mob_native, "death_date": D,
            "PADDOCK_ID_LH": pid_lh, "PADDOCK_ID_DUR": pid_dur,
            "same_farm": same_farm,
            "lh_n_candidates": len(lh_candidates), "lh_ambiguous": lh_ambiguous,
            "lh_span_open": lh_span_open, "lh_span_start": lh_span_start,
            "dur_path": dur_path, "dur_days_since_last_move": dur_days_since_last_move,
            "dur_move_date": dur_move_date,
            "dur_knows_lh_paddock": dur_knows_lh_paddock, "lh_knows_dur_paddock": lh_knows_dur_paddock,
        })

    diag = pd.DataFrame(rows)
    out_path = OUT / "mob_disagreement_diagnosis.csv"
    diag.to_csv(out_path, index=False)
    print(f"\n-> {out_path}")

    n = len(diag)
    print(f"\n=== {n} disagreeing mob death records ===")
    print(f"same farm: {diag['same_farm'].sum()} ({diag['same_farm'].mean():.1%})")
    print(f"different farm (LH paddock and DUR paddock on different FARM_ID): "
          f"{(~diag['same_farm']).sum()} ({(~diag['same_farm']).mean():.1%})")
    print()
    print(f"load-histories side ambiguous (>=2 distinct candidate paddocks overlap the death date): "
          f"{diag['lh_ambiguous'].sum()} ({diag['lh_ambiguous'].mean():.1%})")
    print(f"load-histories matched span was open-ended (no END_DATE logged): "
          f"{diag['lh_span_open'].sum()} ({diag['lh_span_open'].mean():.1%})")
    print()
    print(diag["dur_path"].value_counts())
    fb = diag[diag["dur_path"] == "fallback_last_location"]
    if len(fb):
        print(f"\nfallback cases: {len(fb)} ({len(fb)/n:.1%}); days since PADDOCK_DURATION's last "
              f"logged move for this mob, before the death:")
        print(fb["dur_days_since_last_move"].describe())
        print("bucketed:")
        bins = [-1, 0, 2, 7, 30, 90, 365, 100000]
        labels = ["same day", "1-2d", "3-7d", "8-30d", "31-90d", "91-365d", ">365d"]
        print(pd.cut(fb["dur_days_since_last_move"], bins=bins, labels=labels).value_counts().sort_index())
    print()
    print(f"PADDOCK_DURATION has SOME record (any date) of this mob at the load-histories paddock: "
          f"{diag['dur_knows_lh_paddock'].sum()} ({diag['dur_knows_lh_paddock'].mean():.1%})")
    print(f"PADDOCK_LOAD_HISTORIES has SOME record (any date) of this mob at the duration paddock: "
          f"{diag['lh_knows_dur_paddock'].sum()} ({diag['lh_knows_dur_paddock'].mean():.1%})")
    print(f"neither table has cross-knowledge of the other's paddock at all: "
          f"{(~diag['dur_knows_lh_paddock'] & ~diag['lh_knows_dur_paddock']).sum()} "
          f"({(~diag['dur_knows_lh_paddock'] & ~diag['lh_knows_dur_paddock']).mean():.1%})")


if __name__ == "__main__":
    main()
