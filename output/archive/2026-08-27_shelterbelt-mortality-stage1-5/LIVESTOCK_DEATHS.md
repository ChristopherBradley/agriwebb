# Livestock deaths per beta paddock — what the database can and cannot give us

Scoping exercise for the planned deaths-vs-tree-cover analysis on gadi. Pulled 2026-08-26 by
`src/agriwebb/pull_death_records.py`, scoped to the 114 beta farms in `beta_records_2026-08-26.csv`.

> **CORRECTION (2026-09-03).** The 44.0% mob / 9.8% iam attribution-rate figures below (and
> the "individual-animal stream is effectively unusable" verdict built on them) divide a
> correctly-deduplicated numerator by an un-deduplicated, ~2-9x-inflated denominator — see
> `output/LIVESTOCK_DEATHS_ATTRIBUTION.md` for the full correction. **True rates are ~94.3%
> (mob) and ~88.7% (iam).** The per-paddock death counts and gpkg built from this pipeline were
> already correct (numerator-only bug); only the rate and the "iam is unusable" conclusion need
> correcting. Read the rest of this file with that in mind.

**Verdict: viable, but through the mob records only, and with a real denominator available.**
2,614 paddocks with geometry carry at least one attributable death, against 890 M animal-days of
exposure. The individual-animal stream is effectively unusable for this question (9.8 %
attribution). The binding constraint is not sample size — it is that **cause of death is blank
for 71 % of records**, which is what a shelter hypothesis actually needs.

## What exists

| View | Grain | Rows (beta cohort) | Key fields |
|---|---|---|---|
| `LIVESTOCK_SOURCE.DEATH_RECORD_IAM` | one animal | 6,942 | `FARM_ID`, `ID_IAM`, `OBSERVATION_DATE`, `DISPOSAL_DATE`, `FATE_CODE/DETAILS/REASON` |
| `LIVESTOCK_SOURCE.DEATH_RECORD_MOB` | mob/group | 32,976 raw view rows -- **~2.1x inflated, see note** | as above + `HEAD_COUNT`, `GROUP_FATE_HEAD_COUNT_METHOD` |
| `PADDOCK_SOURCE.PADDOCK_LOAD_HISTORIES` | occupancy span | 2,665,836 | `FARM_ID`, `PADDOCK_ID`, `LIVESTOCK_ID`, `START/END_DATE`, `HEAD_COUNT`, `DAY_COUNT` |

> **CORRECTION (2026-08-26, Stage 3).** `DEATH_RECORD_MOB` fans out in the view: 1,029,275 rows
> nationally for 484,256 distinct `RECORD_ID`s -- exact duplicates with identical timestamps. The
> row and head counts in the table above are raw view rows and are roughly **double** the true
> figures. Deduplicate on `RECORD_ID` before any aggregation. The attribution pipeline already
> did, so the derived per-paddock files and all downstream results are correct.
>
> **CORRECTION (2026-08-26, Stage 3).** The pull requested only `OBSERVATION_DATE` and
> `DISPOSAL_DATE`. The view also carries `CREATION_DATE`, `LATEST_EVENT_DATE` and
> `LAST_MODIFIED_DATE`. `OBSERVATION_DATE` is the farmer's **discovery** date, not a death date;
> `CREATION_DATE` is the entry date (46.7% Mondays). No true death timestamp exists in the schema
> -- this bounds every event-timing analysis. See `output/experiment/EXPERIMENT_RESULT_STAGE3.md`.

`FATE_CODE` is `Dead` on every row in both death views — it is a filter that has already been
applied, not a variable. All rows have `IS_DELETED = false`.

## Neither death view carries a PADDOCK_ID

This is the central structural fact. The paddock has to be recovered by joining
`PADDOCK_LOAD_HISTORIES` on livestock ID and asking which occupancy span contains the death
date. Attribution rates after that join:

| | death records | attributed to a paddock | with geometry | paddocks | farms |
|---|---|---|---|---|---|
| **MOB** | 32,976 | 14,522 (44.0 %) | 14,508 | **2,614** | 66 |
| **IAM** | 6,942 | 680 (9.8 %) | 679 | 350 | 32 |

**Use the mob stream.** IAM is capped at ~10 % because only 710 of 6,942 dead animals appear in
`PADDOCK_LOAD_HISTORIES` at all — individual animals are largely not location-tracked in this
cohort. Attributed mob deaths cover 81,684 head of the 207,555 recorded.

### Two traps in the join, both already hit

1. **Timezones.** `PADDOCK_LOAD_HISTORIES` dates are `TIMESTAMP_TZ` in Australian local time;
   the death views are `TIMESTAMP_NTZ` (naive, already local). Parsing the load dates with
   `utc=True` shifts them back 10 h and silently costs you a day — attribution collapsed from
   44 % to 37.5 % before this was caught. Strip the offset, do not convert it.
2. **Death closes the occupancy span.** For IAM records the death date sits hours *after* the
   window's midnight end (703 of 710 fall after the last window, median 0 days). Compare at day
   resolution, not timestamp resolution, or nearly everything misses.

## The denominator exists — this is the good news

`HEAD_COUNT × DAY_COUNT` from `PADDOCK_LOAD_HISTORIES` gives animal-days of exposure per
paddock, so deaths can be a **rate** rather than a raw count. Without this the analysis would be
confounded by paddocks simply holding more stock for longer.

- 7,205 paddocks with geometry, 106 farms, **890,711,373 animal-days** total
- Median 25,460 animal-days per paddock (IQR 4,923–137,260)
- Coverage grows steeply: 275 paddocks in 2016 → 4,918 in 2024 → 5,623 in 2026.
  **Restrict to ~2021+**; earlier years are a small, non-random slice of farms.
- Deaths per paddock (head, attributed): median 7, IQR 2–27, max 3,223.
  1,190 paddocks have ≥10 head died, 828 have ≥20.

Note `paddock_load_histories` contains spans dated into 2027 (forward-planned moves) — clip to
the analysis window.

## Species: sheep carry the signal

Pulled separately by `pull_species.py` — `PADDOCK_LOAD_HISTORIES.LIVESTOCK_TYPE` is `iam`/`mob`
(individual vs group record), **not** sheep vs cattle. Species lives only on
`ANIMAL_LOAD_PER_PADDOCK_DAILY`.

| main species | paddocks w/ deaths | deaths (head) | animal-days | median rate | median ha |
|---|---|---|---|---|---|
| Sheep | 1,718 | 52,390 | 384 M | 0.078 | 15.4 |
| Cattle | 615 | 5,383 | 58 M | 0.055 | 17.8 |

Sheep dominate the mortality signal ~10:1, which is the right way round for a shelter
hypothesis — off-shears and lambing cold-stress losses are the classic shelterbelt effect.

**Caveat: 1,397 of the 2,333 paddocks ran both species** (`Cattle|Sheep` in `ALL_SPECIES`).
`MAIN_SPECIES` is just whichever contributed more head-days, so a "sheep" paddock may hold
substantial cattle. For a clean species contrast, restrict to the 541 sheep-only and 395
cattle-only paddocks, or model species share continuously rather than as a label.

## Minimum exposure matters more than it looks

The rate distribution has a long tail (max 90.9 deaths/1,000 animal-days) driven entirely by
paddocks with almost no exposure — the top case is 2 deaths over 22 animal-days on a 0.8 ha
paddock. These are not high-mortality paddocks, they are small denominators.

| filter | paddocks | median rate | max rate |
|---|---|---|---|
| none | 2,333 | 0.0716 | 90.9 |
| ≥1,000 animal-days | 2,305 | 0.0698 | 31.6 |
| ≥10,000 animal-days | 2,148 | 0.0627 | 11.8 |
| ≥50,000 animal-days | 1,625 | 0.0527 | 6.4 |

**≥10,000 animal-days keeps 92 % of paddocks and removes the worst artefacts** — a reasonable
default. Note also the paddock size distribution is extremely skewed (median 11.6 ha, max
82,477 ha); area is in the gpkg as `area_ha` and should be a covariate, since large paddocks
both hold more stock and have proportionally less edge-adjacent shelter.

## Cause of death is mostly missing — but this may not matter

For a *direct* exposure-mortality question the field is thin. It is much less of a problem if
the hypothesis is that shelter acts indirectly (nutrition, stress load, disease susceptibility),
in which case all-cause mortality rate is the appropriate outcome and the missing causes are
simply not needed. Recorded causes:

| | attributed records | head |
|---|---|---|
| blank `FATE_DETAILS` | 10,237 (71 %) | 64,301 (79 %) |
| `FATE_REASON` null | 11,217 (77 %) | 66,934 (82 %) |

Keyword counts over the free-text `FATE_DETAILS` on the attributed subset:

| cause | records | head |
|---|---|---|
| lambing / birthing / dystocia | 1,181 | 3,140 |
| disease (OJD, worms, pneumonia, tick) | 487 | 2,444 |
| cast | 196 | 245 |
| flystrike | 136 | 396 |
| **exposure / cold / weather / chill** | **48** | **293** |
| grass tetany | 78 | 123 |
| predation | 22 | 127 |
| missing / bookkeeping artefacts | 131 | 2,019 |

**Only 48 records (293 head) name weather or exposure explicitly** — far too few to support an
*exposure-labelled* outcome, and `FATE_REASON` is a controlled vocabulary
(`Illness`/`Injury`/`Destroyed`/`Unknown`/`NoDiagnosis`/`WildAnimal`/`Ration`/`Transit`) with no
exposure category at all. Use all-cause rate instead.

Also note `missing/bookkeeping` (2,019 head): some "deaths" are data cleanups — *"Historic Culls
cleanup"*, *"Couldnt get them off the system any other way"*, *"THESE ANIMALS WHERE DUPLICATES"*.
These must be excluded, and they are only identifiable from free text.

## What this means for the analysis

If shelter is taken to act indirectly, **all-cause mortality rate per paddock is the primary
outcome** and the missing-cause problem largely dissolves. Three framings, strongest first:

1. **All-cause rate vs tree cover**, sheep-dominant paddocks, ≥10,000 animal-days, with
   `area_ha` and farm as covariates. Farm-level clustering is essential — 66 farms hold 2,333
   paddocks, and management differences between farms will otherwise be read as a tree-cover
   effect.
2. **Cold-stress event windows.** Take all-cause mortality and test whether it spikes after
   cold/wet/windy events (SILO is in this same Snowflake account as `CLIMATE_SOURCE`, not yet
   pulled), and whether that spike is *smaller* in paddocks with more tree cover. This is the
   cleanest causal framing available, because each paddock acts as its own control.
3. **Lambing mortality as a targeted outcome** (1,181 records / 3,140 head). Well-posed and
   established, but small, and only identifiable from free text.

Seasonality in the raw counts is weak — monthly head ranges 4,376 (Apr) to 9,401 (Oct), with no
strong winter peak. Worth knowing up front: it means any exposure effect is not going to fall
out of a simple seasonal comparison, which is an argument for framing 2 over a raw-count
approach.

Still excluded regardless of framing: the `missing/bookkeeping` records above.

## Files for gadi

| file | what |
|---|---|
| `data/derived/agriwebb/deaths_<date>_SENSITIVE.gpkg` | **start here** — paddock polygons, layer `paddock_deaths`, with `deaths_head`, `animal_days`, `deaths_per_1000_animal_days`, `MAIN_SPECIES`, `ALL_SPECIES`, `area_ha`. Second layer `paddock_deaths_no_boundary` holds the 150 point-only paddocks. |
| `data/derived/agriwebb/deaths_per_paddock_<date>_SENSITIVE.csv` | same table, no geometry |
| `data/derived/agriwebb/deaths_attributed_mob_<date>_SENSITIVE.csv` | death-record level, for date-based work (framing 2) |
| `data/raw/agriwebb/paddock_species_<date>.csv` | species composition per paddock |
| `data/raw/agriwebb/paddock_load_histories_<date>.csv` | 2.7 M occupancy spans — needed to recompute exposure over any other window |

Join tree cover on the **geometry**, not on any ID.

## Reproducing

```bash
python3 src/agriwebb/pull_death_records.py    # ~4 min, blocks on a Duo push
```

Queries are slow for a structural reason: these views join AgriWebb's *national* production
tables and only expose the encrypted `FARM_ID` after that join, so a `WHERE FARM_ID IN (...)`
cannot be pushed down — every query scans the national dataset before restricting to our 114
farms. A scoped `LIMIT 3` times out at 30 s on the X-Small warehouse; the full pull takes ~75 s
per query. Do not try to make this faster by adding WHERE clauses.
