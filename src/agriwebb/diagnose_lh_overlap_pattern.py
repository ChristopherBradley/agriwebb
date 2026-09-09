#!/usr/bin/env python3
"""
Follow-up to diagnose_mob_paddock_disagreement.py: for the 1,173 mob-death disagreements where
PADDOCK_LOAD_HISTORIES itself has multiple overlapping candidate paddocks for the same ID_MOB on
the death date, characterise the OVERLAP PATTERN to distinguish two upstream hypotheses:

  (a) genuine partial-mob split -- the mob was divided and part of it moved to a different
      paddock, producing two concurrent, non-identical-HEAD_COUNT spans that legitimately overlap
      (this would be correct, meaningful AgriWebb data, just ambiguous for a "the mob is in ONE
      paddock" attribution model).
  (b) data-entry/correction artifact -- e.g. a farmer re-logs the mob's location without the
      system retroactively closing the prior span's END_DATE, producing two spans that look like
      near-duplicates of each other (same or very similar HEAD_COUNT, same start date) rather
      than a genuine concurrent split.

    conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
    python3 src/agriwebb/diagnose_lh_overlap_pattern.py
"""
from pathlib import Path

import pandas as pd

from build_paddock_deaths import latest, load_spans

OUT = Path("output/data-scoping")


def main():
    diag = pd.read_csv(OUT / "mob_disagreement_diagnosis.csv", parse_dates=["death_date"])
    ambiguous = diag[diag["lh_ambiguous"]].copy()
    print(f"{len(ambiguous)} ambiguous mob-disagreement records", flush=True)

    load_hist_path = latest("paddock_load_histories_*.csv")
    print("loading paddock_load_histories...", flush=True)
    spans = load_spans(load_hist_path)
    spans_mob = spans[spans["LIVESTOCK_TYPE"] == "mob"]
    spans_by_mob = {k: v for k, v in spans_mob.groupby("LIVESTOCK_ID")}

    rows = []
    examples = []
    for _, r in ambiguous.iterrows():
        L = spans_by_mob.get(r["ID_MOB"])
        if L is None:
            continue
        D = r["death_date"]
        m = L[(L["S"] <= D) & (D <= L["E"])].sort_values("PADDOCK_ID")
        if len(m) < 2:
            continue
        head_counts = m["HEAD_COUNT"].tolist()
        starts = m["S"].tolist()
        ends = m["E"].tolist()
        head_counts_equal = len(set(head_counts)) == 1
        starts_equal = len(set(starts)) == 1
        ends_equal = len(set(ends)) == 1
        exact_duplicate_window = starts_equal and ends_equal
        head_sum = sum(head_counts)

        rows.append({
            "RECORD_ID": r["RECORD_ID"], "ID_MOB": r["ID_MOB"], "death_date": D,
            "n_candidates": len(m), "head_counts": head_counts, "head_counts_equal": head_counts_equal,
            "starts_equal": starts_equal, "ends_equal": ends_equal,
            "exact_duplicate_window": exact_duplicate_window, "head_sum": head_sum,
        })
        if len(examples) < 15:
            examples.append(m[["PADDOCK_ID", "S", "E", "HEAD_COUNT"]].assign(RECORD_ID=r["RECORD_ID"]))

    pat = pd.DataFrame(rows)
    pat.to_csv(OUT / "mob_lh_overlap_pattern.csv", index=False)
    n = len(pat)
    print(f"\n=== overlap pattern for {n} ambiguous cases (>=2 candidates re-fetched) ===")
    print(f"head counts identical across all overlapping candidates: "
          f"{pat['head_counts_equal'].sum()} ({pat['head_counts_equal'].mean():.1%})")
    print(f"head counts DIFFER across candidates (consistent with partial-mob split): "
          f"{(~pat['head_counts_equal']).sum()} ({(~pat['head_counts_equal']).mean():.1%})")
    print(f"start dates identical across all candidates: "
          f"{pat['starts_equal'].sum()} ({pat['starts_equal'].mean():.1%})")
    print(f"end dates identical across all candidates: "
          f"{pat['ends_equal'].sum()} ({pat['ends_equal'].mean():.1%})")
    print(f"EXACT duplicate window (same start AND end, different paddock -- pure duplication, "
          f"not a split): {pat['exact_duplicate_window'].sum()} ({pat['exact_duplicate_window'].mean():.1%})")
    print(f"\nn_candidates distribution:")
    print(pat["n_candidates"].value_counts().sort_index())

    print("\n=== 15 example cases (raw overlapping spans) ===")
    for ex in examples:
        print(ex.to_string(index=False))
        print()


if __name__ == "__main__":
    main()
