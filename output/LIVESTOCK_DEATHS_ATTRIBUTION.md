# Livestock death → paddock attribution

> **REVISED 2026-09-07 — every head count on this page changed.** Cross-checking against the
> AgriWebb DB owner's own farm-month death table found the dedup key was wrong: the death views do
> NOT fan out into exact duplicates, so `RECORD_ID`-only dedup was dropping real deaths. The unit
> is now the (`RECORD_ID`, `ID_MOB`)/(`RECORD_ID`, `ID_IAM`) pair. **Attributed head: 87,047 →
> 106,070 (+21.9%); paddocks: 2,921 → 2,985.** The same change added an exclusion cascade, because
> correcting the key alone would have imported thousands of administrative non-deaths. Full
> evidence and the four warnings that prompted it: `output/DEATH_DATA_QUALITY_AUDIT.md`.

Source of truth: `src/agriwebb/build_paddock_deaths.py` (run via `pbs_scripts/build_paddock_deaths.pbs`),
re-runnable on demand — it auto-picks the newest dated raw CSV for each input, so re-running after
a fresh Snowflake pull refreshes every number below with no manual editing. Current run: raw pulls
dated 2026-09-07 (mob/iam deaths, `PADDOCK_LOAD_HISTORIES`, `PADDOCK_DURATION_MOB`/`_IAM`) plus
`beta_records` 2026-08-26, executed 2026-09-07 (PBS job 178373245), with a `--limit 400` smoke
test first (job 178373012; a `--limit` run now writes `_SMOKE<N>`-suffixed outputs so it cannot
overwrite production files).

Combines all four tables the AgriWebb DB owner pointed at for this outcome: `DEATH_RECORD_MOB`,
`DEATH_RECORD_IAM`, `PADDOCK_LOAD_HISTORIES`, `PADDOCK_DURATION_MOB`/`_IAM`.

## Headline numbers

Out of the 9,283 beta paddocks in `paddocks.gpkg`:

| Group | Paddocks |
|---|---|
| ≥1 death attributed | **2,985** (106,070 head) |
| Occupancy history exists, but 0 deaths attributed | **4,083** |
| Never joined to `PADDOCK_LOAD_HISTORIES` or `PADDOCK_DURATION` at all | **2,215** |
| **Total** | **9,283** |

The "0 deaths" group should be treated with caution — it looks like it's aggregated in a way
consistent with incomplete backfill rather than genuine confirmed zero-mortality paddocks. For
any analysis of *where* deaths happen, use only the 2,985 ≥1-death paddocks.

**Do not use that 106,070 figure for an analysis of where deaths happen without the exclusion
cascade below.** It is the corrected *raw* count; roughly a quarter of it is administrative
artefact or unattributable-in-practice.

### Exclusion cascade

| Stage | Paddocks | Head | Column |
|---|---|---|---|
| Corrected raw (pair key) | 2,985 | 106,070 | `deaths_head` |
| − record-level exclusions | 2,652 | 80,038 | `deaths_head_clean` |
| − excluded paddocks (318 bookkeeping-named, 911 non-grazing state; 1,130 union) | — | — | `paddock_excluded` |
| − farms off the DB owner's qualifying list | — | — | `qualifying_farm` |
| **Analysis-ready** | **1,792** | **57,061** (53.8%) | `analysis_ready` |

Record-level exclusions, of attributed events (8,164 events / 26,379 head, 24.6%). These per-flag
figures count *every* attributed event, including the ~1.5% that resolve to a paddock outside the
9,283-paddock boundary set, so they sum slightly above the cascade table's in-universe difference
of 26,032 head — the same caveat as the head/paddock totals elsewhere on this page:

| Flag | Events | Head | What it catches |
|---|---|---|---|
| `excl_same_day_move` | 2,576 | 17,259 | death logged the day the mob arrived — paddock is a coin-flip (40.8% cross-source disagreement vs 4.3%) |
| `excl_bulk_iam` | 5,175 | 5,175 | IAM records covering ≥20 animals — bulk administrative loads, e.g. a 516-animal "Historic Culls cleanup" |
| `excl_text` | 986 | 4,797 | not-really-a-death free text, using the DB owner's `FLAGGED_FATE_DETAILS` where he has an opinion and this project's regex where he doesn't |

`analysis_ready` is the column to filter on for paddock-level spatial work. At 1,792 paddocks and
57,061 head it is a far larger usable sample than the 303-paddock subset a hand-built strict
filter produced before the DB owner's qualifying list was available.

## Vocabulary: mob vs iam

- **Mob** — a group of animals tracked together under one `ID_MOB`. A single `DEATH_RECORD_MOB`
  row can report several head dying in one event (`HEAD_COUNT` on the row).
- **Iam** — an individually ear-tag-tracked animal, `ID_IAM`. Not spelled out anywhere in this
  project's schema access; best inference is **"Individual Animal Management"** (standard
  livestock-industry term for animal-level tracking, vs. group/mob tracking) — unconfirmed
  against AgriWebb's own documentation. `DEATH_RECORD_IAM` has no `HEAD_COUNT` column at all,
  since one record already is exactly one animal.

**Dedup on the (`RECORD_ID`, `ID_MOB`/`ID_IAM`) pair, never on `RECORD_ID` alone.** The earlier
belief that these views fan out into *exact* duplicates was wrong, and cost 12.8% of mob head:

| Table | Raw rows | Distinct `RECORD_ID` | Distinct pairs (**the correct unit**) |
|---|---|---|---|
| `DEATH_RECORD_MOB` | 33,016 | 15,415 | **16,551** |
| `DEATH_RECORD_IAM` | 6,978 | 780 | **6,978** |

- **Mob**: 424 `RECORD_ID`s span two or more different `ID_MOB`s carrying *different* head counts.
  `RECORD_ID`-only dedup keeps one arbitrary row and discards the rest — 91,854 head counted vs
  105,382 actual. Within a pair the head count is always unique (0 of 16,551 pairs vary), so the
  pair is well defined. Keying by pair also fixes attribution: a multi-mob record used to be placed
  via one arbitrary mob's occupancy, and now each mob's head goes to its own mob's paddock.
- **Iam**: the rows were never duplicates at all — every one of the 6,978 is a distinct animal.
  780 `RECORD_ID`s cover 6,944 animals; one covers 516. Counting `RECORD_ID`s treated a 516-animal
  event as a single death.

Confirmed against an independent source: for the 37 beta farms on the DB owner's qualifying list,
his farm-month `DEATH_COUNT` totals 40,934 over 2023-2025 against our 33,912 under the old key and
42,633 under the pair key — from 17% low to 4% high, the latter expected since his view is
restricted to his cohort definitions and ours is not.

## Per-stream attribution

Each death record is attributed by trying `PADDOCK_LOAD_HISTORIES` first; `PADDOCK_DURATION`
only decides the paddock for a record load-histories couldn't place at all. This gives every
record exactly one counted paddock (no double-counted head):

| Stream | Attributed (events) | Via load-histories | Via duration (fallback only) | Paddocks | Head |
|---|---|---|---|---|---|
| Mob | 16,208 / 16,551 (97.9%) | 15,645 | 563 | 2,683 | 101,085 |
| Iam | 6,298 / 6,978 (90.3%) | 6,284 | 14 | 412 | 6,298 |

"Events" are (`RECORD_ID`, `ID_*`) pairs, so the attribution *rates* remain directly comparable to
the previously documented 97.8%/90.9% — it is the denominators and head totals that changed.

Note: the head totals a record-level script prints mid-run (before the final join back to the
9,283-paddock boundary set) can be a little higher than the "in-universe" figures above — a small
number of attributed records resolve to a paddock ID that isn't one of the known 9,283 (~1.5%
combined), and those are dropped from the final gpkg. Always read head/paddock totals off the
final gpkg or `deaths_summary_<date>.json`, not an intermediate log line.

## Do PADDOCK_LOAD_HISTORIES and PADDOCK_DURATION agree?

Both sources are run independently on every death record (not just as a fallback), so for any
record both can place, we can check whether they name the *same* paddock:

| Stream | Events both sources can place | Agree | Disagree |
|---|---|---|---|
| Mob | 15,395 | 13,897 (90.3%) | 1,498 (9.7%) |
| Iam | 590 | 554 (93.9%) | 36 (6.1%) |

So roughly **1 in 10 deaths that both tables can place get a different paddock from each table**.
`PADDOCK_LOAD_HISTORIES` wins by precedence in the headline counts, so disagreement is not
resolved by any adjudication rule — it's just recorded. At the paddock level, of the 2,985
attributed paddocks:

- **1,496** have every attributed death agreed on by both sources.
- **2,440** have at least one death both sources agree on.
- **892** have at least one death where the two sources disagree.

**As of 2026-09-07 there is a better filter than the agree-only subset**: 68% of all disagreements
are deaths recorded on the day the mob moved (40.8% disagreement rate on those vs 4.3% otherwise —
see the next section). Filtering on `excl_same_day_move` removes most of the problem by its
mechanism rather than by a consistency heuristic, and keeps more data.

Record-level detail on which two paddocks were contested for a given death record is in
`output/data-scoping/source_disagreement_{mob,iam}.csv`
(`src/agriwebb/diagnose_source_disagreement.py`).

## Why do the two sources disagree, and should PADDOCK_DURATION be primary instead?

Investigated 2026-09-04 for the 1,383 mob disagreements
(`src/agriwebb/diagnose_mob_paddock_disagreement.py`, `mob_disagreement_diagnosis.csv`).

**It is not a farm/ID-mapping bug.** 99.9% of disagreements (1,382/1,383) have the two candidate
paddocks on the *same* `FARM_ID`.

**The dominant cause (84.8%, 1,173/1,383) is that `PADDOCK_LOAD_HISTORIES` is internally
ambiguous on the death date** — it has 2 to as many as 18 distinct candidate paddocks all
"covering" the same mob on the same day, before `PADDOCK_DURATION` is even consulted (in the
other 15.2%, `PADDOCK_LOAD_HISTORIES` gave one clean answer and `PADDOCK_DURATION` gave a
different, equally clean one). `attribute_load_histories()` just keeps whichever candidate
happens to survive `drop_duplicates()` first — an arbitrary tie-break, not a considered choice.

Looking at the raw overlapping rows (`src/agriwebb/diagnose_lh_overlap_pattern.py`,
`mob_lh_overlap_pattern.csv`) rules out a simple duplicate-row bug: only 0.2% of the ambiguous
cases are byte-identical windows. Instead, **95.1% of the time the overlapping candidates carry
different `HEAD_COUNT` values for what's nominally the same paddock/date** — in several examples
the *same* paddock appears 2-4 times for the same day with different head counts each time (e.g.
506, 1202, 135, and 1173 head, all logged for one paddock on the same date for one mob). That
pattern is consistent with `PADDOCK_LOAD_HISTORIES` accumulating successive head-count
corrections or re-syncs as new overlapping rows rather than replacing the prior one, compounded
by genuine same-day multi-paddock transit (a mob mustered through a yard or holding paddock en
route to its destination, all logged on the same calendar day) that day-level date resolution
can't disambiguate.

**Should PADDOCK_DURATION be used as the primary source instead, given it looks cleaner in the
disagreement cases?** Checked directly (`src/agriwebb/diagnose_dur_ambiguity.py`) by running the
*same* ambiguity test against `PADDOCK_DURATION` on the full death-record set, not just the
disagreement subset — **no**, it has a comparable or slightly worse problem of its own:

| | Records with an answer | Internally ambiguous (≥2 distinct candidates) |
|---|---|---|
| Mob, load-histories | 14,518 | 19.4% (2,814) |
| Mob, duration | 10,590 | **22.1%** (2,342) |
| Iam, load-histories | 672 | 6.7% (45) |
| Iam, duration | 62 | **11.3%** (7) |

`PADDOCK_DURATION` also has a second, separate ambiguity source load-histories doesn't have an
equivalent of: its "assume they're still at the last place we saw them move to" fallback picks
the single row with the latest `SOURCE_PADDOCK_EXIT_DATE` for that `ID_MOB`/`ID_IAM` — but **8.0%
of mob IDs and 3.6% of iam IDs have a genuine tie** for that latest exit date across two different
destination paddocks, making even the fallback path a coin-flip in those cases.

**Conclusion**: neither table is the "clean" one to prefer when they disagree — both have
comparable internal ambiguity rates, just triggered by different mobs on different dates.
`PADDOCK_LOAD_HISTORIES` stays primary (no evidence-based reason to switch), and the existing
recommendation to work from only the paddocks where both sources agree (see above) is the
right way to sidestep picking a winner between two similarly noisy sources, rather than a
reason to prefer one.

## Mob vs iam: how much do they overlap?

`death_source` on the gpkg (which table(s)' answer is actually counted at that paddock):

| `death_source` | Paddocks |
|---|---|
| `load_histories` | 2,683 |
| `paddock_duration` (pure fallback — load-histories had nothing) | 41 |
| `both` (mixed mob/iam records from each) | 261 |
| `none` | 6,298 |

## Outputs

- `paddocks_deaths_2026-09-07_SENSITIVE.gpkg` — all 9,283 paddocks, one polygon layer, 100%
  geometry coverage (sourced directly from `paddocks.gpkg`'s own `PADDOCK_ID` layer). Carries
  `deaths_head`/`deaths_head_mob`/`_iam`, `death_source`, `status`
  (`attributed`/`zero_deaths`/`not_joined`), and the agreement split
  (`deaths_head_agree`/`_disagree`/`_single_source`, `deaths_head = ` their sum).
  **New 2026-09-07**: `deaths_head_clean`, `death_records_clean`, `deaths_head_excluded_record`,
  `title_class`, `excl_bookkeeping`, `pasture_state_group`, `excl_nongrazing`, `qualifying_farm`,
  `paddock_excluded`, and `analysis_ready` — filter on the last of these for spatial work.
- `deaths_per_paddock_2026-09-07_SENSITIVE.csv` — same table without geometry.
- `deaths_summary_2026-09-07.json` — aggregate counts only (not sensitive; safe to quote
  directly, e.g. in an email). Now also carries the exclusion cascade and `dedup_key`.

All under `/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb/`, gitignored via `*_SENSITIVE`.

## Provenance

- Raw pulls: `death_records_mob_2026-09-07.csv`, `death_records_iam_2026-09-07.csv`,
  `paddock_load_histories_2026-09-07.csv`, `paddock_duration_mob_2026-09-07.csv`,
  `paddock_duration_iam_2026-09-07.csv`, `beta_records_2026-08-26.csv`, all under
  `/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/`.
- The DB owner's own views (used for the exclusion flags):
  `sustainability/flagged_fate_details_2026-09-07.csv`,
  `sustainability/iam_mortality_study_cattle_grazable_paddocks_2026-09-07.csv` (for its
  `PASTURE_STATE_RAW`→`PASTURE_STATE_GROUP` mapping),
  `sustainability/mob_mortality_study_qualifying_farms_2026-09-07.csv`. Pulled by
  `src/agriwebb/pull_sustainability_mortality_views.py`.
- Attribution + gpkg build: `src/agriwebb/build_paddock_deaths.py`, PBS job `178373245.gadi-pbs`
  (smoke test `178373012`).
- Dedup-key discovery and the four data-quality warnings behind the exclusions:
  `output/DEATH_DATA_QUALITY_AUDIT.md`, `src/agriwebb/audit_death_data_quality.py` (job
  `178344092`), `src/agriwebb/test_premortem_moves.py` (jobs `178346488`, `178346996`).
- Cross-source disagreement diagnostic: `src/agriwebb/diagnose_source_disagreement.py`, PBS job
  `178173869.gadi-pbs`.
- Mob disagreement root-cause: `src/agriwebb/diagnose_mob_paddock_disagreement.py`, PBS job
  `178206065.gadi-pbs`.
- Load-histories overlap pattern: `src/agriwebb/diagnose_lh_overlap_pattern.py`, PBS job
  `178206350.gadi-pbs`.
- Paddock-duration ambiguity comparison: `src/agriwebb/diagnose_dur_ambiguity.py`, PBS job
  `178208592.gadi-pbs`.
