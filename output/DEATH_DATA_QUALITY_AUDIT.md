# Death-Data Quality: Testing the AgriWebb DB Owner's Warnings Against Our Own Cohort

**Date**: 2026-09-07. **Trigger**: the DB owner's email on paddock-level mortality data quality,
plus the `SUSTAINABILITY` schema views he built (`IAM_MORTALITY_STUDY_*`, `MOB_MORTALITY_STUDY_*`,
`MONTHLY_FARM_DEATH_RATES*` and ~40 more).

**Bottom line**: every warning he raises is real in our data, and one is worse than he implied —
but none of them invalidates this project's existing mortality findings. After implementing all of
them, the wrong-signed cover–mortality association is **stronger, not weaker** (RR/10pp 1.222 →
1.348 on the analysis-ready subset; see "IMPLEMENTED" below). Data quality does not explain this
project's anomaly, and that is now a tested claim rather than an untested assumption. His main
practical contribution is a **ready-made farm-quality filter that keeps 87% of our attributed
deaths**, and a set of views that give us better versions of data-quality measures we were about
to build by hand.

**The most valuable outcome was unplanned**: cross-checking our death counts against his
independently-built farm-month table exposed a **counting bug in our own pipeline** (Section
"External validation"). We were under-counting mob deaths by 13,528 head (12.8%) and mis-handling
the IAM stream entirely. **Fixed 2026-09-07**, together with his record exclusions — the fix had to
ship as one change, because correcting the key alone would have imported a 516-animal "Historic
Culls cleanup" record straight into the death counts.

Sources: `src/agriwebb/audit_death_data_quality.py` (PBS job 178344092),
`output/data-scoping/death_data_quality_audit_2026-09-07.json`,
`src/agriwebb/pull_sustainability_mortality_views.py` (PBS job 178343809, copyq).

## Verdict per warning

| His warning | True in our cohort? | Size | Invalidates our experiments? |
|---|---|---|---|
| 1. Need a small subset of farms with good data | **Yes** | Deaths are extremely concentrated: top 5 of 95 farms = 43% of head, top 20 = 88%. His MOB qualifying list keeps 37/114 beta farms **but 87.2% of attributed head** | **No — it helps.** Adopt his list as a pre-registered cohort filter; it costs 13% of deaths, not the sample |
| 2. "Sick"/"Death pit"/"Lost" paddocks collect dying animals | **Yes, and worse than described** | Paddocks named sick/death/lost hold 8.6% of attributed head; adding yards/laneways/sheds → 21.6%. Includes literal bookkeeping paddocks: "Missing/Returned Stock" (2,309 head), "1 Missing" (1,283), "zzz Lost sheep" (728), "B Dead Box" (188) | **No, but it forces an exclusion rule.** Removing them moves the cover–mortality RR/10pp only 1.222 → 1.204 (p=3e-25). It is a real artefact, not *the* confound |
| 3. Pre-euthanasia moves pollute attribution | **Yes — the clustering is real, the stated mechanism is not** | **18.0% of deaths (20.6% of head) fall on the very day the mob arrived** in the paddock, vs 5.1% of occupancy time — a **3.5× enrichment**. But those deaths do *not* preferentially land in special-purpose paddocks (2.9% vs a 3.4% cohort base rate) | **Yes for paddock-level attribution** — ~1 death in 5 is assigned to a paddock the mob entered that same day, so its location is a coin-flip. Not because of death paddocks |
| 4. Death records that aren't deaths | **Yes — and severe in the IAM stream** | Visible non-death text in mob = ~2,944 head (3.2%), a floor since 67% of head has no text. In IAM it dominates: 45 bulk records (incl. a 516-animal "Historic Culls cleanup") = **81.4% of animal-rows** | **No for mob** (too small to overturn anything). **Yes for any IAM-based analysis**, which must exclude bulk records first |

## Evidence

### The column mapping differs for us

He describes free-text `FATE_REASON`. In our beta cohort `FATE_REASON` is a controlled vocabulary
(illness, unknown, nodiagnosis, destroyed, injury, ration, wildanimal, transit) and the free text
lives in `FATE_DETAILS`. Both were scanned. `FATE_CODE` is `Dead` for 100% of records and
`IS_DELETED` is false for 100% — neither offers any filtering leverage.

Head by free-text class (mob + iam, 92,634 head pre-attribution):

| Class | Head | Share |
|---|---|---|
| blank (no text at all) | 62,653 | 67.6% |
| other (real causes: illness, lambing, injury …) | 24,806 | 26.8% |
| euthanasia | 2,231 | 2.4% |
| lost_missing | 2,397 | 2.6% |
| ration_slaughter | 373 | 0.4% |
| admin_nondeath | 139 | 0.2% |
| transit | 30 | 0.03% |
| attrition_estimate | 5 | 0.005% |

The "monthly attrition" pattern he describes is nearly absent here: only 8 mob records use the
`rate` head-count method (all others are `count`). That practice appears to be a northern-farm
behaviour our beta cohort largely doesn't have — worth confirming against his
`FLAGGED_FATE_DETAILS` view rather than trusting our regex.

**The 67.6% blank share is the real limit.** Any text-based cleaning rule — ours or his — can only
act on a third of the head. This bounds how much warning #4 can ever be resolved by filtering.

### Special-purpose paddocks are real and highly concentrated

Of 88,289 attributed head across 3,004 paddocks (this is the pre-boundary-filter count; the
headline 87,047/2,921 in `LIVESTOCK_DEATHS_ATTRIBUTION.md` drops records resolving outside the
9,283-paddock geometry set):

| Paddock-name class | Paddocks | Head | Share |
|---|---|---|---|
| other | 2,522 | 69,169 | 78.3% |
| yards / laneway / shed / feedlot | 350 | 11,480 | 13.0% |
| lost / stray / holding | 94 | 7,023 | 8.0% |
| death / dead / pit / boneyard | 15 | 499 | 0.6% |
| sick / hospital / cull / quarantine | 12 | 74 | 0.1% |

The top 20 paddocks alone carry 21.5% of all attributed head. The worst offenders are not grazing
paddocks in any sense — they are ledger entries: "Missing/Returned Stock", "1 Missing", "1missing",
"Missing", "X - RV Missing Stock", "zzz Lost sheep". Any paddock-level spatial analysis that
includes them is fitting geography to bookkeeping.

Mortality *rate* confirms it: in the `in_analysis` subset, lost/stray-named paddocks average 0.382
deaths per 1,000 animal-days against 0.072 for ordinary paddocks — 5× higher.

### But this is not the confound behind the wrong-signed cover effect

The load-bearing question is whether these paddocks manufacture the association this project has
now found three times. They do not. Re-fitting an approximation of Stage 1's negative-binomial
cover–mortality model (offset `log(animal_days)`, `log_area` + `log_stocking` controls; an
approximate reproduction of the published spec, not a re-run of it):

| Sample | n | RR per 10pp cover | p |
|---|---|---|---|
| all `in_analysis` | 3,985 | 1.222 | 1.1e-31 |
| excluding special-purpose titles | 3,634 | 1.204 | 3.1e-25 |

A 1.8-point shift in an RR of 1.22. **Superseded by the fuller cascade in "IMPLEMENTED" above**,
which re-runs this on corrected counts and reaches the same conclusion more strongly; this earlier
version is kept because it was the check that justified proceeding. It independently corroborates
the archive's own Stage 2
result, which already refuted the infrastructure-proximity version of this hypothesis, and the
idea review's finding that Stage 1's association survived two direct remoteness-proxy controls
unchanged (R035–R037, R053–R055).

Notable, though: sick/hospital-named paddocks have the **highest** mean cover of any class (1.13
vs 0.68 for ordinary paddocks) — consistent with the archive's "treed homestead/yard" intuition,
just not strong enough to carry the effect.

### Warning #3 tested: deaths cluster hard on movement days, but not into death paddocks

`src/agriwebb/test_premortem_moves.py` (PBS 178346488). For each mob death, days since the mob's
most recent `PADDOCK_DURATION` arrival. The baseline is not "deaths within N days" in isolation —
that is meaningless without knowing how much occupancy time is itself near a move — but the share
of *occupancy days* falling within the same window:

| Window | Share of deaths | Share of death head | Share of occupancy days | Enrichment |
|---|---|---|---|---|
| same day | 18.0% | 20.6% | 5.1% | **3.52×** |
| ≤1 day | 21.4% | 25.3% | 9.8% | **2.19×** |
| ≤3 days | 25.8% | 29.0% | 18.0% | 1.44× |
| ≤7 days | 32.9% | 33.3% | 30.4% | 1.08× |
| ≤14 days | 43.4% | 40.5% | 45.0% | 0.96× |
| ≤30 days | 62.3% | 54.9% | 63.7% | 0.98× |

The effect is sharp and short-lived: 3.5× on the arrival day itself, gone by a week, at or below
baseline after that.

But his stated mechanism is **not** what is driving it. If mobs were being moved to a "Sick" or
"Death pit" paddock to die, post-arrival deaths should land in special-purpose paddocks more often
than usual. They do not — 2.9% for deaths within a day of arrival, against a 3.4% cohort base rate
(and 2.4% for deaths further from a move). Slightly *below* base rate, not above.

Two explanations fit better, and both are already supported elsewhere in this project's history:
mustering and handling on movement day genuinely kills some animals; and moving a mob is when
stock get counted, so it is when missing/dead animals are *discovered* and logged — consistent
with the archive's Stage 2/3 finding that `OBSERVATION_DATE` is a discovery date.

**Either way, the consequence for us is the same and it is the important one**: roughly one death
in five is attributed to a paddock the mob entered that same day, so its paddock assignment is a
coin-flip between origin and destination. Paddock-level mortality analysis should either drop
same-day-arrival deaths or treat their location as censored.

**This is now measured, not inferred.** Among mob deaths both occupancy sources could place:

| | Agree | Disagree | Disagreement rate |
|---|---|---|---|
| death **not** on an arrival day | 10,595 | 473 | 4.3% |
| death **on** the arrival day | 1,462 | 1,007 | **40.8%** |

A 9.6× difference, and same-day arrivals account for **68% of all cross-source disagreements**
(1,007 of 1,480). This meaningfully sharpens `LIVESTOCK_DEATHS_ATTRIBUTION.md`'s existing
root-cause analysis, which traced 84.8% of disagreements to `PADDOCK_LOAD_HISTORIES` being
internally ambiguous on the death date: the deeper reason that ambiguity exists is that the mob
*moved* that day. It also gives a cheap, principled filter — dropping same-day-arrival deaths
removes two-thirds of the disagreement problem without needing to adjudicate between the two
sources at all.

*Caveat*: the occupancy baseline uses completed spans only (`PADDOCK_DURATION` logs only completed
moves), which slightly understates long-tenure occupancy and so, if anything, makes the enrichment
estimate conservative.

### His pasture-state grouping, applied to our cohort

His `PASTURE_STATE_RAW` → `PASTURE_STATE_GROUP` mapping applied to all our paddocks:

| His group | Our paddocks | Our attributed head | Share |
|---|---|---|---|
| grazing | 8,359 | 82,749 | 95.1% |
| yard | 322 | 1,713 | 2.0% |
| pen | 158 | 1,303 | 1.5% |
| feedlot | 63 | 881 | 1.0% |
| laneway | 368 | 400 | 0.5% |
| unmapped (`ConversionZone`, `Rangeland`, `ErosionZone`) | 13 | 1 | ~0% |

Restricting to `grazing` costs only 4.9% of attributed head — much cheaper than the 21.6% our
name-based rule removes. **They are complementary, not redundant**: his structured filter catches
yards/pens/feedlots/laneways, while the worst offenders our name rule catches ("Missing/Returned
Stock", "Above Shed") are labelled `PASTURE_STATE = Grazing` and sail straight through his filter.
Use both.

**One definitional conflict worth flagging**: he classifies `Badland` and `NonAgriculture` as
**grazing**. Our biomass work's corrected mechanism-impossible negative-control stratum (R027)
counted both as *non-vegetated*. Only 52 paddocks in our cohort are affected, against R027's
854-paddock stratum, so this is unlikely to overturn R027's clean null — but R027 was a
pre-registered gate, so the disagreement should be recorded rather than quietly reconciled.

### The "Dead pit" worked example — and why his own filter would miss it

His dead-pit view covers one farm that is also in our cohort, so the two attributions can be laid
side by side. That farm has a paddock literally titled **"Dead pit"**, with
`PASTURE_STATE = NonAgriculture`:

| Paddock | His (reassigned) deaths | Our attributed head |
|---|---|---|
| **Dead pit** | **80** (largest on the farm) | 29 |
| Radkes Nth | 8 | 15 |
| Olive Grove South | 6 | 11 |
| *farm total* | 329 (2021-2026, cattle) | 214 (all years, all species) |

Two things follow, and one of them corrects an assumption made earlier in this document.

**The view does not move deaths out of the dead pit.** His output assigns it *more* deaths than we
do, not fewer. Without the view SQL we cannot tell which direction his "reassign" runs — it may be
identifying deaths that belong to the dead-pit artefact rather than redistributing them away. Do
not assume it is a ready-made fix; it needs the DDL before it can be reused.

**His own grazable filter would not exclude this paddock.** He maps `NonAgriculture` → `grazing`,
so a paddock named "Dead pit" — the single clearest instance of the artefact he warned us about —
passes his `PASTURE_STATE_GROUP` filter untouched. Our name-based rule catches it. This is concrete
evidence for the "use both filters" recommendation, and it is the strongest argument that his
`NonAgriculture` → `grazing` mapping should not be adopted uncritically (see the R027 conflict
above).

### Testing his `FLAGGED_FATE_DETAILS` against our records

`FLAGGED_FATE_DETAILS` is a hand-curated lookup of 2,084 distinct free-text strings, 344 of them
(16.5%) flagged as not-really-deaths. The flagged entries are exactly the classes he described:
"ANIMAL DID NOT DIE, RECONCILIATION", "Animals not seen since 2023, presumed death", "Duplicate
Records.", "Animal slaughtered for Home Kill", "Animals probably sold without EID tags".

Applied to our mob records (pair-deduped, 105,382 head):

| | Records | Head | Share of all mob head |
|---|---|---|---|
| **no free text at all** | 11,381 | 81,257 | **77.1%** — unreachable by any text rule |
| has text, present in his lookup | 1,455 | 5,254 | 5.0% |
| has text, *absent* from his lookup | 3,715 | 18,871 | 17.9% |
| **flagged by him as non-death** | 61 | 625 | **0.59%** |

Two conclusions. First, his authoritative labelling flags **less** of our data than our own regex
did (0.59% vs 3.2%) — on the overlap his labels and mine agree on every record he flags, and my
regex flags 28 extra that he judges legitimate. Our regex was mildly over-inclusive, not
under-inclusive. Second, and more important, **his lookup only reaches 28% of our text-bearing
records** — it was built from his own farm set — and 77% of our mob head has no free text at all.
Text-based cleaning cannot be the main defence for this cohort, his version included.

### Farm concentration and his qualifying list

95 of our 114 beta farms have at least one attributed death. Deaths are heavily concentrated: top
5 farms 43%, top 10 67%, top 20 88% of head. Only 41 farms have ≥100 attributed head.

His qualifying-farm lists intersect our cohort as follows (his `FARM_ID` is the same encrypted hex
as our `ENCRYPTED_FARM_ID`, uppercased — they join directly, no reconciliation needed):

| List | His farms (national) | Ours qualifying | Our head retained |
|---|---|---|---|
| `MOB_MORTALITY_STUDY_QUALIFYING_FARMS` | 1,440 | **37 / 114** | **87.2%** (76,982 of 88,289) |
| `IAM_MORTALITY_STUDY_QUALIFYING_FARMS` | 259 | 13 / 114 | 0.6% |
| either | — | 50 / 95 death-bearing | 87.8% |

The IAM list is near-irrelevant to us (our deaths are ~99% mob-recorded). **The MOB list is the one
to use**, and it is far less costly than his email implies: it removes 58 farms carrying 12.8% of
head. Compare our own hand-built strict filter (≥100 head, <5% suspect text, no special-purpose
paddocks, <10% cross-source disagreement), which leaves only 7 farms / 303 paddocks / 14.8% of
head — his is better calibrated than ours.

**Caveat**: his qualifying criteria are not visible in the data (the views expose only
`FARM_ID`, `REGION_ID`); the logic lives in the view SQL. We should fetch `GET_DDL` for these
views before treating the filter as pre-registered — see Open Items.

## External validation — and the pipeline bug it exposed

`MONTHLY_FARM_DEATH_RATES_MORTALITY_STUDY_MOB` (716,401 rows, 1,440 farms, 2023-01 to 2025-12)
covers **37 of our beta farms** at farm × month × age-class × species × sex × breed granularity,
with `TOTAL_ANIMAL_DAYS` exposure. It is the first independent count of our own outcome variable
this project has ever had.

Comparing farm-month totals for those 37 farms over his window:

| Our dedup rule | Our head | His `DEATH_COUNT` | Agreement |
|---|---|---|---|
| dedup on `RECORD_ID` (current pipeline) | 33,912 | 40,934 | 83.0% of farm-months exact; Spearman 0.977, Pearson 0.816 |
| dedup on (`RECORD_ID`, `ID_MOB`) | **42,633** | 40,934 | — |

We were **17% low**; the corrected key puts us 4% high, which is the expected direction since his
view is restricted to animals inside his cohort definitions and ours is not. Testing
`DISPOSAL_DATE` instead of `OBSERVATION_DATE` changes nothing (81.4% vs 83.0%), so this is not a
date-field mismatch.

**The bug**: `DEATH_RECORD_MOB` does not fan out into *exact* duplicates, as
`agriwebb-death-attribution-dedup-bug` and `build_paddock_deaths.py` both assume. 424 `RECORD_ID`s
span **two or more different `ID_MOB`s carrying different head counts**. Within a
(`RECORD_ID`, `ID_MOB`) pair the head count is always unique (0 of 16,551 pairs vary), so the pair
is the correct key. Deduping on `RECORD_ID` alone keeps one arbitrary mob's row and discards the
rest: **91,854 head counted vs 105,382 actual, a 13,528-head (12.8%) undercount**. The same gap is
present in the 2026-08-26 pull (91,953 vs 105,196), so every number in
`LIVESTOCK_DEATHS_ATTRIBUTION.md` is affected, not just today's.

This also matters for *attribution*, not just counting: a multi-mob death record is currently
attributed via one arbitrary mob's occupancy history. Keyed by pair, each mob's head goes to the
paddock that mob was actually in.

**IAM is a different failure and must not get the same fix blindly.** Its 6,978 rows are all
distinct on (`RECORD_ID`, `ID_IAM`) — they are not duplicates at all, they are one row per animal.
780 `RECORD_ID`s cover 6,944 distinct animals. But the large records are exactly the administrative
artefacts he warned about:

| Observation date | Fate text | Animals |
|---|---|---|
| 2026-08-17 | "Historic Culls cleanup" | 516 |
| 2025-01-01 04:13–05:40 (six records) | *(blank)* | ~500 each |
| 2025-03-04 | *(blank)* | 409 |

Six ~500-animal records timestamped within 90 minutes on New Year's Day is a bulk data migration,
not mortality. In total **45 records cover ≥20 animals each and account for 81.4% of all IAM
animal-rows**. Our current `RECORD_ID` dedup accidentally suppresses these to 1 head each — it
hides the problem rather than solving it, and "fixing" the dedup without excluding them would
inject thousands of fake deaths.

The mob side has milder versions of the same thing ("MIssing at end of shearing", 37 mobs, 341
head) alongside genuine multi-mob events ("Bushfire", 13 mobs, 480 head) — which is precisely why
the exclusion rule should come from his `FLAGGED_FATE_DETAILS` rather than our judgement.

## GET_DDL findings (2026-09-08) — the SQL behind five views, and two corrections

The DB owner also shared two Snowflake Workspaces links (a personal exploratory workspace, and a
notebook `FORAGECASTER_PROD.SUSTAINABILITY.Cohort_centric_views_explainer` explaining his
pipeline). Neither is reachable from this environment — `app.snowflake.com` is an authenticated
SPA with no accessible content without a browser login session, and `SHOW NOTEBOOKS IN SCHEMA
FORAGECASTER_PROD.SUSTAINABILITY` found no notebook object there (0 results) — so the notebook
isn't a queryable schema object, at least not under that name. **Getting the actual notebook
content still needs him to export/share it directly.**

What *did* work, bundled into the same session: `GET_DDL` for the five views this project had been
treating as black boxes (`src/agriwebb/fetch_owner_notebook_and_ddl.py`, PBS 178415283,
`output/data-scoping/sustainability_view_ddl_2026-09-08.sql`). This resolved real open questions
and corrects two things stated earlier in this document.

**Qualifying-farm criteria, now exact** (both MOB and IAM views share the same three-part test):
farm is in `GLOBAL_FARMS` with `COUNTRY = 'AU'`; has death records in **each of 2023, 2024, and
2025** (all three years present, not just "some" data); has `PADDOCK_LOAD_HISTORIES` stays starting
in each of those three years. **This is a continuity/completeness filter, not an accuracy filter**
— it says nothing about whether a qualifying farm's records are free of the four warnings above,
only that the farm has been active and reporting continuously for three full years. That is a
better-founded reading of why the cover–mortality association was *strongest* on this subset
(RR/10pp 1.348, [[agriwebb-cover-mortality-survives-cleaning]]) than "cleaning strengthens the
effect" — a data-continuity filter and a data-accuracy filter are different things, and this result
speaks to the former. Also note the window is **2023-2025 only**; the qualifying flag says nothing
about a farm's earlier (pre-2023) or later record continuity.

**`FLAGGED_FATE_DETAILS` semantics confirmed exactly as used**: "deduplicated fate details that
have been manually assessed as representing a 'real' mortality event occurring in the month of the
record, versus an administrative entry, animal missing for a long time (can't be confident of month
of death) etc." `FLAGGED = 1` means *not* trustworthy for a monthly/paddock signal — exactly the
direction `flag_text()` already assumed.

**Correction — the dead-pit reassignment does move deaths OUT of the dead pit, on a threshold**,
contrary to what this document said earlier ("we cannot tell which direction it runs"). Now that
the SQL is visible: it identifies one specific, hardcoded paddock ID
(`9644B3724C24982FBF62227C24121B518B0F52EC62A5544B8BF7757E1F63EB54` — the exact "Dead pit" paddock
from the worked example above) and one specific, hardcoded `FARM_ID`. If an animal's stay in that
paddock was shorter than a `REASSIGNMENT_THRESHOLD_DAYS` parameter (currently **7 days**, called out
in the SQL as configurable) and it has a recorded previous paddock, the death is reassigned to that
previous paddock; otherwise (including animals with no earlier paddock at all) it stays put. So the
view *does* try to undo the artefact — the 80-vs-29 gap noted earlier isn't evidence it doesn't;
it's more likely explained by three scope differences this DDL also reveals: this view is
**IAM-only** (our 29 was mob+iam combined), covers a **longer window** (2021-05 to 2026-08 vs
whatever our current pull spans), and gives every unmatched death an explicit
`UNKNOWN_PADDOCK_AT_DEATH` sentinel rather than dropping it, so no death is silently lost. **Not a
general rule regardless**: it is single-farm, single-paddock, hand-tuned SQL, not a reusable
function — reapplying this pattern project-wide would need writing an equivalent query per
farm/dead-pit-paddock pair, which he hasn't done.

Two more implementation details worth carrying over: (1) the join from death timestamp to paddock
stay uses **inclusive `<=` on the stay end**, with an explicit comment that strict `<` left ~95% of
deaths unattributed because stays are commonly closed exactly on the death date — `build_paddock_deaths.py`
already uses inclusive bounds on both ends, so this project isn't exposed to that failure mode, but
it's good confirmation the choice was right. (2) A cohort-matching design detail: `NULL`
breed/sex/species are coalesced to the literal string `'Unrecorded'`, not `'Unknown'`, specifically
because `'Unknown'` already exists as a real recorded value in the source data — worth reusing if
this project ever joins on those fields.

**Correction — `IAM_MORTALITY_STUDY_CATTLE_GRAZABLE_PADDOCKS` is far narrower than "his answer to
the yards/laneways problem" implied.** The DDL's own comment is explicit: in scope only if
"IAM cattle grazed it... at any point in the study window"; **"paddocks grazed only by MOB
livestock, only by sheep, or only by unrecorded-species livestock are out of scope" by design**.
Our beta cohort's death population under his IAM-qualifying farms is **97.6% sheep** (1,608 cattle
vs 39,326 sheep, from `MONTHLY_FARM_DEATH_RATES_MORTALITY_STUDY`), and 99% mob-recorded overall —
so this view was never going to cover more than a sliver of our data, by explicit construction, not
because of some gap in his coverage. It is also scoped to `IAM_MORTALITY_STUDY_QUALIFYING_FARMS_dev`
(a 260-farm list, one farm different from the 259-farm production list — verified locally, same 13
beta farms qualify either way, so this particular scoping choice doesn't change anything we
concluded from it). Its `pasture_state_group` mapping is a 4-category explicit exclusion
(yard/pen/feedlot/laneway) with **everything else, including values he hasn't enumerated, folded
into `grazing` by his own stated design** ("Unknown/future pasture_state values are folded into the
grazing group by default; this is the safer direction") — so the `Badland`/`NonAgriculture` →
`grazing` mapping that conflicts with our R027 stratum isn't a considered domain judgement to
disagree with, it's an acknowledged conservative default. Recommendation 2's "use both filters"
advice stands, but for a different reason than originally stated: his filter was never meant to be
a general non-grazing detector for our species/tracking mix.

**New schema surfaced, not previously known to this project**: `FARM_SOURCE.GLOBAL_FARMS`,
`PADDOCK_SOURCE.GLOBAL_PADDOCKS` (carries `landsize_ha` **and** `arablelandsize_ha` — he uses the
former deliberately, reasoning that "arable area can substantially under-represent grazable land
where pasture covers timbered or unimproved country"), and `LIVESTOCK_SOURCE.CHARACTERISTICS_IAM`
(`BIRTH_DATE`, `BREED`, `SEX`, `SPECIES`, `LAST_MODIFIED_DATE`, keyed by `FARM_ID`/`ID_IAM`) — a
per-animal characteristics table this project hadn't identified, offering birth date/breed/sex at
the individual level. These are national base tables, not beta-scoped views.

**New operational fact for `PADDOCK_LOAD_HISTORIES`**: `LOAD_MJ_PER_DAY` (a column this project
already had access to but never used) is recorded **per animal, not per mob** — "multiply by
`head_count`... this is a no-op for IAM rows (`head_count=1`) but materially changes MOB
aggregations." Anything in this project that ever sums MJ-based energy demand from that table for
mob records needs this multiplication; nothing done so far has used the column, so nothing needs
correcting today, but it would be a live trap for any future stocking-rate/energy-demand work.

## What his views give us

Pulled to `/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/sustainability/` — **complete: 52/52
objects (32 views, 20 tables), 62,640,544 rows, 12 GB, in 75 minutes on one Duo push, with zero
failures and zero cap-truncations**. Inventory + per-view column schema in
`output/data-scoping/sustainability_pull_log_2026-09-07.json`. The schema is substantially richer
than his email or the screenshot showed. Most relevant:

- **`FLAGGED_FATE_DETAILS`** — his own record-level bad-text classification. Supersedes our regex
  and, unlike ours, is authored by someone who has read the national free-text corpus.
- **`MONTHLY_DEATHS_PER_PADDOCK_ACLAND_DEADPIT_REASSIGN`** — **not a general rule**: a single-farm
  worked example (1 farm, 48 paddocks, 329 deaths, 2021-05 to 2026-08). The reassignment *logic*
  lives in the view SQL, not the data. Usefully, that farm **is one of ours**, so it works as a
  validation case — see below.
- **`MONTHLY_FARM_DEATH_RATES_*`, `YEARLY_FARM_DEATH_RATES_*`** — farm-level rates. The fact that
  his study settled at farm-month/farm-year granularity is itself a signal about what he thinks
  paddock-level data can bear.
- **`MONTHLY_PADDOCK_DEATH_RATES_REGION_3030`, `YEARLY_PADDOCK_DEATH_RATES_REGION_3030`** — he
  *did* build paddock-level rates, scoped to one region. Worth checking whether region 3030
  overlaps our beta cohort.
- **`IAM_MORTALITY_STUDY_CATTLE_GRAZABLE_PADDOCKS`** — his answer to the yards/laneways problem.
  It covers only 527 of our paddocks directly (it is scoped to his IAM farm set), but the useful
  part is portable: a `PASTURE_STATE_RAW` → `PASTURE_STATE_GROUP` mapping we can apply to our whole
  cohort. See below — it is **complementary to, not a replacement for, the name-based rule**.
- **`MONTHLY_FARM_EXPOSURE`** (1.17M rows, 3,232 farms, **37 of ours**, 2015-01 to 2025-12, cattle
  + sheep) — `TOTAL_ANIMAL_DAYS` / `AVERAGE_HEAD_COUNT` / `UNIQUE_HEAD_COUNT` by farm × month ×
  age-class × sex × breed. Directly relevant to the Idea 4 lambing redo, which exists because
  Stage 5's denominator (`ANIMAL_LOAD_PER_PADDOCK_DAILY`) covered only 8 months of 2021. This spans
  11 years. **But it is farm-level**, so it does not replace Idea 4's planned paddock-level rebuild
  from `PADDOCK_LOAD_HISTORIES` — it is an independent check on that rebuild, plus something
  `PADDOCK_LOAD_HISTORIES` genuinely lacks: an `AGE_CLASS` split, which a lambing analysis wants.
- **`AW_ACTIVE_FARMS_THI`, `AW_ACTIVE_FARMS_THI_SEVERITY`** — a ready-made THI product (16.4M rows,
  2.1 GB, daily from 2016): `FARM_ID, DATE, MAX_TEMP, MIN_TEMP, RH_TMAX, RH_TMIN, MAX_TEMP_THI,
  MIN_TEMP_THI`. Idea 3 planned to compute exactly this by hand from `AW_PADDOCKS_CLIMATE`. Note it
  is **farm-level, not paddock-level** — fine for a weather-driven exposure (our paddock climate is
  interpolated from the same grid anyway), but it does mean no within-farm exposure contrast.
  Beta-farm coverage not yet checked (needs a PBS pass at this size).
- **`FARM_WATER_METRICS`, `PADDOCK_WATER_METRICS`** — water-point metrics, an entirely new
  covariate class this project has never had, and a plausible mortality confound.

## Implications for the planned experiments

**Idea 2 (three-pipeline triangulation) — helped, not threatened.** It does not use mortality as a
temporal outcome, so warnings #3 and #4 largely miss it. More usefully, the idea review's item 4
objected that "remoteness/monitoring quality" had already been tested twice and survived
(R035–R037, R053–R055). `FLAGGED_FATE_DETAILS` is a *record-level data-quality* axis, not another
remoteness proxy — it is the independent fourth axis that objection was asking for.

**Idea 3 (hardened heat-stress case-crossover) — most exposed.** It depends on death *timing* at
*paddock* resolution, which is exactly what warnings #3 and #4 attack. It should not run until the
qualifying-farm filter and `FLAGGED_FATE_DETAILS` exclusions are applied, and its
mechanism-impossible negative-control stratum should use his grazable-paddock definition rather
than our `PASTURE_STATE` guess.

**Idea 4 (lambing-season redo) — helped.** `MONTHLY_FARM_EXPOSURE` and the density views are an
independent check on the exposure denominator whose breakage caused the original downgrade.

**Idea 5 (cause-specific negative control via `FATE_DETAILS`) — re-scoped.** Our own audit puts a
hard bound on it: 67.6% of head has no text. His `FLAGGED_FATE_DETAILS` should replace our keyword
classification, and the idea's feasibility should be re-rated against the blank-text share.

**Nothing here reopens the biomass work.** Warnings #1–#4 are all mortality-record issues; the
three-times-gated tree-cover×biomass result does not depend on death records at all.

## IMPLEMENTED 2026-09-07 — outcome

Recommendations 0, 1, 2, 2b and 4 are now in `build_paddock_deaths.py` (PBS 178373245, smoke test
178373012 first). Recommendation 3's sensitivity check has been re-run on the corrected data
(below); recommendation 5 was a "do not do", and nothing was done.

**Corrected headline numbers** (`output/LIVESTOCK_DEATHS_ATTRIBUTION.md` updated throughout):

| Stage | Paddocks | Head |
|---|---|---|
| Previously published | 2,921 | 87,047 |
| **Corrected raw** (pair key) | **2,985** | **106,070** (+21.9%) |
| − record-level exclusions | 2,652 | 80,038 |
| − paddock exclusions (318 bookkeeping, 911 non-grazing) − non-qualifying farms | — | — |
| **Analysis-ready** (`analysis_ready` column) | **1,792** | **57,061** |

Record-level exclusions remove 8,164 events / 26,379 head (24.6%): same-day-move 2,576 events
(17,259 head), bulk IAM 5,175, flagged text 986 (4,797 head).

### The association does not just survive the cleaning — it strengthens

Recommendation 3, re-run against the corrected counts rather than the broken ones
(`src/agriwebb/test_cover_sensitivity_clean.py`, PBS 178373394):

| Sample | n | Deaths | RR per 10pp cover | p |
|---|---|---|---|---|
| 1. archive counts (old `RECORD_ID` dedup) | 3,985 | 51,609 | 1.222 | 1.1e-31 |
| 2. corrected counts (pair key) | 3,985 | 93,320 | 1.144 | 4.4e-17 |
| 3. + record-level exclusions | 3,985 | 73,273 | 1.220 | 1.7e-34 |
| 4. + paddock exclusions | 3,908 | 65,752 | 1.217 | 3.8e-33 |
| 5. + qualifying farms (**analysis-ready**) | 2,521 | 54,317 | **1.348** | 1.2e-51 |

Read the differences, not the levels (this is an approximate reproduction of Stage 1's spec, with
exposure and `cover_pp10` taken unchanged from the archived analysis table — only the death counts
and sample change).

The pattern is coherent and it closes the question this audit opened. Correcting the key alone
(row 2) *attenuates* the association, because it admits the bulk administrative records and
same-day-move deaths, which are noise with respect to cover. Removing exactly those (row 3)
restores it. Paddock-level exclusions barely move it (row 4). On the cleanest subset the
association is **stronger than originally published**, not weaker.

**So: data quality does not explain this project's wrong-signed cover-mortality finding.** Four
independent warnings from the person who knows this data best, each confirmed as real, and the
anomaly is untouched by all of them.

*One caveat on row 5*: its sample is smaller and farm-selected (2,521 vs 3,985 paddocks), so the
jump from 1.217 to 1.348 is confounded with *which farms* qualify — it should not be read as
"cleaning strengthens the effect" so much as "the effect is at least as strong on the farms with
the best data." Rows 2-4, which hold the sample fixed, are the cleaner comparison.

## Recommended changes

0. ✅ **DONE.** **Fix the dedup key, and fix it together with a bulk-record exclusion.** Switch
   `build_paddock_deaths.py` from `drop_duplicates(subset=["RECORD_ID"])` to the
   (`RECORD_ID`, `ID_MOB`) / (`RECORD_ID`, `ID_IAM`) pair, attribute each pair to its own mob's
   paddock, and exclude bulk administrative records in the same change. Doing only the first half
   would add ~5,700 fake IAM deaths. This invalidates the headline counts in
   `LIVESTOCK_DEATHS_ATTRIBUTION.md` (87,047 head) and the `agriwebb-death-attribution-dedup-bug`
   memory until re-run. *Implemented 2026-09-07; `LIVESTOCK_DEATHS_ATTRIBUTION.md` re-run and updated.*
1. ✅ **DONE** (as the `qualifying_farm` flag, not a hard filter, so it stays explicit). **Adopt `MOB_MORTALITY_STUDY_QUALIFYING_FARMS` as a pre-registered cohort filter** for any
   future mortality analysis (37 farms, 87.2% of head). Pre-register it *before* fitting, so it
   cannot be read as a post-hoc sample choice.
2. ✅ **DONE** (`excl_bookkeeping` + `excl_nongrazing`; his reassignment logic not reused — see the Dead pit section). **Exclude the bookkeeping paddocks.** At minimum drop the
   "Missing"/"Lost"/"Dead Box" class outright — these are not locations. Prefer his
   `..._DEADPIT_REASSIGN` logic if it holds up on inspection. Apply **both** filters: his
   `PASTURE_STATE_GROUP == 'grazing'` (costs 4.9% of head) *and* the name-based rule, since the
   worst bookkeeping paddocks are labelled `Grazing` and pass his filter untouched.
2b. ✅ **DONE** (`excl_same_day_move`). **Drop or censor same-day-arrival deaths** in any paddock-level analysis — ~20% of head, with
   a coin-flip paddock assignment (see Warning #3 above). This is a new exclusion criterion that
   none of this project's five archived stages applied.
3. ✅ **DONE, and superseded by a better version** — re-run on the corrected data (see "IMPLEMENTED" above): the association survives the full cascade and is strongest on the analysis-ready subset. **Report that, not the old 1.222 → 1.204 figure.** It converts "we
   didn't consider data quality" into "we tested it and it doesn't explain the result" — which is
   a stronger position than the archive currently claims.
4. ✅ **DONE** (`flag_text()` defers to his label where he has one, falls back to our regex where he doesn't). **Use his quality artefacts alongside ours, not instead of them.** `FLAGGED_FATE_DETAILS` is
   authoritative where it reaches, but covers only 28% of our text-bearing records and flags 0.59%
   of head; his `PASTURE_STATE_GROUP` filter would keep a paddock named "Dead pit". Neither
   replaces the name-based rule. Where our regex disagrees with his labels, defer to his.
5. ✅ **Observed** — no Stage 1 re-run was done. **Do not treat any of this as a reason to re-run Stage 1.** The idea report already eliminated
   that re-run; this audit strengthens rather than weakens the reason.

## Open items

- **Fetch `GET_DDL` for the qualifying-farms, `FLAGGED_FATE_DETAILS` and `..._DEADPIT_REASSIGN`
  views.** We can use his outputs now, but cannot pre-register criteria we cannot read. This is a
  cheap metadata-only query — but it needs a second Duo push, so it should be bundled with whatever
  the next Snowflake session is rather than spent on its own.
- ~~**Warning #3 (pre-euthanasia moves) remains untested.**~~ **Done** — see the section above.
  The movement-day clustering is real (3.5×) but is not explained by death paddocks; the actionable
  consequence is the ~20% of head whose paddock assignment is a coin-flip.
- ~~**Check whether region 3030 overlaps our beta cohort**~~ — **done, it does not**: the region-3030
  farm-rate views cover 37 and 48 farms respectively, of which exactly **1** is a beta farm. His
  paddock-level rate views are therefore a *method reference* (how he computes paddock-level rates
  and what he excludes), not a data source for our cohort. Worth noting they span 2020-01 to
  2026-02, a longer window than the study views' 2023-2025.
