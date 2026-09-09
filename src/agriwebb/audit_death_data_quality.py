#!/usr/bin/env python3
"""
Test the AgriWebb DB owner's four warnings about paddock-level mortality data against this
project's own beta-farm cohort (2026-09-07 email, quoted in output/DEATH_DATA_QUALITY_AUDIT.md):

  1. paddock-level mortality needs a small subset of farms with good data;
  2. farms keep a "Sick"/"Death pit"/"Lost" paddock that collects dying animals;
  3. pre-euthanasia moves pollute paddock attribution (sometimes logged, sometimes not);
  4. many death records are not deaths at the recorded date -- "lost, last seen 2023",
     "removing from AgriWebb", monthly-attrition estimates.

His #4 refers to free-text FATE_REASON. In OUR cohort FATE_REASON is a controlled vocabulary
(illness/unknown/nodiagnosis/destroyed/injury/ration/wildanimal/transit) and the free text sits in
FATE_DETAILS instead, so both columns are scanned here.

Reuses build_paddock_deaths.py's attribution verbatim (same functions, not a reimplementation) so
the head/paddock totals here reconcile with deaths_summary_<date>.json.

    conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
    python3 src/agriwebb/audit_death_data_quality.py
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from build_paddock_deaths import DERIVED, attribute_combined, latest, load_spans  # noqa: E402

SCOPE = Path("output/data-scoping")
ARCHIVE = Path("output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data")

# Free-text classes. Applied to FATE_REASON + FATE_DETAILS jointly, first match wins in the order
# listed, so a record is counted once.
FATE_PATTERNS = [
    ("lost_missing", r"\b(lost|missing|not found|never found|cann?o?t find|can'?t find|"
                     r"unaccounted|disappear\w*|no sign|didn'?t find|never seen|last seen)\b"),
    ("admin_nondeath", r"(remov\w*\s+(from|off)\s+agriwebb|reconcil\w*|duplicat\w*|tag double|"
                       r"double.?up|data entry|stocktake|stock take|correction|admin\w*|"
                       r"error|clean.?up|transferred|wrong (tag|animal|mob))"),
    ("attrition_estimate", r"(attrition|estimat\w*|assumed|presum\w*|shrinkage|monthly loss|"
                           r"annual loss|% ?(loss|death)|averag\w*)"),
    ("ration_slaughter", r"(ration|slaughter\w*|killed for (meat|dogs)|home ?kill|butcher\w*|"
                         r"dog meat|shot for)"),
    ("euthanasia", r"(euth\w*|destroy\w*|put down|humane|\bpts\b|\bshot\b|knocked on the head)"),
    ("transit", r"(transit|truck|transport|in the float|on the way)"),
]

# Paddock-name classes, applied to TITLE. Same first-match-wins ordering.
TITLE_PATTERNS = [
    ("death_disposal", r"(death|dead|deceas\w*|carcass|bone ?yard|boneyard|pit\b|graveyard|"
                       r"cemetery|knacker|dump)"),
    ("sick_hospital", r"(sick|hospital|vet\b|quarantin\w*|isolat\w*|treatment|poddy|orphan|"
                      r"cull\w*|weak|nurse|recovery)"),
    ("lost_stray", r"(lost|stray|unknown|missing|no ?paddock|unallocated|holding)"),
    ("yards_infra", r"(\byard\b|\byards\b|laneway|\blane\b|\brace\b|crush|\bshed\b|\bpen\b|"
                    r"\bpens\b|feedlot|silo|\bcamp\b|homestead|house\b)"),
]

BULK_RECORD_HEAD = 20  # a single death record covering >=20 head: bulk/estimated, not an event


def classify(series_list, patterns):
    """First-match-wins classification over one or more lower-cased text columns."""
    text = None
    for s in series_list:
        s = s.fillna("").astype(str).str.lower()
        text = s if text is None else (text + " | " + s)
    out = pd.Series("other", index=text.index, dtype=object)
    unassigned = pd.Series(True, index=text.index)
    for name, pat in patterns:
        hit = unassigned & text.str.contains(pat, regex=True, na=False)
        out[hit] = name
        unassigned &= ~hit
    out[text.str.strip().str.replace("|", "", regex=False).str.strip() == ""] = "blank"
    return out


def head_of(df):
    return df["HEAD_COUNT"].fillna(1) if "HEAD_COUNT" in df.columns else pd.Series(1.0, index=df.index)


def main():
    SCOPE.mkdir(parents=True, exist_ok=True)
    out = {}

    mob_path, iam_path = latest("death_records_mob_*.csv"), latest("death_records_iam_*.csv")
    date = re.search(r"(\d{4}-\d{2}-\d{2})", mob_path.name).group(1)
    mob = pd.read_csv(mob_path, parse_dates=["OBSERVATION_DATE"]).drop_duplicates("RECORD_ID")
    iam = pd.read_csv(iam_path, parse_dates=["OBSERVATION_DATE"]).drop_duplicates("RECORD_ID")
    mob["D"] = mob["OBSERVATION_DATE"].dt.normalize()
    iam["D"] = iam["OBSERVATION_DATE"].dt.normalize()
    print(f"death records (deduped): mob {len(mob):,}  iam {len(iam):,}", flush=True)

    # ---- 1. record-level free-text audit (his warning #4) --------------------------------
    fate_rows = []
    for name, df in (("mob", mob), ("iam", iam)):
        cls = classify([df["FATE_REASON"], df["FATE_DETAILS"]], FATE_PATTERNS)
        h = head_of(df)
        g = pd.DataFrame({"fate_class": cls, "head": h}).groupby("fate_class").agg(
            records=("head", "size"), head=("head", "sum"))
        g["stream"] = name
        fate_rows.append(g.reset_index())
        df["fate_class"] = cls
    fate_audit = pd.concat(fate_rows, ignore_index=True)
    total_head = float(head_of(mob).sum() + len(iam))
    print("\n=== fate-text classes (records / head) ===")
    print(fate_audit.pivot(index="fate_class", columns="stream", values=["records", "head"]).fillna(0))
    out["fate_classes"] = fate_audit.to_dict("records")

    suspect = {"lost_missing", "admin_nondeath", "attrition_estimate", "ration_slaughter", "transit"}
    susp_head = float(fate_audit[fate_audit.fate_class.isin(suspect)]["head"].sum())
    out["suspect_nondeath"] = {
        "classes": sorted(suspect),
        "records": int(fate_audit[fate_audit.fate_class.isin(suspect)]["records"].sum()),
        "head": susp_head,
        "share_of_head": susp_head / total_head,
        "note": "upper bound on his warning #4 within THIS cohort; euthanasia excluded (a real death)",
    }
    out["blank_text"] = {
        "records": int(fate_audit[fate_audit.fate_class == "blank"]["records"].sum()),
        "head": float(fate_audit[fate_audit.fate_class == "blank"]["head"].sum()),
        "note": "no FATE_REASON and no FATE_DETAILS -- unclassifiable either way",
    }

    # bulk/estimated records: the "monthly attrition" signature, whatever the text says
    bulk = mob[head_of(mob) >= BULK_RECORD_HEAD]
    out["bulk_records"] = {
        "threshold_head": BULK_RECORD_HEAD,
        "records": int(len(bulk)),
        "head": float(head_of(bulk).sum()),
        "share_of_head": float(head_of(bulk).sum()) / total_head,
        "max_single_record_head": float(head_of(mob).max()),
        "head_count_method": mob["GROUP_FATE_HEAD_COUNT_METHOD"].value_counts(dropna=False)
                                .rename(index=str).to_dict(),
        "rate_method_head": float(head_of(mob[mob["GROUP_FATE_HEAD_COUNT_METHOD"] == "rate"]).sum()),
    }

    # ---- 2. attribute records to paddocks (same code path as the headline numbers) -------
    print("\nloading occupancy sources ...", flush=True)
    spans = load_spans(latest("paddock_load_histories_*.csv"))
    dur_mob = pd.read_csv(latest("paddock_duration_mob_*.csv"))
    dur_iam = pd.read_csv(latest("paddock_duration_iam_*.csv"))
    hit_mob = attribute_combined(mob, spans, dur_mob, "ID_MOB", "mob")
    hit_iam = attribute_combined(iam, spans, dur_iam, "ID_IAM", "iam")
    hit_mob = hit_mob.merge(mob[["RECORD_ID", "fate_class", "D"]], on="RECORD_ID", how="left")
    hit_iam = hit_iam.merge(iam[["RECORD_ID", "fate_class", "D"]], on="RECORD_ID", how="left")
    hit_iam["HEAD_COUNT"] = 1.0
    hit = pd.concat([hit_mob, hit_iam], ignore_index=True)
    hit["HEAD_COUNT"] = hit["HEAD_COUNT"].fillna(1.0)
    print(f"attributed: {len(hit):,} records, {hit['HEAD_COUNT'].sum():,.0f} head, "
          f"{hit['PADDOCK_ID'].nunique():,} paddocks", flush=True)

    # ---- 3. paddock-name / pasture-state audit (his warnings #2 and #3) ------------------
    beta = pd.read_csv(latest("beta_records_*.csv"))
    # FARM_ID is deliberately not carried over from beta_records: it is a plain UUID there but an
    # encrypted hex on the death records, and `hit` already has the latter. Two columns of the same
    # name would collide in the merge below.
    pads = (beta.dropna(subset=["ENCRYPTED_PADDOCK_ID"]).drop_duplicates("ENCRYPTED_PADDOCK_ID")
            [["ENCRYPTED_PADDOCK_ID", "TITLE", "PASTURE_STATE"]]
            .rename(columns={"ENCRYPTED_PADDOCK_ID": "PADDOCK_ID"}))
    pads["title_class"] = classify([pads["TITLE"]], TITLE_PATTERNS)
    CONFINED = {"Yard", "Feedlot", "Laneway", "Pen", "NonAgriculture", "Badland", "ErosionZone",
                "Erosion_zone"}
    pads["confined_state"] = pads["PASTURE_STATE"].isin(CONFINED)
    out["paddock_title_classes_all_beta"] = pads["title_class"].value_counts().to_dict()

    hitp = hit.merge(pads, on="PADDOCK_ID", how="left")
    hitp["title_class"] = hitp["title_class"].fillna("unmatched_paddock")
    by_title = hitp.groupby("title_class").agg(records=("RECORD_ID", "size"),
                                               head=("HEAD_COUNT", "sum"),
                                               paddocks=("PADDOCK_ID", "nunique"))
    by_title["share_of_attributed_head"] = by_title["head"] / hitp["HEAD_COUNT"].sum()
    print("\n=== attributed deaths by paddock-name class ===")
    print(by_title.sort_values("head", ascending=False))
    out["deaths_by_paddock_title_class"] = by_title.reset_index().to_dict("records")

    conf = hitp.groupby(hitp["confined_state"].fillna(False)).agg(
        records=("RECORD_ID", "size"), head=("HEAD_COUNT", "sum"),
        paddocks=("PADDOCK_ID", "nunique"))
    out["deaths_by_confined_pasture_state"] = {str(k): v for k, v in conf.to_dict("index").items()}

    # cross-tab: are the suspect-text records concentrated in the suspect paddocks?
    ct = pd.crosstab(hitp["title_class"], hitp["fate_class"].fillna("blank"),
                     values=hitp["HEAD_COUNT"], aggfunc="sum").fillna(0)
    out["head_crosstab_title_x_fate"] = ct.to_dict()

    # ---- 4. does any of this correlate with tree cover? (the confound question) ----------
    at_path = ARCHIVE / "analysis_table.parquet"
    if at_path.exists():
        at = pd.read_parquet(at_path, columns=["ENCRYPTED_PADDOCK_ID", "cover_pp10", "is_confined",
                                               "in_analysis", "deaths_head", "animal_days"])
        at = at.rename(columns={"ENCRYPTED_PADDOCK_ID": "PADDOCK_ID"})
        at["PADDOCK_ID"] = at["PADDOCK_ID"].str.lower()
        pads_cov = pads.merge(at, on="PADDOCK_ID", how="inner")
        assert len(pads_cov) > 1000, f"cover join collapsed to {len(pads_cov)} rows -- check ID case"
        cov = pads_cov.groupby("title_class").agg(paddocks=("PADDOCK_ID", "size"),
                                                  mean_cover_pp10=("cover_pp10", "mean"),
                                                  median_cover_pp10=("cover_pp10", "median"))
        print("\n=== tree cover by paddock-name class (archive analysis table) ===")
        print(cov)
        out["cover_by_paddock_title_class"] = cov.reset_index().to_dict("records")

        # the sharper question: mortality RATE in special-purpose paddocks vs. the rest
        pads_cov["deaths_per_1k_ad"] = (pads_cov["deaths_head"]
                                        / pads_cov["animal_days"].replace(0, pd.NA) * 1000)
        rate = pads_cov[pads_cov["in_analysis"]].groupby("title_class").agg(
            paddocks=("PADDOCK_ID", "size"), mean_rate=("deaths_per_1k_ad", "mean"),
            median_rate=("deaths_per_1k_ad", "median"), mean_cover=("cover_pp10", "mean"))
        print("\n=== mortality rate by paddock-name class (in_analysis subset) ===")
        print(rate)
        out["mortality_rate_by_title_class"] = rate.reset_index().to_dict("records")

    # ---- 5. farm-level concentration (his warning #1) ------------------------------------
    farm = hitp.groupby("FARM_ID").agg(records=("RECORD_ID", "size"), head=("HEAD_COUNT", "sum"),
                                       paddocks=("PADDOCK_ID", "nunique"))
    farm["suspect_head"] = (hitp[hitp["fate_class"].isin(suspect)].groupby("FARM_ID")["HEAD_COUNT"]
                            .sum().reindex(farm.index).fillna(0))
    farm["blank_head"] = (hitp[hitp["fate_class"] == "blank"].groupby("FARM_ID")["HEAD_COUNT"]
                          .sum().reindex(farm.index).fillna(0))
    farm["special_paddock_head"] = (
        hitp[hitp["title_class"].isin(["death_disposal", "sick_hospital", "lost_stray"])]
        .groupby("FARM_ID")["HEAD_COUNT"].sum().reindex(farm.index).fillna(0))
    farm["disagree_head"] = (hitp[hitp["agreement"] == "disagree"].groupby("FARM_ID")["HEAD_COUNT"]
                             .sum().reindex(farm.index).fillna(0))
    for c in ("suspect", "blank", "special_paddock", "disagree"):
        farm[f"{c}_share"] = farm[f"{c}_head"] / farm["head"]
    farm = farm.sort_values("head", ascending=False)

    out["farm_concentration"] = {
        "farms_with_any_attributed_death": int(len(farm)),
        "head_share_top_5_farms": float(farm["head"].head(5).sum() / farm["head"].sum()),
        "head_share_top_10_farms": float(farm["head"].head(10).sum() / farm["head"].sum()),
        "head_share_top_20_farms": float(farm["head"].head(20).sum() / farm["head"].sum()),
        "farms_ge_100_head": int((farm["head"] >= 100).sum()),
        "farms_ge_500_head": int((farm["head"] >= 500).sum()),
    }
    # a "good data" filter in the spirit of his qualifying-farms views, defined from what we have
    clean = farm[(farm["head"] >= 100) & (farm["suspect_share"] < 0.05)
                 & (farm["special_paddock_head"] == 0) & (farm["disagree_share"] < 0.10)]
    out["candidate_clean_farms"] = {
        "criteria": ">=100 attributed head, <5% suspect-text head, no deaths in special-purpose "
                    "paddocks, <10% cross-source-disagreement head",
        "farms": int(len(clean)),
        "head": float(clean["head"].sum()),
        "share_of_all_attributed_head": float(clean["head"].sum() / farm["head"].sum()),
        "paddocks": int(hitp[hitp["FARM_ID"].isin(clean.index)]["PADDOCK_ID"].nunique()),
    }
    print("\n=== farm concentration ===")
    print(json.dumps(out["farm_concentration"], indent=2))
    print(json.dumps(out["candidate_clean_farms"], indent=2))

    # ---- outputs -------------------------------------------------------------------------
    out["provenance"] = {"death_pull_date": date, "mob_path": str(mob_path), "iam_path": str(iam_path)}
    json_out = SCOPE / f"death_data_quality_audit_{date}.json"
    with open(json_out, "w") as f:
        json.dump(out, f, indent=2, default=float)
    print(f"\n-> {json_out}")

    DERIVED.mkdir(parents=True, exist_ok=True)
    farm.to_csv(DERIVED / f"death_quality_by_farm_{date}_SENSITIVE.csv")
    pad_out = (hitp.groupby(["PADDOCK_ID", "TITLE", "title_class", "PASTURE_STATE"], dropna=False)
               .agg(records=("RECORD_ID", "size"), head=("HEAD_COUNT", "sum")).reset_index())
    pad_out.to_csv(DERIVED / f"death_quality_by_paddock_{date}_SENSITIVE.csv", index=False)
    print(f"-> {DERIVED}/death_quality_by_farm_{date}_SENSITIVE.csv")
    print(f"-> {DERIVED}/death_quality_by_paddock_{date}_SENSITIVE.csv")


if __name__ == "__main__":
    main()
