#!/usr/bin/env python3
"""
Quantify how often PADDOCK_LOAD_HISTORIES and PADDOCK_DURATION would actually disagree about
which paddock a death happened in, if both were asked about every record (not just the fallback
subset build_paddock_deaths.py actually queries duration for). build_paddock_deaths.py's
attribute_combined() never lets this comparison happen in production -- load-histories wins by
precedence whenever it has any answer at all, so paddock-duration is only ever consulted for
records load-histories couldn't place. This script exists purely to check how much that
precedence choice actually matters: for the subset of records BOTH sources can place, how often
do they name a different paddock?

    conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
    python3 src/agriwebb/diagnose_source_disagreement.py
"""
from pathlib import Path

import pandas as pd

from build_paddock_deaths import (attribute_load_histories, attribute_paddock_duration, latest,
                                   load_spans)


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

    for name, deaths, dur, id_col, ltype in (
        ("mob", mob, dur_mob, "ID_MOB", "mob"),
        ("iam", iam, dur_iam, "ID_IAM", "iam"),
    ):
        hit_lh = attribute_load_histories(deaths, spans, id_col, ltype)[["RECORD_ID", "PADDOCK_ID"]]
        hit_lh = hit_lh.rename(columns={"PADDOCK_ID": "PADDOCK_ID_LH"})

        deaths_upper = deaths.copy()
        deaths_upper[id_col] = deaths_upper[id_col].str.upper()
        hit_dur = attribute_paddock_duration(deaths_upper, dur, id_col)[["RECORD_ID", "PADDOCK_ID"]]
        hit_dur = hit_dur.rename(columns={"PADDOCK_ID": "PADDOCK_ID_DUR"})

        both = hit_lh.merge(hit_dur, on="RECORD_ID", how="inner")
        agree = (both["PADDOCK_ID_LH"] == both["PADDOCK_ID_DUR"]).sum()
        disagree = len(both) - agree

        print(f"\n=== {name} ===")
        print(f"total death records: {len(deaths)}")
        print(f"attributed by load-histories: {len(hit_lh)}")
        print(f"attributed by paddock-duration (run independently on ALL records): {len(hit_dur)}")
        print(f"attributed by BOTH sources: {len(both)}")
        print(f"  agree on paddock: {agree} ({agree/len(both):.1%})" if len(both) else "  (n/a)")
        print(f"  DISAGREE on paddock: {disagree} ({disagree/len(both):.1%})" if len(both) else "  (n/a)")
        if disagree:
            mism = both[both["PADDOCK_ID_LH"] != both["PADDOCK_ID_DUR"]]
            out = Path("output/data-scoping") / f"source_disagreement_{name}.csv"
            mism.to_csv(out, index=False)
            print(f"  mismatched records -> {out}")


if __name__ == "__main__":
    main()
