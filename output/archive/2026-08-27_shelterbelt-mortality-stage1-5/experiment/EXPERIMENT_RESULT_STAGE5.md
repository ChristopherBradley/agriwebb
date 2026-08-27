# Experiment Result, Stage 5 — Chasing the Lambing-Season Finding

> Follows `EXPERIMENT_RESULT_STAGE4.md`, executing its next step #1 only (steps 2-3 were judged
> not to be genuine next steps and are skipped, per direction). Runs **R078-R081** plus a
> descriptive coverage-gap investigation. All of it from data already on gadi — no new Snowflake
> pull, no Duo push. Date: 2026-08-27.

## Summary

Stage 4 flagged the lambing-season protective finding (R069: RR 0.815, CI 0.692-0.958, p=0.013)
as real but not yet safe to trust beyond its 53%-covered subset, and proposed two checks: does it
strengthen under a sheep/ewe-only restriction, and why is coverage only 53%? Both checks were run.
**Neither is good news for the finding.**

1. **Sheep-only restriction does not strengthen the effect — it erases it.** RR 0.953
   (CI 0.749-1.213, p=0.70) in lambing season, sheep-only, true exposure. No sex/ewe field exists
   anywhere in the schema pulled so far, so "ewe-only" reduces to "sheep-only"; even that weaker
   test moves the point estimate from 0.815 almost all the way back to 1, though n drops to 285
   and the CI is wide enough that this is as consistent with "real effect, now underpowered" as
   with "no effect."
2. **The 53% coverage gap is not a random subsample — it is a hard onboarding-cohort artefact,
   and it changes what R069 can honestly be said to measure.** `ANIMAL_LOAD_PER_PADDOCK_DAILY`
   contains data for **2021-01-01 to 2021-09-01 only** — an 8-month window in a single year,
   verified across all 12.4M rows of the raw pull, despite the pull query having no upper date
   bound (this is a property of the source view, not a pull bug). The death panel this exposure is
   used to normalise runs 2021-01-01 to 2026-08-25 — nearly six years. "Coverage" therefore just
   means "this paddock already existed in AgriWebb before Sept 2021": **99.8% of covered paddocks**
   have occupancy starting before that date, versus **15.2% of uncovered** ones. R069's "TRUE
   monthly exposure" is a single partial-year snapshot applied to a six-year death panel, on an
   early-adopter subsample that also differs from the rest on mortality and stocking intensity.

**Net effect on the standing conclusion: unchanged** — the Stage 1 canopy-mortality association is
still not explained by any of the eight candidates tested across five stages. But **the lambing-
season finding itself is downgraded**: from "real, appropriately caveated" to "not confirmed —
the caveat turned out to be substantive, and the strengthening test came back null." It should not
be reported as a positive result without redoing the exposure calculation on a properly multi-year
panel first.

---

## Part (a): does sheep/ewe-only strengthen the lambing-season effect? (R078-R081)

**No sex field exists in the data pulled for this investigation.** Checked
`DEATH_RECORD_MOB`, `DEATH_RECORD_IAM` (`death_schema_probe.json`) and the
`ANIMAL_LOAD_PER_PADDOCK_DAILY` raw header (`FARM_ID, PADDOCK_ID, SPECIES,
OBSERVATION_TIMESTAMP, HEAD`) — no sex/gender/ewe/ram/wether column anywhere. "Species + sex, if
recorded" therefore collapses to species alone, using the existing `species_pure` label
(paddock's species composition is pure Sheep / pure Cattle / Mixed).

| Run | Label | n | RR | CI | p |
|---|---|---|---|---|---|
| R069 (Stage 4, all species) | lambing season, true exposure | 1,620 | 0.815 | 0.692–0.958 | **0.013** |
| **R078** | **sheep-only**, lambing season, true exposure | 285 | **0.953** | 0.749–1.213 | 0.697 |
| R079 | sheep-only, other months, true exposure | 305 | 1.046 | 0.483–2.264 | 0.910 |
| R080 | sheep-only, formal season interaction | 522 | ratio 0.749 | 0.369–1.523 | 0.425 |

Restricting to the one species where the shelterbelt/lambing mechanism is supposed to apply most
cleanly **moved the estimate toward null, not away from it**. The formal interaction (whether the
cover effect genuinely differs between seasons, within sheep paddocks) is also non-significant,
on a small matched sample (n=522, ~261 paddocks per season). This is the opposite of what a
strengthening check is supposed to show for a real, species-specific biological effect.

As a reproducibility check, the all-species formal interaction from Stage 4's own text
(cited as "ratio 0.934, p=0.70, n=3,081", computed inline and not saved to a script at the time)
was rebuilt as a proper script (R081): **ratio 1.005, CI 0.687–1.470, p=0.981, n=3,042**. Close to
the cited figure and the same qualitative conclusion (non-significant), but not an exact match —
the original number was never saved as a reproducible run, so the small discrepancy can't be
tracked down further. Doesn't change the story either way: both versions say "no confirmed
interaction."

---

## Part (b): why does `ANIMAL_LOAD_PER_PADDOCK_DAILY` cover only 53%? (coverage-gap investigation)

**Root cause found: the source table itself only has an 8-month window of data, from a single
year.** Scanned all 12,419,887 rows of the raw national pull
(`animal_load_per_paddock_daily_2026-08-26.csv`, chunked, no new pull) for
`OBSERVATION_TIMESTAMP`: **100% of rows fall in 2021**, and the latest timestamp in the entire
file is 2021-09-01 00:29:56. The pull query (`pull_exposure_panels.py`) has no upper date bound
(`WHERE OBSERVATION_TIMESTAMP >= '2021-01-01'`) and the pull log records no error or truncation —
this is a property of `PADDOCK_SOURCE.ANIMAL_LOAD_PER_PADDOCK_DAILY` in the warehouse, not a
pipeline bug. (`PADDOCK_LOAD_HISTORIES`, the other exposure table used for the Step-2/3 real
at-risk pool, is unaffected — it spans 2009-2026 and that result stands as reported.)

Two consequences, both bad for R069's current form:

1. **"Coverage" is really "existed before Sept 2021," not "missing at random."**

   | | Occupancy started before 2021-09-01 |
   |---|---|
   | Covered paddocks (n=2,107) | **99.8%** |
   | Uncovered paddocks (n=1,878) | **15.2%** |

   Coverage is a near-deterministic function of onboarding date, not a random gap. It is also a
   farm-level, not paddock-level, split: of 154 properties, 21 are fully covered, 63 fully
   uncovered, 70 mixed — consistent with whole farms coming onto AgriWebb (or onto this
   particular feature) at different times.

2. **Covered paddocks are systematically different, not just older.** Covered paddocks have far
   higher annual exposure (median 142,556 vs 39,492 animal-days, p≈7×10⁻¹²⁸) and far more deaths
   (median 2 vs 0, p≈1×10⁻¹⁰⁴) than uncovered ones — consistent with "early adopters" being
   larger, longer-running operations. Cover itself differs too, modestly but significantly
   (median 18.9 vs 21.9 pp, p=0.0007). Among paddocks confirmed to have real occupancy at all
   (from the Step-2/3 panel — i.e. genuinely at risk, not just never-grazed), the coverage rate is
   still only 53.5%: the missing 47% is not "paddocks that were never grazed," it is "paddocks
   whose real occupancy window doesn't overlap the one 8-month slice this table has."

3. **The exposure itself is structurally truncated, independent of the selection issue.** Because
   the table stops at Sept 1, `animal_days_lambing_true` (nominally Jul-Nov) can in practice only
   ever contain Jul-Aug 2021 data — September, October and November are absent from every
   paddock's "lambing" bucket, for every paddock, regardless of coverage. `animal_days_other_true`
   (nominally Dec-Jun) similarly only ever contains Jan-Jun 2021 (no December). So even the 53%
   that is "covered" is not getting a real Jul-Nov vs Dec-Jun comparison — it's getting a ~2-month
   slice compared against a ~6-month slice, from one year, applied uniformly across a death panel
   that runs 2021-2026.

**Bottom line on the caveat**: Stage 4 asked whether the gap needed to be understood "before
trusting the result beyond that subset." It does, and the answer is not reassuring even *within*
the subset — R069's offset is a single non-representative year's partial-season snapshot, applied
to an early-adopter cohort that is measurably different from the rest of the sample on the exact
variables (mortality, exposure, cover) the model cares about. Combined with (a)'s null result
under sheep-only restriction, **the lambing-season finding is downgraded from "real, caveated" to
"not currently supportable."** A proper redo needs a monthly, multi-year, species-specific
exposure pull (`OBSERVATION_TIMESTAMP` across the full 2021-2026 window this time) before this
result can be reported as a finding rather than an artefact of a truncated table.

---

## Verdict

| Question | Answer |
|---|---|
| Does sheep/ewe-only restriction strengthen the lambing-season effect? | **No** — moves toward null (RR 0.953, p=0.70); no sex data exists to test ewes specifically |
| Does the 53% coverage gap resolve in the finding's favour? | **No** — it's a near-deterministic pre/post-Sept-2021 onboarding split, and the covered cohort differs systematically on mortality and exposure |
| Is R069's "TRUE monthly exposure" what it was described as? | **Not quite** — it's a single 8-month 2021 snapshot, not a genuine multi-year monthly panel; the source table itself ends 2021-09-01 |
| Does this change the Stage 1 canopy-mortality association? | **No** — still unexplained after eight now-refuted/unconfirmed candidates |
| Should R069 still be cited as a genuine finding? | **No, not as currently constructed** — pending a proper multi-year exposure pull |

## Next steps

1. If the lambing-season question is worth pursuing further, it needs a fresh
   `ANIMAL_LOAD_PER_PADDOCK_DAILY` pull without the effective 2021-only restriction, spanning the
   full 2021-2026 death-panel window, before any interpretation of season-specific effects is
   safe. That is a new Snowflake pull (one Duo push) and was not attempted here given the
   session's Duo-availability window.
2. The Stage 1 canopy-mortality association remains the standing, unexplained result after this
   stage — no new candidate is proposed here.
