#!/usr/bin/env python3
"""
Test the DB owner's warning #3 -- "if they move cows to a particular paddock before euthanising,
in some farms this will be reflected as a paddock movement (polluting your data)".

If true, deaths should cluster in the days immediately AFTER a mob arrives in a paddock, and
disproportionately in paddocks whose names mark them as special-purpose (sick / lost / dead /
yards). Both are testable with data already local -- no Snowflake session.

Design:
  - `days_since_arrival` for each death = death date minus the mob's most recent
    PADDOCK_DURATION move date on or before that date.
  - The comparison is NOT "deaths within N days" in isolation, which would be meaningless without
    knowing how much occupancy time is itself near a move. The baseline is built from the
    occupancy spans themselves: across all mob-days of occupancy, what share falls within N days
    of an arrival? Deaths over-represented against that baseline is the signal.
  - Second test: conditional on a death following an arrival within 7 days, is the destination
    paddock more likely to be special-purpose than the cohort base rate?

Head counts use the (RECORD_ID, ID_MOB) pair key, not RECORD_ID alone -- see
output/DEATH_DATA_QUALITY_AUDIT.md for why the latter undercounts by 12.8%.

    qsub pbs_scripts/test_premortem_moves.pbs
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from audit_death_data_quality import TITLE_PATTERNS, classify  # noqa: E402
from build_paddock_deaths import latest  # noqa: E402

SCOPE = Path("output/data-scoping")
WINDOWS = (0, 1, 3, 7, 14, 30)
SPECIAL = ("death_disposal", "sick_hospital", "lost_stray")


def main():
    SCOPE.mkdir(parents=True, exist_ok=True)
    out = {}

    mob_path = latest("death_records_mob_*.csv")
    date = re.search(r"(\d{4}-\d{2}-\d{2})", mob_path.name).group(1)
    mob = pd.read_csv(mob_path, parse_dates=["OBSERVATION_DATE"]).drop_duplicates(
        ["RECORD_ID", "ID_MOB"])
    mob["D"] = mob["OBSERVATION_DATE"].dt.normalize()
    mob["ID_MOB_U"] = mob["ID_MOB"].str.upper()
    mob["HEAD_COUNT"] = mob["HEAD_COUNT"].fillna(1)
    print(f"mob death rows (pair-deduped): {len(mob):,}, {mob['HEAD_COUNT'].sum():,.0f} head",
          flush=True)

    dur = pd.read_csv(latest("paddock_duration_mob_*.csv"))
    dur["ID_MOB_U"] = dur["ID_MOB"].str.upper()
    dur["ENTRY"] = pd.to_datetime(dur["SOURCE_PADDOCK_ENTRY_DATE"], errors="coerce").dt.normalize()
    dur["EXIT"] = pd.to_datetime(dur["SOURCE_PADDOCK_EXIT_DATE"], errors="coerce").dt.normalize()
    dur = dur.dropna(subset=["ENTRY"])
    print(f"paddock_duration_mob rows: {len(dur):,}", flush=True)

    # --- deaths: days since the mob arrived in the paddock it was in when it died -------------
    # An "arrival" is an entry into a source paddock. merge_asof gives the most recent entry
    # on or before the death date for that mob.
    arr = (dur[["ID_MOB_U", "ENTRY", "SOURCE_LOCATION_ID"]]
           .dropna(subset=["SOURCE_LOCATION_ID"]).sort_values("ENTRY"))
    d = mob[["RECORD_ID", "ID_MOB_U", "D", "HEAD_COUNT"]].sort_values("D")
    j = pd.merge_asof(d, arr, left_on="D", right_on="ENTRY", by="ID_MOB_U", direction="backward")
    j["days_since_arrival"] = (j["D"] - j["ENTRY"]).dt.days
    matched = j.dropna(subset=["days_since_arrival"])
    print(f"deaths with a preceding arrival: {len(matched):,}/{len(j):,}", flush=True)

    # --- baseline: share of occupancy DAYS that fall within N days of an arrival -------------
    spans = dur.dropna(subset=["EXIT"]).copy()
    spans["length"] = (spans["EXIT"] - spans["ENTRY"]).dt.days.clip(lower=0) + 1
    spans = spans[spans["length"] > 0]
    total_days = float(spans["length"].sum())

    rows = []
    for w in WINDOWS:
        # occupancy days within w days of arrival, per span = min(length, w+1)
        base_days = float(np.minimum(spans["length"], w + 1).sum())
        share_deaths = float((matched["days_since_arrival"] <= w).mean())
        head_deaths = float(matched.loc[matched["days_since_arrival"] <= w, "HEAD_COUNT"].sum()
                            / matched["HEAD_COUNT"].sum())
        share_base = base_days / total_days
        rows.append({"window_days": w, "share_of_deaths": share_deaths,
                     "share_of_death_head": head_deaths, "share_of_occupancy_days": share_base,
                     "enrichment": share_deaths / share_base if share_base else None})
    enr = pd.DataFrame(rows)
    print("\n=== deaths near an arrival vs. occupancy-time baseline ===")
    print(enr.to_string(index=False))
    out["arrival_enrichment"] = enr.to_dict("records")

    # --- are post-arrival deaths landing in special-purpose paddocks? ------------------------
    beta = pd.read_csv(latest("beta_records_*.csv"))
    pads = (beta.dropna(subset=["ENCRYPTED_PADDOCK_ID"]).drop_duplicates("ENCRYPTED_PADDOCK_ID")
            [["ENCRYPTED_PADDOCK_ID", "TITLE"]])
    pads["title_class"] = classify([pads["TITLE"]], TITLE_PATTERNS)
    pads["PID"] = pads["ENCRYPTED_PADDOCK_ID"].str.upper()
    cls = dict(zip(pads["PID"], pads["title_class"]))

    matched = matched.copy()
    matched["title_class"] = matched["SOURCE_LOCATION_ID"].map(cls).fillna("unmatched")
    cohort_rate = float(pads["title_class"].isin(SPECIAL).mean())
    res = {}
    for w in (1, 7, 30):
        sub = matched[matched["days_since_arrival"] <= w]
        far = matched[matched["days_since_arrival"] > w]
        res[f"within_{w}d"] = {
            "deaths": int(len(sub)),
            "special_paddock_share": float(sub["title_class"].isin(SPECIAL).mean()),
            "comparison_deaths_beyond_window": float(far["title_class"].isin(SPECIAL).mean()),
        }
    res["cohort_base_rate_special_paddocks"] = cohort_rate
    print("\n=== special-purpose destination, by recency of arrival ===")
    print(json.dumps(res, indent=2))
    out["special_destination"] = res

    # --- do same-day-arrival deaths explain the cross-source disagreements? -----------------
    # The claim being checked: the ~9.7% of mob deaths where PADDOCK_LOAD_HISTORIES and
    # PADDOCK_DURATION name different paddocks are largely the same records as the same-day
    # arrivals above (both would follow from a move logged on the death date). Asserted in
    # DEATH_DATA_QUALITY_AUDIT.md -- verify rather than leave it as an inference.
    from build_paddock_deaths import attribute_combined, load_spans  # noqa: E402
    spans = load_spans(latest("paddock_load_histories_*.csv"))
    dur_raw = pd.read_csv(latest("paddock_duration_mob_*.csv"))
    hit = attribute_combined(mob.drop_duplicates("RECORD_ID"), spans, dur_raw, "ID_MOB", "mob")
    a = (hit[["RECORD_ID", "agreement"]]
         .merge(matched[["RECORD_ID", "days_since_arrival"]], on="RECORD_ID", how="inner"))
    a["same_day"] = a["days_since_arrival"] == 0
    both = a[a["agreement"].isin(["agree", "disagree"])]
    tab = pd.crosstab(both["same_day"], both["agreement"], normalize="index")
    counts = pd.crosstab(both["same_day"], both["agreement"])
    print("\n=== disagreement rate, same-day-arrival vs not (records both sources placed) ===")
    print(counts.to_string())
    print(tab.round(4).to_string())
    out["disagreement_vs_same_day_arrival"] = {
        "counts": counts.to_dict(),
        "disagree_rate_same_day": float(tab.loc[True, "disagree"]) if True in tab.index else None,
        "disagree_rate_other": float(tab.loc[False, "disagree"]) if False in tab.index else None,
    }

    out["provenance"] = {"death_pull": str(mob_path), "date": date,
                         "dedup_key": "(RECORD_ID, ID_MOB)"}
    p = SCOPE / f"premortem_moves_{date}.json"
    with open(p, "w") as f:
        json.dump(out, f, indent=2, default=float)
    print(f"\n-> {p}")


if __name__ == "__main__":
    main()
