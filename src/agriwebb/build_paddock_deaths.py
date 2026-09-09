#!/usr/bin/env python3
"""
Single source of truth for "how many of the 9,283 beta paddocks have a documented death".
Consolidates what used to be three separate scripts (attribute_deaths_all_years.py,
attribute_deaths_paddock_duration.py, attribute_deaths_iam_and_overlap.py) into one pipeline,
re-runnable on demand as new raw pulls land -- it auto-picks the newest dated CSV for each input
rather than hard-coding a date, so re-running after a fresh Snowflake pull (see
pull_paddock_duration.py / pull_paddock_duration_iam.py and the death/load-history/beta_records
pulls) just works.

Combines all four tables the AgriWebb DB owner pointed at for this outcome:
  - DEATH_RECORD_MOB / DEATH_RECORD_IAM (the deaths themselves; both fan out into exact-duplicate
    rows in Snowflake's own views -- always dedup on RECORD_ID first, see
    agriwebb-death-attribution-dedup-bug memory)
  - PADDOCK_LOAD_HISTORIES (primary occupancy source -- LIVESTOCK_ID + span join)
  - PADDOCK_DURATION_MOB / _IAM (secondary occupancy source -- ID_MOB/ID_IAM + move-log join;
    catches some deaths load-histories misses, mostly on the mob side)

KEYING (corrected 2026-09-07 -- see output/DEATH_DATA_QUALITY_AUDIT.md). The unit of attribution
is the (RECORD_ID, ID_MOB) / (RECORD_ID, ID_IAM) pair, NOT RECORD_ID alone, exposed as `EVENT_ID`.
The old RECORD_ID-only dedup assumed the views fan out into exact duplicates. They do not:
  - 424 mob RECORD_IDs span 2+ different ID_MOBs carrying DIFFERENT head counts. Keeping one
    arbitrary row undercounted mob head by 13,528 (91,854 -> 105,382, a 12.8% undercount).
  - All 6,978 IAM rows are distinct on (RECORD_ID, ID_IAM) -- they are one row per ANIMAL, not
    duplicates. 780 RECORD_IDs cover 6,944 animals.
Within a (RECORD_ID, ID_MOB) pair the head count is always unique (0 of 16,551 pairs vary), so the
pair is the correct key. Keying by pair also improves attribution: a multi-mob death record used
to be placed via one arbitrary mob's occupancy; now each mob's head goes to that mob's own paddock.

EXCLUSIONS. Correcting the key alone would import thousands of fake deaths, because the largest
IAM records are administrative bulk loads (a 516-animal "Historic Culls cleanup"; six ~500-animal
records timestamped within 90 minutes on New Year's Day). So the key fix ships WITH exclusion
flags, all recorded as columns rather than silently dropped, and rolled up into `_clean` totals:
  - excl_bulk_iam       -- IAM records covering >= BULK_IAM_ANIMALS distinct animals. Not applied
                           to mob, where a large HEAD_COUNT is often a genuine event (e.g. a
                           bushfire killing 480 head across 13 mobs).
  - excl_text           -- not-really-a-death free text. Uses the DB owner's own hand-curated
                           SUSTAINABILITY.FLAGGED_FATE_DETAILS lookup where it has an opinion
                           (authoritative, but only reaches ~28% of our text-bearing records),
                           falling back to this project's regex where it does not.
  - excl_nongrazing     -- his PASTURE_STATE_RAW -> PASTURE_STATE_GROUP mapping, keeping only
                           'grazing'.
  - excl_bookkeeping    -- paddocks whose TITLE marks them as ledger entries rather than places
                           ("Missing/Returned Stock", "1 Missing", "B Dead Box"). Needed IN
                           ADDITION to the above: those paddocks are labelled PASTURE_STATE
                           'Grazing' and pass his filter untouched, as does a paddock named
                           "Dead pit" (PASTURE_STATE 'NonAgriculture', which he maps to grazing).
  - excl_same_day_move  -- death recorded on the day the mob/animal ARRIVED in the paddock. 18% of
                           deaths (20.6% of head) vs 5.1% of occupancy time, and these disagree
                           between the two occupancy sources 40.8% of the time vs 4.3% otherwise
                           -- they are 68% of all cross-source disagreement. Their paddock is a
                           coin-flip between origin and destination.
  - excl_move_le1/_le7  -- the same idea at 1- and 7-day thresholds. `days_since_arrival` is
                           measured from the start of the RUN of unbroken occupancy of the counted
                           paddock (add_runs), not from the PLH row, so a mid-stay head-count
                           correction does not read as a fresh arrival.

PRE-DEATH MOVE ARMS (2026-09-09, design notes 8.4). Three pre-registered treatments of deaths
recorded soon after a move ship as separate per-paddock columns, so downstream analysis switches
arm without re-running attribution:
    deaths_head_arm1   PRIMARY -- base exclusions + drop deaths <=1 day after arrival
    deaths_head_arm7   base exclusions + drop deaths <=7 days after arrival
    deaths_head_arm7r  base exclusions + REASSIGN <=7-day deaths to the origin paddock (what the
                       DB owner actually does; deaths with no known origin stay put)
The estimate should not depend on which arm is used; if it does, that is the finding.

SPAN RULE (2026-09-09). PADDOCK_LOAD_HISTORIES is now cleaned with the DB owner's own conventions
(--span-rule trim, the default): DISTINCT, null end coalesced from DAY_COUNT, each stay's end
trimmed to the next stay's start for the same livestock, zero-duration dropped, end EXCLUSIVE.
This project diagnosed overlapping PLH rows as 84.8% of cross-source attribution disagreement
(LIVESTOCK_DEATHS_ATTRIBUTION.md) but never fixed it. --span-rule legacy reproduces the old
inclusive-end behaviour for comparison.
  - qualifying_farm     -- the DB owner's MOB_MORTALITY_STUDY_QUALIFYING_FARMS allow-list (37 of
                           our 114 beta farms, carrying 87.2% of attributed head). A flag, not a
                           filter, so it can be pre-registered explicitly by downstream analysis.

Attribution policy: both sources are run INDEPENDENTLY on every death record (not just as a
fallback), so each record gets a PADDOCK_LOAD_HISTORIES answer and a PADDOCK_DURATION answer
whenever either has one. The paddock a death is COUNTED at still follows precedence --
PADDOCK_LOAD_HISTORIES wins whenever it has an answer, PADDOCK_DURATION only decides the count
for a record load-histories couldn't place at all -- so the headline totals (deaths_head,
death_records) are unchanged from a pure-fallback design and each record still lands at exactly
one paddock (no double-counted head). What's new is that the *disagreement* between the two
answers, when both exist, is preserved as data rather than silently discarded: see `agreement`
below. (2026-09-04: quantified for the first time -- of the ~14,300/200 mob/iam records both
sources can place, they name a DIFFERENT paddock 9.7%/8.5% of the time. See
diagnose_source_disagreement.py, which this folds in.)

Per-record `agreement`:
  - "agree"          -- both sources answered, same paddock.
  - "disagree"        -- both sources answered, different paddocks (the counted paddock is
    load-histories' pick, by precedence; paddock-duration's alternative is recorded but not
    counted there).
  - "single_source"  -- only one source had any answer at all for this animal/date.

Outputs (all under DERIVED, gitignored via *_SENSITIVE):
  - paddocks_deaths_<date>_SENSITIVE.gpkg   -- ALL 9,283 paddocks, one polygon layer, sourced
    directly from paddocks.gpkg's own PADDOCK_ID layer (100% geometry coverage, unlike the old
    gpkgs which only covered the ~7,200-paddock occupancy universe and dropped the rest).
    Carries `death_source` (which table(s)' answers are actually counted here: "load_histories" /
    "paddock_duration" / "both") and `deaths_head_agree`/`_disagree`/`_single_source` (and
    matching `death_records_*`) so a paddock can be filtered to only the records both sources
    agree on -- deaths_head = deaths_head_agree + deaths_head_disagree + deaths_head_single_source.
  - deaths_per_paddock_<date>_SENSITIVE.csv -- same attribute table without geometry.
  - deaths_summary_<date>.json               -- aggregate counts only (not sensitive; safe to
    quote directly, e.g. in an email).

    conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
    python3 src/agriwebb/build_paddock_deaths.py [--limit N]
"""
import argparse
import json
import re
from pathlib import Path

import geopandas as gpd
import pandas as pd

RAW = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb")
DERIVED = Path("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb")
SUSTAIN = RAW / "sustainability"  # the DB owner's own views, pulled 2026-09-07

BULK_IAM_ANIMALS = 20  # IAM records covering >= this many animals are administrative bulk loads
BOOKKEEPING_CLASSES = ("death_disposal", "sick_hospital", "lost_stray")


def latest(pattern):
    """Newest file matching a glob pattern in RAW, by the date stamp in its filename."""
    matches = sorted(RAW.glob(pattern))
    if not matches:
        raise FileNotFoundError(f"no file matching {pattern!r} in {RAW}")

    def datekey(p):
        m = re.search(r"(\d{4}-\d{2}-\d{2})", p.name)
        return m.group(1) if m else ""

    return sorted(matches, key=datekey)[-1]


def load_spans(path, span_rule="trim"):
    """PADDOCK_LOAD_HISTORIES occupancy spans. Offset stripped, not converted -- the dates are
    TIMESTAMP_TZ in local time already; parsing with utc=True silently costs a day of every span
    (see attribute_deaths_to_paddocks.py's docstring).

    span_rule="trim" (default, 2026-09-09) adopts the AgriWebb DB owner's IAM-study cleaning
    conventions verbatim (his spec, "Conventions"), which this project had diagnosed the need for
    but never implemented (LIVESTOCK_DEATHS_ATTRIBUTION.md: overlapping/conflicting PLH rows are
    84.8% of cross-source attribution disagreements):
      1. SELECT DISTINCT on the full key            -- ~0.8% of rows are exact duplicates
      2. cast to DATE                                -- already done here via .normalize()
      3. coalesce a null END_DATE with START + DAY_COUNT  -- 1.4% of rows; DAY_COUNT is never null
      4. trim each stay's END to the NEXT stay's START for the same LIVESTOCK_ID  -- the fix
      5. drop zero-duration stays  -- NOT applied here, see below
      6. END is EXCLUSIVE           -- back-to-back stays share a boundary date, so an inclusive
         end makes every move day belong to two paddocks at once

    TWO DEPARTURES FROM HIS RULE, both measured on this table (2026-09-09) rather than assumed:

    (a) This pull of PADDOCK_LOAD_HISTORIES has NO overlapping stays -- 0 of 2.68M rows need
        trimming; consecutive stays already satisfy END == next START exactly. Step 4 is kept
        because it costs nothing and the next pull may not be as clean, but it is a no-op here,
        and the "overlapping rows" this project blamed for 84.8% of cross-source disagreement
        (LIVESTOCK_DEATHS_ATTRIBUTION.md) are this boundary-sharing, not true overlap.

    (b) A STRICTLY exclusive end destroys the outcome. A stay's end date is exactly when the
        animal left -- and for an animal that left by dying, that is the death date. Measured on
        the smoke sample: 354 of 355 placeable IAM deaths and 88 of 382 mob deaths fall on the
        END date of the livestock's last stay, so `D < E` drops them (IAM attribution collapses
        from 89% to 10%). Zero-duration stays, which his rule discards, carry another 137 of 400
        mob deaths.
        The rule used here instead: a stay's end day belongs to that stay UNLESS a following
        stay starts on the same date and therefore claims it. `end_closed` marks the stays whose
        end day is unclaimed, and the membership test is
            S <= D < E   or   (end_closed and D == E)
        This is not a compromise between the two: it places exactly as many deaths as the old
        inclusive rule (382/400 mob, 355/400 iam) while removing ALL of its ambiguity. Under the
        old rule 23% of placed mob deaths matched two paddocks at once and `drop_duplicates`
        picked one arbitrarily; under this rule 0% do. Occupancy days are counted the same way
        (+1 day for a closed end), so the offset and the numerator agree about who was where.

    span_rule="legacy" reproduces the pre-2026-09-09 behaviour (inclusive end, no trim, no
    dedup, null end -> 2099) so the two can be compared on the same input.
    """
    load = pd.read_csv(
        path,
        dtype={
            "FARM_ID": "string", "PADDOCK_ID": "string", "LIVESTOCK_ID": "string",
            "LIVESTOCK_TYPE": "category", "HEAD_COUNT": "float64", "DAY_COUNT": "float64",
        },
    )
    n_raw = len(load)
    for c in ("START_DATE", "END_DATE"):
        load[c] = pd.to_datetime(load[c].str.slice(0, 19))

    if span_rule == "legacy":
        load["S"] = load["START_DATE"].dt.normalize()
        load["E"] = load["END_DATE"].dt.normalize().fillna(pd.Timestamp("2099-01-01"))
        load["end_inclusive"] = True
        print(f"spans[legacy]: {n_raw:,} rows, no dedup/trim, inclusive end", flush=True)
        return load

    load = load.drop_duplicates()                                              # (1)
    n_dedup = len(load)
    load["S"] = load["START_DATE"].dt.normalize()                              # (2)
    end = load["END_DATE"].dt.normalize()
    coalesced = end.isna() & load["DAY_COUNT"].notna()
    end = end.fillna(load["S"] + pd.to_timedelta(load["DAY_COUNT"], unit="D"))  # (3)
    load["E"] = end.fillna(pd.Timestamp("2099-01-01"))

    load = load.sort_values(["LIVESTOCK_ID", "S", "E"], kind="mergesort")       # (4)
    next_s = load.groupby("LIVESTOCK_ID", sort=False)["S"].shift(-1)
    trimmed = next_s.notna() & (next_s < load["E"])
    load["E"] = load["E"].where(~trimmed, next_s)

    # (5) zero-duration stays are KEPT (they contribute no occupancy days but do carry deaths);
    # (6) the end day belongs to this stay unless the next stay starts on it
    load["end_closed"] = ~(next_s.notna() & (next_s == load["E"]))
    load["end_inclusive"] = False
    n_point = int((load["E"] <= load["S"]).sum())
    load = add_runs(load)
    print(f"spans[trim]: {n_raw:,} raw -> {n_dedup:,} after DISTINCT "
          f"({n_raw - n_dedup:,} exact dupes), {int(coalesced.sum()):,} "
          f"null ends coalesced from DAY_COUNT, {int(trimmed.sum()):,} ends trimmed to the next "
          f"stay's start ({trimmed.mean():.1%}), {n_point:,} zero-duration stays kept, "
          f"{int(load['end_closed'].sum()):,} stays ({load['end_closed'].mean():.1%}) have an "
          f"unclaimed end day and are closed there -> {len(load):,} spans", flush=True)
    return load


def add_runs(load):
    """Collapse each livestock's trimmed stays into RUNS of unbroken occupancy of one paddock, and
    record where each run came FROM. Needed by the pre-death move rules (design notes 4.1): "days
    since the mob arrived in this paddock" is only well defined against the start of the run, not
    the start of a stay -- a single occupancy is often split across several PLH rows (a head-count
    correction writes a new row without the animals going anywhere).

    RUN_START      first S of the unbroken run of same-paddock stays this row belongs to
    ORIGIN_PADDOCK the paddock occupied immediately before the run, when the two are contiguous
                   (previous run's E == this run's S). NA after a gap, where "where did it come
                   from" has no answer in this table.
    """
    load = load.sort_values(["LIVESTOCK_ID", "S", "E"], kind="mergesort").copy()
    g = load.groupby("LIVESTOCK_ID", sort=False)
    prev_pad = g["PADDOCK_ID"].shift(1)
    prev_end = g["E"].shift(1)
    new_run = prev_pad.isna() | (prev_pad != load["PADDOCK_ID"]) | (prev_end < load["S"])
    load["_run"] = new_run.groupby(load["LIVESTOCK_ID"]).cumsum()
    keys = ["LIVESTOCK_ID", "_run"]
    load["RUN_START"] = load.groupby(keys, sort=False)["S"].transform("min")
    # origin: the paddock of the previous row, but only on the row that opens the run and only
    # when that previous stay ended exactly where this one starts.
    origin = prev_pad.where(new_run & (prev_end == load["S"]))
    load["ORIGIN_PADDOCK"] = origin.groupby([load["LIVESTOCK_ID"], load["_run"]]).transform("first")
    return load.drop(columns="_run")


def duration_arrivals(dur, id_col):
    """Fallback arrival log for deaths PADDOCK_LOAD_HISTORIES could not place at all.
    PADDOCK_DURATION rows are MOVES: the animal entered SOURCE_LOCATION_ID at
    SOURCE_PADDOCK_ENTRY_DATE and left it for DESTINATION_LOCATION_ID at SOURCE_PADDOCK_EXIT_DATE.
    Each row therefore states two arrivals -- at the source (this row does not say where from) and
    at the destination (from the source). Both are kept; a duplicate (id, paddock, date) resolves
    to the copy that knows the origin."""
    d = dur.copy()
    d[id_col] = d[id_col].astype(str).str.upper()
    entry = pd.to_datetime(d["SOURCE_PADDOCK_ENTRY_DATE"], errors="coerce").dt.normalize()
    exit_ = pd.to_datetime(d["SOURCE_PADDOCK_EXIT_DATE"], errors="coerce").dt.normalize()
    at_dst = pd.DataFrame({id_col: d[id_col], "PADDOCK_ID": d["DESTINATION_LOCATION_ID"],
                           "ARRIVED": exit_, "ORIGIN_PADDOCK": d["SOURCE_LOCATION_ID"]})
    at_src = pd.DataFrame({id_col: d[id_col], "PADDOCK_ID": d["SOURCE_LOCATION_ID"],
                           "ARRIVED": entry, "ORIGIN_PADDOCK": pd.NA})
    a = pd.concat([at_dst, at_src], ignore_index=True).dropna(subset=["PADDOCK_ID", "ARRIVED"])
    a["PADDOCK_ID"] = a["PADDOCK_ID"].astype("string").str.lower()
    a["ORIGIN_PADDOCK"] = a["ORIGIN_PADDOCK"].astype("string").str.lower()
    a["_known"] = a["ORIGIN_PADDOCK"].notna()
    a = (a.sort_values("_known", ascending=False)
          .drop_duplicates(subset=[id_col, "PADDOCK_ID", "ARRIVED"])
          .drop(columns="_known"))
    return a.sort_values("ARRIVED")


def move_arms(combined, arrivals, id_col):
    """Add `days_since_arrival` and `ORIGIN_PADDOCK` to the attributed events (design notes 4.1
    and 8.4). Load-histories-placed events get it exactly, from the run they were placed in;
    events only PADDOCK_DURATION could place fall back to its move log."""
    c = combined.copy()
    lh_days = (c["D"] - c["RUN_START"]).dt.days
    need = lh_days.isna()
    if need.any() and len(arrivals):
        j = c.loc[need, ["EVENT_ID", id_col, "PADDOCK_ID", "D"]].copy()
        j[id_col] = j[id_col].astype(str).str.upper()
        j = j.dropna(subset=["PADDOCK_ID", "D"]).sort_values("D")
        arr = arrivals.rename(columns={"ARRIVED": "ARR"})
        m = pd.merge_asof(j, arr, left_on="D", right_on="ARR",
                          by=[id_col, "PADDOCK_ID"], direction="backward")
        lut_days = dict(zip(m["EVENT_ID"], (m["D"] - m["ARR"]).dt.days))
        lut_orig = dict(zip(m["EVENT_ID"], m["ORIGIN_PADDOCK"]))
        fill_days = c["EVENT_ID"].map(lut_days)
        fill_orig = c["EVENT_ID"].map(lut_orig)
        lh_days = lh_days.fillna(fill_days)
        c["ORIGIN_PADDOCK"] = c["ORIGIN_PADDOCK"].fillna(fill_orig)
    c["days_since_arrival"] = lh_days
    return c


def attribute_load_histories(deaths, spans, id_col, livestock_type):
    """Attribute each death to the stay covering its date. With the trim rule the stays for a
    livestock_id are disjoint and half-open [S, E), so at most one can match and the old
    arbitrary drop_duplicates tie-break on move days no longer decides anything."""
    inclusive = bool(spans["end_inclusive"].iloc[0]) if len(spans) else True
    cols = ["LIVESTOCK_ID", "PADDOCK_ID", "S", "E"]
    cols += [c for c in ("RUN_START", "ORIGIN_PADDOCK", "end_closed") if c in spans.columns]
    L = spans[spans["LIVESTOCK_TYPE"] == livestock_type][cols]
    m = deaths.merge(L, left_on=id_col, right_on="LIVESTOCK_ID", how="left")
    if inclusive:
        in_span = (m["D"] >= m["S"]) & (m["D"] <= m["E"])
    else:
        in_span = (m["D"] >= m["S"]) & ((m["D"] < m["E"])
                                        | (m["end_closed"].fillna(False) & (m["D"] == m["E"])))
    n_multi = int((m[in_span].groupby("EVENT_ID")["PADDOCK_ID"].nunique() > 1).sum())
    hit = m[in_span].drop_duplicates(subset=["EVENT_ID"])
    if len(hit):
        print(f"  {livestock_type}: {len(hit):,} placed by load-histories, {n_multi:,} "
              f"({n_multi / len(hit):.1%}) matched more than one paddock and were resolved "
              f"arbitrarily", flush=True)
    hit = hit.copy()
    hit["source"] = "load_histories"
    return hit


def attribute_paddock_duration(deaths, dur, id_col):
    """Replicates attribute_deaths_paddock_duration.py's Method A: explicit SOURCE_LOCATION_ID
    window, falling back to DESTINATION_LOCATION_ID after a mob/animal's last recorded move
    (PADDOCK_DURATION only logs completed moves, so the current paddock has no row of its own).

    CASE TRAP: SOURCE_LOCATION_ID/DESTINATION_LOCATION_ID are UPPERCASE hex; beta_records'
    ENCRYPTED_PADDOCK_ID (and PADDOCK_LOAD_HISTORIES' PADDOCK_ID) are lowercase. Lowercase the
    result before it's used as a join key against anything else."""
    dur = dur.copy()
    dur[id_col] = dur[id_col].str.upper()
    dur["S"] = pd.to_datetime(dur["SOURCE_PADDOCK_ENTRY_DATE"], errors="coerce").dt.normalize()
    dur["E"] = pd.to_datetime(dur["SOURCE_PADDOCK_EXIT_DATE"], errors="coerce").dt.normalize()

    in_window = dur.dropna(subset=["SOURCE_LOCATION_ID"])[[id_col, "SOURCE_LOCATION_ID", "S", "E"]]
    m1 = deaths.merge(in_window, on=id_col, how="left")
    hit1 = m1[(m1["D"] >= m1["S"]) & (m1["D"] <= m1["E"])].drop_duplicates(subset=["EVENT_ID"])
    hit1 = hit1.rename(columns={"SOURCE_LOCATION_ID": "PADDOCK_ID_HEX"})

    last_row = dur.sort_values("E").groupby(id_col).tail(1)[[id_col, "DESTINATION_LOCATION_ID", "E"]]
    m2 = deaths.merge(last_row, on=id_col, how="left")
    hit2 = m2[m2["D"] > m2["E"]]
    hit2 = hit2[~hit2["EVENT_ID"].isin(hit1["EVENT_ID"])].drop_duplicates(subset=["EVENT_ID"])
    hit2 = hit2.rename(columns={"DESTINATION_LOCATION_ID": "PADDOCK_ID_HEX"})

    hit = pd.concat([hit1, hit2], ignore_index=True)
    hit["PADDOCK_ID"] = hit["PADDOCK_ID_HEX"].str.lower()
    hit["source"] = "paddock_duration"
    return hit


def attribute_combined(deaths, spans, dur, id_col, livestock_type):
    """Run PADDOCK_LOAD_HISTORIES and PADDOCK_DURATION independently on every record, then pick
    the counted paddock by precedence (load-histories wins whenever it has an answer) while
    keeping both answers so agreement/disagreement is visible downstream.

    CASE TRAP: death_records_*'s ID_MOB/ID_IAM is native-case and matches
    PADDOCK_LOAD_HISTORIES' LIVESTOCK_ID as-is (confirmed lowercase for both) -- do NOT touch
    case before the load-histories join. PADDOCK_DURATION_*'s ID_MOB/ID_IAM is uppercase hex
    regardless, so only the paddock-duration join needs an uppercased copy."""
    hit_lh = attribute_load_histories(deaths, spans, id_col, livestock_type)

    deaths_upper = deaths.copy()
    deaths_upper[id_col] = deaths_upper[id_col].str.upper()
    hit_dur = attribute_paddock_duration(deaths_upper, dur, id_col)

    head_col = ["HEAD_COUNT"] if "HEAD_COUNT" in deaths.columns else []
    carry = [c for c in ("excl_bulk_iam", "excl_text") if c in deaths.columns]
    base = (deaths[["EVENT_ID", "RECORD_ID", "FARM_ID", id_col, "D"] + head_col + carry]
            .drop_duplicates(subset=["EVENT_ID"]))
    lh_cols = ["EVENT_ID", "PADDOCK_ID"] + [c for c in ("RUN_START", "ORIGIN_PADDOCK")
                                            if c in hit_lh.columns]
    m = base.merge(hit_lh[lh_cols].rename(columns={"PADDOCK_ID": "PADDOCK_ID_LH"}),
                    on="EVENT_ID", how="left")
    m = m.merge(hit_dur[["EVENT_ID", "PADDOCK_ID"]].rename(columns={"PADDOCK_ID": "PADDOCK_ID_DUR"}),
                on="EVENT_ID", how="left")
    for c in ("RUN_START", "ORIGIN_PADDOCK"):
        if c not in m.columns:
            m[c] = pd.NaT if c == "RUN_START" else pd.NA

    has_lh = m["PADDOCK_ID_LH"].notna()
    has_dur = m["PADDOCK_ID_DUR"].notna()
    m["PADDOCK_ID"] = m["PADDOCK_ID_LH"].where(has_lh, m["PADDOCK_ID_DUR"])
    m["source"] = pd.Series(pd.NA, index=m.index, dtype="object")
    m.loc[has_lh, "source"] = "load_histories"
    m.loc[~has_lh & has_dur, "source"] = "paddock_duration"
    # a run start only describes the paddock load-histories actually placed the death in
    m.loc[~has_lh, "RUN_START"] = pd.NaT
    m.loc[~has_lh, "ORIGIN_PADDOCK"] = pd.NA

    both = has_lh & has_dur
    m["agreement"] = pd.Series(pd.NA, index=m.index, dtype="object")
    m.loc[both & (m["PADDOCK_ID_LH"] == m["PADDOCK_ID_DUR"]), "agreement"] = "agree"
    m.loc[both & (m["PADDOCK_ID_LH"] != m["PADDOCK_ID_DUR"]), "agreement"] = "disagree"
    m.loc[has_lh ^ has_dur, "agreement"] = "single_source"

    combined = m[m["PADDOCK_ID"].notna()].copy()
    assert combined["EVENT_ID"].is_unique
    return combined


def _fill_head_count(hit):
    h = hit.copy()
    if "HEAD_COUNT" not in h.columns or h["HEAD_COUNT"].isna().all():
        h["HEAD_COUNT"] = 1  # DEATH_RECORD_IAM: one record IS one animal
    else:
        h["HEAD_COUNT"] = h["HEAD_COUNT"].fillna(1)
    return h


def per_paddock(hit, suffix):
    h = _fill_head_count(hit)
    agg = h.groupby("PADDOCK_ID").agg(
        deaths_head=("HEAD_COUNT", "sum"),
        death_records=("EVENT_ID", "nunique"),
        records_via_load_histories=("source", lambda s: (s == "load_histories").sum()),
        records_via_paddock_duration=("source", lambda s: (s == "paddock_duration").sum()),
    )
    return agg.rename(columns={c: f"{c}_{suffix}" for c in agg.columns})


def agreement_rollup(hit_mob, hit_iam):
    """Paddock-level split of the COUNTED deaths (mob+iam combined) by whether
    PADDOCK_LOAD_HISTORIES and PADDOCK_DURATION agreed, disagreed, or only one source had an
    opinion at all -- the "record both versions" breakdown."""
    h = pd.concat([_fill_head_count(hit_mob)[["PADDOCK_ID", "HEAD_COUNT", "EVENT_ID", "agreement"]],
                   _fill_head_count(hit_iam)[["PADDOCK_ID", "HEAD_COUNT", "EVENT_ID", "agreement"]]],
                  ignore_index=True)
    out = None
    for cat in ("agree", "disagree", "single_source"):
        sub = h[h["agreement"] == cat]
        agg = sub.groupby("PADDOCK_ID").agg(
            **{f"deaths_head_{cat}": ("HEAD_COUNT", "sum"),
               f"death_records_{cat}": ("EVENT_ID", "nunique")})
        out = agg if out is None else out.join(agg, how="outer")
    return out


def move_rule_arms_per_paddock(both_hits):
    """Three pre-registered pre-death-move arms (design notes 8.4), each as its own per-paddock
    death column so downstream analysis can switch arm without re-running attribution.

      arm1  (PRIMARY)  drop deaths <= 1 day after the mob arrived in the paddock
      arm7  drop deaths <= 7 days after arrival -- the colleague's threshold, read as a drop
      arm7r reassign deaths <= 7 days after arrival to the ORIGIN paddock instead of dropping
            them, which is what he actually does (..._DEADPIT_REASSIGN). Deaths whose origin is
            unknown stay where they are; the count of those is reported so the arm's coverage is
            visible rather than assumed.

    All three sit on top of the same base exclusions (bulk IAM loads, not-really-a-death text);
    only the move rule differs, so the arms are comparable to each other and to `_clean`
    (base + same-day drop).
    """
    base_ok = ~(both_hits["excl_bulk_iam"] | both_hits["excl_text"])
    b = both_hits[base_ok]
    out = {}
    for arm, keep in (("arm1", ~b["excl_move_le1"]), ("arm7", ~b["excl_move_le7"])):
        agg = b[keep].groupby("PADDOCK_ID").agg(
            **{f"deaths_head_{arm}": ("HEAD_COUNT", "sum"),
               f"death_records_{arm}": ("EVENT_ID", "nunique")})
        out[arm] = agg

    r = b.copy()
    move7 = r["excl_move_le7"] & r["ORIGIN_PADDOCK"].notna()
    r["PADDOCK_ID_ARM7R"] = r["PADDOCK_ID"].where(~move7, r["ORIGIN_PADDOCK"])
    agg = r.groupby("PADDOCK_ID_ARM7R").agg(
        deaths_head_arm7r=("HEAD_COUNT", "sum"), death_records_arm7r=("EVENT_ID", "nunique"))
    agg.index.name = "PADDOCK_ID"
    out["arm7r"] = agg

    n_move7 = int(r["excl_move_le7"].sum())
    print(f"\n=== pre-death move arms (on top of base exclusions, "
          f"{len(b):,} events / {b['HEAD_COUNT'].sum():,.0f} head) ===")
    print(f"  arm1  drop <=1d : {int((~b['excl_move_le1']).sum()):,} events kept, "
          f"{b.loc[~b['excl_move_le1'], 'HEAD_COUNT'].sum():,.0f} head")
    print(f"  arm7  drop <=7d : {int((~b['excl_move_le7']).sum()):,} events kept, "
          f"{b.loc[~b['excl_move_le7'], 'HEAD_COUNT'].sum():,.0f} head")
    print(f"  arm7r reassign  : {n_move7:,} events are <=7d after arrival; "
          f"{int(move7.sum()):,} have a known origin paddock and were moved there, "
          f"{n_move7 - int(move7.sum()):,} had none and stayed put")
    return out["arm1"].join(out["arm7"], how="outer").join(out["arm7r"], how="outer")


def load_owner_artefacts():
    """The DB owner's own SUSTAINABILITY views (pulled 2026-09-07). Returns (flagged_text_lut,
    pasture_state_group_map, qualifying_farm_ids). Missing files degrade to empty rather than
    failing -- the pipeline still runs, it just applies fewer exclusions, and says so."""
    lut, states, farms = {}, {}, set()

    f = SUSTAIN / "flagged_fate_details_2026-09-07.csv"
    if f.exists():
        fl = pd.read_csv(f).dropna(subset=["FATE_DETAILS"])
        # 106 keys differ only by case/whitespace; flag if ANY variant is flagged
        fl["k"] = fl["FATE_DETAILS"].str.strip().str.lower()
        lut = fl.groupby("k")["FLAGGED"].max().to_dict()

    f = SUSTAIN / "iam_mortality_study_cattle_grazable_paddocks_2026-09-07.csv"
    if f.exists():
        g = pd.read_csv(f, low_memory=False).drop_duplicates("PASTURE_STATE_RAW")
        states = dict(g[["PASTURE_STATE_RAW", "PASTURE_STATE_GROUP"]].values)

    f = SUSTAIN / "mob_mortality_study_qualifying_farms_2026-09-07.csv"
    if f.exists():
        farms = set(pd.read_csv(f)["FARM_ID"].astype(str).str.upper())

    print(f"owner artefacts: {len(lut)} flagged-text keys, {len(states)} pasture-state mappings, "
          f"{len(farms)} qualifying farms", flush=True)
    return lut, states, farms


def flag_text(deaths, lut):
    """excl_text: his hand-curated label where he has one, this project's regex where he doesn't.
    Recommendation 4 -- his artefacts alongside ours, deferring to his on disagreement."""
    from audit_death_data_quality import FATE_PATTERNS, classify
    SUSPECT = {"lost_missing", "admin_nondeath", "attrition_estimate", "ration_slaughter",
               "transit"}
    mine = classify([deaths["FATE_REASON"], deaths["FATE_DETAILS"]], FATE_PATTERNS).isin(SUSPECT)
    his = (deaths["FATE_DETAILS"].astype("string").str.strip().str.lower().map(lut))
    decided_by_owner = his.notna()
    flag = mine.where(~decided_by_owner, his.fillna(0).astype(bool))
    return flag.fillna(False).astype(bool), decided_by_owner


def occupancy_universe(spans, dur_mob, dur_iam, with_geom):
    """Every ENCRYPTED_PADDOCK_ID that appears as a location in either occupancy source, i.e.
    "AgriWebb has some record of stock being here at all" -- the universe the email calls
    "joined to those tables"."""
    lh_locations = set(spans["PADDOCK_ID"].dropna())
    dur_locations = set()
    for dur in (dur_mob, dur_iam):
        dur_locations |= set(dur["SOURCE_LOCATION_ID"].dropna().str.lower())
        dur_locations |= set(dur["DESTINATION_LOCATION_ID"].dropna().str.lower())
    return (lh_locations | dur_locations) & with_geom


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None,
                     help="smoke-test: only attribute the first N death records per stream")
    ap.add_argument("--span-rule", choices=("trim", "legacy"), default="trim",
                     help="trim (default): the DB owner's PLH cleaning conventions -- DISTINCT, "
                          "coalesce null ends, trim each stay's end to the next stay's start, "
                          "exclusive end. legacy: the pre-2026-09-09 inclusive-end behaviour, "
                          "kept so the two can be compared on identical input.")
    args = ap.parse_args()
    DERIVED.mkdir(parents=True, exist_ok=True)

    death_mob_path = latest("death_records_mob_*.csv")
    death_iam_path = latest("death_records_iam_*.csv")
    load_hist_path = latest("paddock_load_histories_*.csv")
    beta_path = latest("beta_records_*.csv")
    dur_mob_path = latest("paddock_duration_mob_*.csv")
    dur_iam_path = latest("paddock_duration_iam_*.csv")
    print("inputs:")
    for p in (death_mob_path, death_iam_path, load_hist_path, beta_path, dur_mob_path, dur_iam_path):
        print(f"  {p}")

    # Pair key, not RECORD_ID -- see KEYING in the module docstring.
    mob = pd.read_csv(death_mob_path, parse_dates=["OBSERVATION_DATE"]).drop_duplicates(
        subset=["RECORD_ID", "ID_MOB"])
    iam = pd.read_csv(death_iam_path, parse_dates=["OBSERVATION_DATE"]).drop_duplicates(
        subset=["RECORD_ID", "ID_IAM"])
    mob["EVENT_ID"] = mob["RECORD_ID"] + "|" + mob["ID_MOB"].astype(str)
    iam["EVENT_ID"] = iam["RECORD_ID"] + "|" + iam["ID_IAM"].astype(str)
    if args.limit:
        mob, iam = mob.iloc[:args.limit], iam.iloc[:args.limit]
    mob["D"] = mob["OBSERVATION_DATE"].dt.normalize()
    iam["D"] = iam["OBSERVATION_DATE"].dt.normalize()
    print(f"\nmob: {len(mob):,} events ({mob['RECORD_ID'].nunique():,} RECORD_IDs), "
          f"{mob['HEAD_COUNT'].fillna(1).sum():,.0f} head", flush=True)
    print(f"iam: {len(iam):,} events ({iam['RECORD_ID'].nunique():,} RECORD_IDs), "
          f"{len(iam):,} head", flush=True)

    # --- exclusion flags (recommendations 0/2/2b/4) --------------------------------------------
    lut, state_group, qual_farms = load_owner_artefacts()

    animals_per_record = iam.groupby("RECORD_ID")["ID_IAM"].transform("nunique")
    iam["excl_bulk_iam"] = animals_per_record >= BULK_IAM_ANIMALS
    mob["excl_bulk_iam"] = False  # not applied to mob: a large HEAD_COUNT is often a real event

    for df in (mob, iam):
        df["excl_text"], decided = flag_text(df, lut)
        df["_text_decided_by_owner"] = decided
    print(f"excl_bulk_iam: {int(iam['excl_bulk_iam'].sum()):,} iam events "
          f"({iam['excl_bulk_iam'].sum() / max(len(iam), 1):.1%} of iam)", flush=True)
    print(f"excl_text: {int(mob['excl_text'].sum()):,} mob + {int(iam['excl_text'].sum()):,} iam "
          f"events (owner decided {int(mob['_text_decided_by_owner'].sum()):,} mob cases)",
          flush=True)

    print(f"\nloading paddock_load_histories (span rule: {args.span_rule})...", flush=True)
    spans = load_spans(load_hist_path, span_rule=args.span_rule)
    print("loading paddock_duration_mob...", flush=True)
    dur_mob = pd.read_csv(dur_mob_path)
    print("loading paddock_duration_iam (large)...", flush=True)
    dur_iam = pd.read_csv(dur_iam_path)

    hit_mob = attribute_combined(mob, spans, dur_mob, "ID_MOB", "mob")
    hit_iam = attribute_combined(iam, spans, dur_iam, "ID_IAM", "iam")

    # --- pre-death move rules (design notes 4.1 / 8.4) ----------------------------------------
    # days_since_arrival is measured against the start of the RUN of unbroken occupancy of the
    # counted paddock, so a head-count correction mid-stay does not read as a fresh arrival.
    hit_mob = move_arms(hit_mob, duration_arrivals(dur_mob, "ID_MOB"), "ID_MOB")
    hit_iam = move_arms(hit_iam, duration_arrivals(dur_iam, "ID_IAM"), "ID_IAM")
    for name, hit in (("mob", hit_mob), ("iam", hit_iam)):
        dsa = hit["days_since_arrival"]
        hit["excl_same_day_move"] = dsa.eq(0).fillna(False)
        hit["excl_move_le1"] = dsa.le(1).fillna(False)
        hit["excl_move_le7"] = dsa.le(7).fillna(False)
        hd = hit["HEAD_COUNT"].fillna(1) if "HEAD_COUNT" in hit.columns else 1
        tot = float(pd.Series(hd).sum()) if not isinstance(hd, int) else len(hit)
        print(f"{name} move rules: days_since_arrival known for {dsa.notna().mean():.1%} of "
              f"{len(hit):,} attributed events; ==0 {int(hit['excl_same_day_move'].sum()):,}, "
              f"<=1 {int(hit['excl_move_le1'].sum()):,}, <=7 {int(hit['excl_move_le7'].sum()):,}; "
              f"origin paddock known for {hit['ORIGIN_PADDOCK'].notna().mean():.1%} "
              f"(reassignable <=7d: "
              f"{int((hit['excl_move_le7'] & hit['ORIGIN_PADDOCK'].notna()).sum()):,}), "
              f"total head {tot:,.0f}", flush=True)
    print(f"\nmob: attributed {len(hit_mob)}/{len(mob)} ({len(hit_mob)/len(mob):.1%}) "
          f"[{(hit_mob['source'] == 'load_histories').sum()} load_histories, "
          f"{(hit_mob['source'] == 'paddock_duration').sum()} paddock_duration fallback], "
          f"{hit_mob['PADDOCK_ID'].nunique()} paddocks, {int(hit_mob['HEAD_COUNT'].fillna(1).sum())} head")
    print(f"iam: attributed {len(hit_iam)}/{len(iam)} ({len(hit_iam)/len(iam):.1%}) "
          f"[{(hit_iam['source'] == 'load_histories').sum()} load_histories, "
          f"{(hit_iam['source'] == 'paddock_duration').sum()} paddock_duration fallback], "
          f"{hit_iam['PADDOCK_ID'].nunique()} paddocks, {len(hit_iam)} head")

    for name, hit in (("mob", hit_mob), ("iam", hit_iam)):
        n_both = (hit["agreement"] == "agree").sum() + (hit["agreement"] == "disagree").sum()
        n_agree = (hit["agreement"] == "agree").sum()
        if n_both:
            print(f"{name}: of {n_both} records both sources could place, "
                  f"{n_agree} agree ({n_agree/n_both:.1%}), {n_both - n_agree} disagree")

    mob_pp = per_paddock(hit_mob, "mob")
    iam_pp = per_paddock(hit_iam, "iam")
    agree_pp = agreement_rollup(hit_mob, hit_iam)

    # record-level exclusions rolled up per paddock (paddock-level ones are applied on gdf below)
    excl_cols = ["excl_bulk_iam", "excl_text", "excl_same_day_move"]
    both_hits = pd.concat([_fill_head_count(hit_mob), _fill_head_count(hit_iam)], ignore_index=True)
    for c in excl_cols + ["excl_move_le1", "excl_move_le7"]:
        both_hits[c] = both_hits[c].fillna(False).astype(bool)
    both_hits["excluded_record"] = both_hits[excl_cols].any(axis=1)
    clean_pp = both_hits[~both_hits["excluded_record"]].groupby("PADDOCK_ID").agg(
        deaths_head_clean=("HEAD_COUNT", "sum"), death_records_clean=("EVENT_ID", "nunique"))
    excl_pp = (both_hits[both_hits["excluded_record"]].groupby("PADDOCK_ID")
               .agg(deaths_head_excluded_record=("HEAD_COUNT", "sum")))
    print("\n=== record-level exclusions (of attributed events) ===")
    for c in excl_cols:
        print(f"  {c}: {int(both_hits[c].sum()):,} events, "
              f"{both_hits.loc[both_hits[c], 'HEAD_COUNT'].sum():,.0f} head")
    print(f"  ANY: {int(both_hits['excluded_record'].sum()):,} events, "
          f"{both_hits.loc[both_hits['excluded_record'], 'HEAD_COUNT'].sum():,.0f} head "
          f"({both_hits.loc[both_hits['excluded_record'], 'HEAD_COUNT'].sum() / both_hits['HEAD_COUNT'].sum():.1%})")

    arms_pp = move_rule_arms_per_paddock(both_hits)

    deaths_pp = (mob_pp.join(iam_pp, how="outer").join(agree_pp, how="outer")
                 .join(clean_pp, how="outer").join(excl_pp, how="outer")
                 .join(arms_pp, how="outer"))
    count_cols = [c for c in deaths_pp.columns if c != "PADDOCK_ID"]
    for c in count_cols:
        deaths_pp[c] = deaths_pp[c].fillna(0).astype(int)
    deaths_pp["deaths_head"] = deaths_pp["deaths_head_mob"] + deaths_pp["deaths_head_iam"]
    deaths_pp["death_records"] = deaths_pp["death_records_mob"] + deaths_pp["death_records_iam"]
    assert (deaths_pp["deaths_head"] == deaths_pp["deaths_head_agree"]
            + deaths_pp["deaths_head_disagree"] + deaths_pp["deaths_head_single_source"]).all()

    lh_records = deaths_pp["records_via_load_histories_mob"] + deaths_pp["records_via_load_histories_iam"]
    dur_records = deaths_pp["records_via_paddock_duration_mob"] + deaths_pp["records_via_paddock_duration_iam"]
    deaths_pp["death_source"] = "load_histories"
    deaths_pp.loc[dur_records > 0, "death_source"] = "paddock_duration"
    deaths_pp.loc[(lh_records > 0) & (dur_records > 0), "death_source"] = "both"

    # --- full 9,283-paddock universe, geometry straight from paddocks.gpkg (100% coverage) ---
    base = gpd.read_file(RAW / "paddocks.gpkg", layer="PADDOCK_ID")
    total_all = len(base)

    beta = pd.read_csv(beta_path)
    enc_map = (beta.dropna(subset=["ENCRYPTED_PADDOCK_ID"])
                    .drop_duplicates(subset=["PADDOCK_ID"])
                    [["PADDOCK_ID", "ENCRYPTED_PADDOCK_ID", "FARM_ID", "TITLE",
                      "PASTURE_STATE", "CROP_TYPE"]])
    base = base.merge(enc_map, on="PADDOCK_ID", how="left")

    with_geom = set(enc_map["ENCRYPTED_PADDOCK_ID"])
    occ_universe = occupancy_universe(spans, dur_mob, dur_iam, with_geom)

    gdf = base.merge(deaths_pp, left_on="ENCRYPTED_PADDOCK_ID", right_index=True, how="left")
    for c in count_cols + ["deaths_head", "death_records"]:
        gdf[c] = gdf[c].fillna(0).astype(int)
    gdf["death_source"] = gdf["death_source"].fillna("none")
    gdf["in_occupancy_universe"] = gdf["ENCRYPTED_PADDOCK_ID"].isin(occ_universe)
    gdf["status"] = "not_joined"
    gdf.loc[gdf["in_occupancy_universe"], "status"] = "zero_deaths"
    gdf.loc[gdf["deaths_head"] > 0, "status"] = "attributed"
    gdf["area_ha"] = gdf.to_crs("EPSG:3577").geometry.area / 10_000

    # --- paddock-level exclusions + qualifying-farm flag (recommendations 1 and 2) -------------
    from audit_death_data_quality import TITLE_PATTERNS, classify
    gdf["title_class"] = classify([gdf["TITLE"]], TITLE_PATTERNS)
    gdf["excl_bookkeeping"] = gdf["title_class"].isin(BOOKKEEPING_CLASSES)
    grp = gdf["PASTURE_STATE"].map(state_group) if state_group else pd.Series(pd.NA, index=gdf.index)
    gdf["pasture_state_group"] = grp.fillna("(unmapped)")
    # unmapped states are NOT excluded -- absence of an opinion is not a non-grazing verdict
    gdf["excl_nongrazing"] = grp.notna() & (grp != "grazing")
    farm_hex = gdf["ENCRYPTED_PADDOCK_ID"].map(
        beta.drop_duplicates("ENCRYPTED_PADDOCK_ID")
            .set_index("ENCRYPTED_PADDOCK_ID")["ENCRYPTED_FARM_ID"])
    gdf["qualifying_farm"] = farm_hex.astype("string").str.upper().isin(qual_farms)
    gdf["paddock_excluded"] = gdf["excl_bookkeeping"] | gdf["excl_nongrazing"]
    gdf["analysis_ready"] = ((gdf["status"] == "attributed") & ~gdf["paddock_excluded"]
                             & gdf["qualifying_farm"] & (gdf["deaths_head_clean"] > 0))

    n_attributed = (gdf["status"] == "attributed").sum()
    n_zero = (gdf["status"] == "zero_deaths").sum()
    n_not_joined = (gdf["status"] == "not_joined").sum()
    total_head = int(gdf["deaths_head"].sum())

    print("\n=== paddock breakdown (all 9,283 beta paddocks, combined mob+iam, "
          "load_histories + paddock_duration fallback) ===")
    print(f"total beta paddocks: {total_all}")
    print(f">=1 death attributed: {n_attributed} paddocks, {total_head} head")
    print(f"in occupancy universe but 0 deaths: {n_zero} paddocks")
    print(f"never joined to PADDOCK_LOAD_HISTORIES or PADDOCK_DURATION: {n_not_joined} paddocks")
    print(f"check: {n_attributed} + {n_zero} + {n_not_joined} = "
          f"{n_attributed + n_zero + n_not_joined} (should be {total_all})")

    n_agree_backed = (gdf["deaths_head_agree"] > 0).sum()
    n_any_disagree = (gdf["deaths_head_disagree"] > 0).sum()
    n_fully_agreed = ((gdf["deaths_head"] > 0)
                       & (gdf["deaths_head_disagree"] == 0)
                       & (gdf["deaths_head_single_source"] == 0)).sum()
    print(f"\nof the {n_attributed} attributed paddocks: {n_agree_backed} have >=1 death both "
          f"sources agree on, {n_any_disagree} have >=1 death where the two sources disagree, "
          f"{n_fully_agreed} have EVERY attributed death agreed on by both sources (the safe "
          f"subset for downstream use)")

    n_ready = int(gdf["analysis_ready"].sum())
    head_clean = int(gdf["deaths_head_clean"].sum())
    head_ready = int(gdf.loc[gdf["analysis_ready"], "deaths_head_clean"].sum())
    print("\n=== exclusion cascade (recommendations 0/1/2/2b/4) ===")
    print(f"  corrected raw (pair key)      : {n_attributed:,} paddocks, {total_head:,} head")
    print(f"  after record-level exclusions : {int((gdf['deaths_head_clean'] > 0).sum()):,} paddocks, "
          f"{head_clean:,} head")
    print(f"  paddocks excluded: {int(gdf['excl_bookkeeping'].sum()):,} bookkeeping-named, "
          f"{int(gdf['excl_nongrazing'].sum()):,} non-grazing state "
          f"({int(gdf['paddock_excluded'].sum()):,} union)")
    print(f"  on a qualifying farm          : {int(gdf['qualifying_farm'].sum()):,} paddocks")
    print(f"  ANALYSIS-READY                : {n_ready:,} paddocks, {head_ready:,} head "
          f"({head_ready / total_head:.1%} of corrected raw head)")

    date = re.search(r"(\d{4}-\d{2}-\d{2})", death_mob_path.name).group(1)
    # A --limit run is a smoke test on truncated input; never let it overwrite the real outputs.
    if args.limit:
        date = f"{date}_SMOKE{args.limit}"
    if args.span_rule != "trim":
        date = f"{date}_{args.span_rule}"

    # --- event-level output: the input a paddock x MONTH panel needs -------------------------
    # The per-paddock table below is an all-time total and cannot be re-cut by time. This keeps
    # one row per attributed death event with its date, flags and move-rule fields, so
    # build_paddock_month_panel.py can aggregate to any grain and switch arm without re-running
    # attribution.
    ev_cols = ["EVENT_ID", "RECORD_ID", "FARM_ID", "PADDOCK_ID", "D", "HEAD_COUNT", "source",
               "agreement", "days_since_arrival", "ORIGIN_PADDOCK", "PADDOCK_ID_LH",
               "PADDOCK_ID_DUR", "excl_bulk_iam", "excl_text", "excl_same_day_move",
               "excl_move_le1", "excl_move_le7"]
    events = pd.concat(
        [_fill_head_count(hit_mob).assign(stream="mob"),
         _fill_head_count(hit_iam).assign(stream="iam")], ignore_index=True)
    events = events[[c for c in ev_cols if c in events.columns] + ["stream"]]
    ev_out = DERIVED / f"death_events_{date}_SENSITIVE.parquet"
    events.to_parquet(ev_out, index=False)
    print(f"\n-> {ev_out} ({len(events):,} attributed death events, "
          f"{events['HEAD_COUNT'].sum():,.0f} head, "
          f"{events['D'].min().date()} -> {events['D'].max().date()})")

    csv_out = DERIVED / f"deaths_per_paddock_{date}_SENSITIVE.csv"
    gdf.drop(columns="geometry").to_csv(csv_out, index=False)
    print(f"\n-> {csv_out}")

    gpkg_out = DERIVED / f"paddocks_deaths_{date}_SENSITIVE.gpkg"
    gdf.to_file(gpkg_out, driver="GPKG", layer="paddock_deaths")
    print(f"-> {gpkg_out} ({len(gdf)} polygons, all with geometry, layer 'paddock_deaths')")

    summary = {
        "date": date,
        "total_beta_paddocks": int(total_all),
        "paddocks_with_ge1_death": int(n_attributed),
        "total_head": total_head,
        "paddocks_zero_deaths_in_occupancy_universe": int(n_zero),
        "paddocks_not_joined": int(n_not_joined),
        "mob_death_records_attributed": int(len(hit_mob)),
        "mob_death_records_total": int(len(mob)),
        "iam_death_records_attributed": int(len(hit_iam)),
        "iam_death_records_total": int(len(iam)),
        "paddocks_with_ge1_agreed_death": int(n_agree_backed),
        "paddocks_with_ge1_disagreement": int(n_any_disagree),
        "paddocks_fully_agreed": int(n_fully_agreed),
        "total_head_agree": int(gdf["deaths_head_agree"].sum()),
        "total_head_disagree": int(gdf["deaths_head_disagree"].sum()),
        "total_head_single_source": int(gdf["deaths_head_single_source"].sum()),
        "dedup_key": "(RECORD_ID, ID_MOB) / (RECORD_ID, ID_IAM)",
        "exclusions": {
            "bulk_iam_threshold_animals": BULK_IAM_ANIMALS,
            "head_excluded_record_level": int(gdf["deaths_head_excluded_record"].sum()),
            "paddocks_excl_bookkeeping": int(gdf["excl_bookkeeping"].sum()),
            "paddocks_excl_nongrazing": int(gdf["excl_nongrazing"].sum()),
            "paddocks_on_qualifying_farm": int(gdf["qualifying_farm"].sum()),
        },
        "total_head_clean": head_clean,
        "paddocks_analysis_ready": n_ready,
        "total_head_analysis_ready": head_ready,
        "span_rule": args.span_rule,
        "move_arms": {
            arm: {
                "head": int(gdf[f"deaths_head_{arm}"].sum()),
                "records": int(gdf[f"death_records_{arm}"].sum()),
                "paddocks": int((gdf[f"deaths_head_{arm}"] > 0).sum()),
            }
            for arm in ("arm1", "arm7", "arm7r")
        },
        "days_since_arrival_known": float(events["days_since_arrival"].notna().mean()),
    }
    summary_out = DERIVED / f"deaths_summary_{date}.json"
    with open(summary_out, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"-> {summary_out}")


if __name__ == "__main__":
    main()
