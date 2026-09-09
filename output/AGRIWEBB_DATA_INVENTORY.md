# AgriWebb Data Inventory — Tables, Views, and Known Issues

> Snowflake account `pawhkoa-mp20061` (`FORAGECASTER_PROD`, role `FORAGECASTER_RESEARCHER`,
> **read-only** — no INSERT/CREATE, even session-scoped temp objects), user `ANU_CHRISTOPHER`.
> 33 schemas total; `LIVESTOCK_SOURCE` (69 views) and `PADDOCK_SOURCE` (32 views) are the two this
> project has ever queried. Full view lists cached in
> `output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/death_schema_probe.json`.
> This inventory covers what's been pulled/probed across both the archived mortality investigation
> (2026-08-26/27) and the current pasture-biomass investigation (2026-08-29/30) — not the full
> 101-view catalogue.
>
> Row counts below are for the **beta cohort scoped to this project's ~9,471 known paddocks**
> (`beta_records_2026-08-26.csv`, `ENCRYPTED_PADDOCK_ID`), not full national table sizes, unless
> marked "national."

## 1. Currently Pulled and In Active Use

### Pasture biomass / satellite retrieval
| Table/View | Local file | Rows | Columns |
|---|---|---|---|
| `PADDOCK_SOURCE.CIBO_HISTORICAL_TSDM_80X80_V3` | `output/experiment/data/cibo_tsdm_v3_beta.parquet` | 6,310,475 | `RASTER_ID, ENCRYPTED_FARM_ID, GEO_STATE, REGION_ID, ENCRYPTED_PADDOCK_ID, OBSERVATION_DATE, SUM_TSDM, COUNT_VALID_TSDM, COUNT_ZERO_TSDM, MEAN_TSDM, SUM_GREEN_TSDM, COUNT_VALID_GREEN_TSDM, COUNT_ZERO_GREEN_TSDM, MEAN_GREEN_TSDM, SUM_DRY_TSDM, COUNT_VALID_DRY_TSDM, COUNT_ZERO_DRY_TSDM, MEAN_DRY_TSDM, SUM_BARE, MEAN_BARE, SUM_GREEN, SUM_NON_GREEN, MEAN_GREEN, MEAN_NON_GREEN, COUNT_VALID_FC, COUNT_ZERO_FC` (26 cols; view also has `FILE_NAME`, `FILE_LAST_MODIFIED_DATE`, not pulled) |
| `PADDOCK_SOURCE.FEED_ON_OFFER_RECORD` | `output/experiment/data/feed_on_offer_record_beta.parquet` | 891,560 | `FARM_ID, PADDOCK_ID, VERSION, CREATION_DATE, LAST_MODIFIED_DATE, OBSERVATION_DATE, SOURCE, FEED_ON_OFFER_KGDM_HA` |
| `PADDOCK_SOURCE.PASTURE_GROWTH_RATE_RECORD` | `output/experiment/data/pasture_growth_rate_record_beta.parquet` | 9,774 | `FARM_ID, PADDOCK_ID, VERSION, CREATION_DATE, LAST_MODIFIED_DATE, LATEST_EVENT_DATE, OBSERVATION_DATE, PASTURE_GROWTH_RATE_KGDM_HA_DAY` |
| `PADDOCK_SOURCE.PLANT_COMPOSITION_SPAN` | `output/experiment/data/plant_composition_span_beta.parquet` | 756 | `FARM_ID, PADDOCK_ID, START_DATE, END_DATE, MIX_ID, MIX_NAME, PLANT_ID, PLANT_NAME, COVERAGE_PERCENTAGE, DMD, CP, NDF` |

**Issues:**
- **CIBO is a zonal statistic, not pixel data.** Confirmed from the schema probe's own `FILE_NAME`
  metadata: `.../zonal_stats_tsdm_polygon_all_au_*.csv`. CIBO's own pipeline aggregates the
  underlying 80m raster to one row per paddock per date *before* it reaches Snowflake — there is
  no pixel-level TSDM/fractional-cover available from this source at any resolution, for any
  paddock. Rules out any within-paddock spatial analysis (e.g. distance-to-canopy on the outcome
  itself) using this table.
- **BINARY vs TEXT join-key trap.** `CIBO_HISTORICAL_TSDM_80X80_V3.ENCRYPTED_PADDOCK_ID` is
  `BINARY`; the older non-`_V3` table has it as `TEXT`. Filter with
  `HEX_ENCODE(ENCRYPTED_PADDOCK_ID)` against upper-cased local hex strings (Snowflake's
  `HEX_ENCODE` defaults to uppercase, case=1) — confirmed via B0.1's join-key gate (92/100 sample
  IDs matched after this fix; 0/100 before it).
- **`FEED_ON_OFFER_RECORD` may be circular** as a TSDM validation comparator — check its `SOURCE`
  column before trusting agreement with CIBO (R016, not yet run); it may itself be
  satellite-derived rather than independent ground truth.

### Livestock stocking / load
| Table/View | Local file | Rows | Columns |
|---|---|---|---|
| `PADDOCK_SOURCE.PADDOCK_LOAD_HISTORIES` | `output/experiment/data/paddock_load_histories_beta.parquet` | 2,667,753 | `FARM_ID, PADDOCK_ID, START_DATE, END_DATE, DAY_COUNT, HEAD_COUNT, LIVESTOCK_ID, LIVESTOCK_TYPE, LOAD_MJ_PER_DAY, LOAD_CHANGE_MJ_PER_DAY` |
| *(same table, older archived pull)* | `/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/paddock_load_histories_2026-08-26.csv` | 2,665,836 | `FARM_ID, PADDOCK_ID, LIVESTOCK_ID, LIVESTOCK_TYPE, HEAD_COUNT, START_DATE, END_DATE, DAY_COUNT` (missing the two `LOAD_MJ_PER_DAY`/`LOAD_CHANGE_MJ_PER_DAY` cols; `PADDOCK_ID` already decrypted/plain vs. the new pull's re-encrypted hex) |

**Issue — this table was pulled twice, wastefully.** The 2026-08-26 archived pull already had
near-identical coverage; the fresh 2026-08-30 pull (needed for R011's stocking-rate placebo and
B0.4(b)'s never-stocked stratum) spent an avoidable Duo push. **Check
`/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/` for an existing pull before requesting a new
Snowflake connection for any table** — see `[[agriwebb-duo-discipline]]`.

### Climate
| Table/View | Local file | Rows | Columns pulled |
|---|---|---|---|
| `PADDOCK_SOURCE.AW_PADDOCKS_CLIMATE` | `/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb/aw_paddocks_climate_2026-08-26.csv` | 120,334,992 (**national**, all AgriWebb paddocks, not beta-scoped) | `FARM_ID, PADDOCK_ID, DATE, DAILY_RAIN, MAX_TEMP, MIN_TEMP, RH_TMIN, RH_TMAX` — **8 of the view's 20 columns** |

**Issue — this pull is missing PET/radiation entirely.** The full view also has `EVAP_PAN,
RADIATION, VP, VP_DEFICIT, EVAP_SYN, EVAP_MORTON_LAKE, ET_SHORT_CROP, ET_TALL_CROP,
ET_MORTON_ACTUAL, ET_MORTON_POTENTIAL, ET_MORTON_WET, MSLP` — any of which would have made SPEI-3/6
computation direct (no Hargreaves PET estimation needed). `EXPERIMENT_PLAN.md` originally assumed
SPEI was "already local" based on the view's full schema being documented in memory, without
checking what this *specific pull* actually selected — corrected 2026-08-30, see
`[[verify-load-bearing-facts]]`. If a future session needs PET/evap data, a **fresh national pull
with the full column list** would be far more valuable than the temperature-only workaround
(`compute_climate_balance_block0.py`) built this session.
**Also**: this file's `PADDOCK_ID`/`FARM_ID` are lower-case hex matching `beta_records`'
`ENCRYPTED_PADDOCK_ID`/`ENCRYPTED_FARM_ID` — not the plain-UUID columns.

### Paddock metadata / geometry
| Table/View | Local file | Rows | Columns |
|---|---|---|---|
| `PADDOCK_SOURCE.BETA_PADDOCKS` | `beta_records_2026-08-26.csv` | 9,471 | Pulled subset: `FARM_ID, ENCRYPTED_FARM_ID, PADDOCK_ID, ENCRYPTED_PADDOCK_ID, TITLE, CROP_TYPE, PASTURE_STATE, LATITUDE, LONGITUDE, CREATION_DATE, LAST_MODIFIED_DATE, WKT`. Full view also has `ARABLELANDSIZE_HA, LANDSIZE_HA, AREA_DATE` (not pulled locally, though `AREA_DATE` appears in the older `beta_paddocks_history` pull) |
| *(history snapshot)* | `beta_paddocks_history_2026-08-24.csv` | 21,450 | Same core columns + `AREA_DATE`; multiple snapshot rows per paddock (history table, not 1:1 with paddocks) |

**Issues:**
- **191/9,471 paddocks have null `WKT`** (no usable geometry) — excluded from any spatial join
  (e.g. `compute_canopy_distance_zones.py`).
- **One paddock has a corrupt `LONGITUDE` of 23.29** (should be ~113–154 for Australia) — a
  single-row data error, not yet excluded anywhere; worth filtering before any spatial or
  distance-based work if not already dropped incidentally by other joins.
- `PASTURE_STATE` has 15 distinct values beyond `Grazing`/`Cropping` (`Vegetation, Laneway, Yard,
  Pen, Hay, Feedlot, NonAgriculture, RestorationZone, Wetland, ConversionZone, Rangeland,
  Badland, ErosionZone, Erosion_zone` — note `ErosionZone` and `Erosion_zone` both exist,
  inconsistent casing/naming, 1 row each).

### Cover / terrain (external, not Snowflake — cached from archived investigation)
| Source | Local file | Rows | Columns |
|---|---|---|---|
| Meta DINOv3 Global Canopy Height v2 (1.19m, EPSG:3857, uint8 height in metres) | `/scratch/xe2/cb8590/Global_Canopy_Height_v2/*.tif` (213,109 global tiles) + zonal extract `output/archive/.../cover_canopy_height_v2_interior.csv` | 7,018 (of 9,471) | `PADDOCK_ID, px_total, cover_1m, cover_2m, cover_3m, cover_5m, mean_height_m` (interior); a `_buf100m` variant also exists |
| `PADDOCK_SOURCE.BETA_PADDOCK_TERRAIN` (Snowflake) | Embedded in `output/archive/.../analysis_table_v2.parquet` (`ZS_*` cols); not pulled as a standalone file | ~6,792 (join coverage) | Full view: `PADDOCK_ID, ENCRYPTED_PADDOCK_ID_HEX, FARM_ID, TITLE, CROP_TYPE, PASTURE_STATE, LANDSIZE_HA, LATITUDE, LONGITUDE, AREA_HA, CELL_COUNT, ZS_HLI, ZS_PDIR, ZS_SLOPE_MEAN, ZS_STEEP_FRAC, ZS_ASPECT_MEAN, ZS_CONCENTR, ZS_EQUATORWARD, ZS_ELEV_MEAN, ZS_RELIEF, ZS_ASP_BIN00..11, ZS_ASPECT_CLASS` |
| **NEW 2026-08-30**, canopy-distance zones (same Global Canopy Height v2 source) | `output/experiment/data/paddock_canopy_distance_zones.parquet` (in progress) | up to 9,280 (paddocks with valid WKT) | `PADDOCK_ID, n_px_total, n_px_canopy, pct_canopy, pct_b_0_20, pct_b_20_40, pct_b_40_80, pct_b_80_160, pct_b_160_plus, n_tiles` |

**Issues:**
- **2,453 beta paddocks (9,471 − 7,018) have no cover data** — silently dropped by an inner/left
  join wherever `cover_pp10` is used; not yet quantified whether these are systematically
  different paddocks (e.g. newer, smaller, or in a region the CHM tile set didn't cover).
- **A sibling national tree-cover source, `Nick_Aus_treecover_10m`, looks like it should work but
  doesn't** — despite being named for national coverage, a direct test hit 0/20 on these exact
  paddocks (sparse/scattered tiles, not a wall-to-wall mosaic). Global Canopy Height v2 is the
  proven-working source; don't reach for `Nick_Aus_treecover_10m` without re-verifying coverage
  first. See `[[shelterbelts-repo]]`.
- `BETA_PADDOCK_TERRAIN` has only ever been joined in via the archived investigation's
  `analysis_table_v2.parquet` — never pulled fresh for the current biomass investigation's own
  beta cohort. R009 (terrain × drought controls) will need to confirm this join still covers the
  paddocks actually in the current CIBO panel before relying on it.

### Mortality (archived investigation)
| Table/View | Local file | Rows | Columns |
|---|---|---|---|
| `LIVESTOCK_SOURCE.DEATH_RECORD_IAM` | `death_records_iam_2026-08-26.csv` | 6,954 | Pulled: `RECORD_ID, FARM_ID, ID_IAM, OBSERVATION_DATE, DISPOSAL_DATE, FATE_CODE, FATE_DETAILS, FATE_REASON, IS_DELETED`. Full view also has `LATEST_EVENT_DATE, CREATION_DATE, LAST_MODIFIED_DATE, RECORD_GROUP_ID` (not pulled) |
| `LIVESTOCK_SOURCE.DEATH_RECORD_MOB` | `death_records_mob_2026-08-26.csv` | 33,118 | Pulled: `RECORD_ID, FARM_ID, ID_MOB, OBSERVATION_DATE, DISPOSAL_DATE, HEAD_COUNT, FATE_CODE, FATE_DETAILS, FATE_REASON, GROUP_FATE_HEAD_COUNT_METHOD, IS_DELETED`. Full view also has `LATEST_EVENT_DATE, CREATION_DATE, LAST_MODIFIED_DATE, RECORD_TYPE, RECORD_GROUP_ID` (not pulled) |

**Issue**: `FATE_DETAILS` free text contains bookkeeping-artefact deaths (see archived
`build_analysis_table.py`'s `BOOKKEEPING` regex) that inflate raw death counts if not filtered —
already handled in that pipeline, but a trap for any fresh use of these tables.

### Crop / vegetation records (local, from archived pull; not yet used in biomass investigation)
| Table/View | Local file | Rows | Columns |
|---|---|---|---|
| (harvest records) | `harvest_records_2026-08-26.csv` | 42,464 | `FARM_ID, PADDOCK_ID, RECORD_ID, CROP_TYPE, APPLICATION_DATE, YIELD_KG_PER_HA` |
| (seed records) | `seed_records_2026-08-26.csv` | 2,794 | `FARM_ID, PADDOCK_ID, RECORD_ID, GRASS_TYPE, APPLICATION_DATE` |
| (paddock species summary) | `paddock_species_2026-08-26.csv` | 10,024 | `FARM_ID, PADDOCK_ID, SPECIES, DAY_RECORDS, FIRST_SEEN, LAST_SEEN, HEAD_DAYS, MEAN_HEAD, MAX_HEAD` |
| (sowing/harvest paddock subset) | `beta_sowing_harvest.csv` (+ `.gpkg`) | 548 | `PADDOCK_ID, CREATION_DATE, LAST_MODIFIED_DATE, TITLE, CROP_TYPE, PASTURE_STATE, LATITUDE, LONGITUDE, WKT, SOWING_CROP_TYPE, SOWING_DATE, HARVEST_CROP_TYPE, HARVEST_DATE, YIELD_KG_PER_HA` |

Underlying Snowflake source view names for these weren't recorded in the archived investigation's
scripts at time of writing — worth a quick check before reusing if provenance matters.

## 2. Derived / Local-Only Outputs (not raw AgriWebb tables — built this session)

| File | Rows | Built from | Purpose |
|---|---|---|---|
| `output/experiment/data/farm_monthly_climate_balance.parquet` | 6,414 (110 properties) | `AW_PADDOCKS_CLIMATE` + Hargreaves PET (paddock latitude) | Monthly P−PET water balance per property |
| `output/experiment/data/farm_monthly_spei.parquet` | 5,922 (94 properties) | above + `climate_indices` package | SPEI-3/6, **short calibration baseline caveat** (2–5yr, not 30yr) |
| `output/archive/.../analysis_table_v2.parquet` | 6,792 | `BETA_PADDOCKS` + `BETA_PADDOCK_TERRAIN` + cover CHM + death records | Archived mortality investigation's main analysis table |
| `output/archive/.../monthly_exposure_table.parquet` | 3,985 | subset of above | Grazing-only, exposure≥10,000 animal-days analysis sample |

## 3. Probed But Not Pulled — Planned or Considered for Potential Use

These have confirmed column schemas (from live `DESCRIBE`/`SELECT * LIMIT n` probes) but no local
data pulled yet.

### Pasture biomass alternatives / comparators (M2, R016-R019)
| Table/View | Columns | Status / issue |
|---|---|---|
| `PADDOCK_SOURCE.CIBO_HISTORICAL_TSDM_80X80` (V1, non-`_V3`) | Same 26 TSDM/FC columns as V3 plus `FILE_NAME`, `FILE_LAST_MODIFIED_DATE`; `ENCRYPTED_PADDOCK_ID` is `TEXT` here (not `BINARY`) | Only used diagnostically in B0.1's join-key gate (confirms V1 does NOT resolve against the same sample — V3 is the correct table). R019 (BETA vs V3 agreement, 544 overlapping paddocks) not yet run. |
| `PADDOCK_SOURCE.BETA_TSDM_80X80` | `TENANT_ID, PADDOCK_ID, CREATION_DATE, GEO_STATE, REGION_ID, DATES, TSDM_MEANS, TSDM_STDS, TSDMGREEN_MEANS, TSDMGREEN_STDS, BARE_MEANS, BARE_STDS, TSDMDRY_MEANS, TSDMDRY_STDS` | **Known trap** — only 544 paddocks, stale since 2025-03-29. Do not use as a primary source; only value is the R019 BETA-vs-V3 agreement check. |
| `PADDOCK_SOURCE.MANUAL_TSDM_80X80` | `DATES, TSDM_MEANS, TSDM_STDS, TSDMGREEN_MEANS, TSDMGREEN_STDS, BARE_MEANS, BARE_STDS, TSDMDRY_MEANS, TSDMDRY_STDS, TENANT_ID, PADDOCK_ID, CREATION_DATE` | Not investigated — unclear coverage/purpose vs. the CIBO-derived tables. |
| `PADDOCK_SOURCE.FEED_ON_OFFER_TARGET_RECORD` | `RECORD_ID, FARM_ID, PADDOCK_ID, VERSION, CREATION_DATE, LAST_MODIFIED_DATE, LATEST_EVENT_DATE, OBSERVATION_DATE, FEED_ON_OFFER_TARGET_KGDM_HA` | Target/budget values, not observed — likely not useful as a validation comparator (not independent measurement). |

### Weight-gain outcome family (deprioritized per lit-review gap analysis)
| Table/View | Columns | Issue |
|---|---|---|
| `LIVESTOCK_SOURCE.WEIGH_RECORD_SPANS` | `RECORD_ID, OBSERVATION_DATE, LIVESTOCK_ID, LIVESTOCK_TYPE, COUNTRY, OVERALL_AU_REGION, NRM_STATE, NRM_ID, FARM_ID, SEX, SPECIES_TYPE, AGE_MONTHS, HEAD_COUNT, WEIGHT_GRAMS, RECORD_INPUT_TYPE, CONFIDENCE_MULTIPLIER, PREVIOUS_DATE, PREVIOUS_WEIGHT_GRAMS, TIME_SPAN_DAY, ADG` | Pre-computed per-animal ADG, the richest weight table — but **no `PADDOCK_ID` on any weight/ADG table** in this schema. Has `NRM_ID`/`NRM_STATE` though — worth noting for R007's planned NRM-region clustering, which currently has no confirmed source; this table might be where that classification lives. |
| `LIVESTOCK_SOURCE.WEIGH_RECORD_CLEANED` | `RECORD_ID, FARM_ID, CREATION_DATE, OBSERVATION_DATE, LIVESTOCK_SPECIES, LIVESTOCK_SPECIES_TYPE, LIVESTOCK_TYPE, RECORD_INPUT_TYPE, LIVESTOCK_ID, HEAD_COUNT, DOB, AGE_AT_OBSERVATION, AGE_MONTHS, WEIGHT, LOWERBOUND_KGS, UPPERBOUND_KGS, WEIGHT_LIMIT_CLASSIFICATION, SUPER_HEAVY_BABY_1, SUPER_HEAVY_BABY_2, FLAG_OUT_OF_BOUNDS_WEIGHT, MAGNITUDE_FROM_CLOSEST_BOUND, MEAN_MAGNITUDE_FROM_CLOSEST_BOUND, STDDEV_MAGNITUDE_FROM_CLOSEST_BOUND, MAGNITUDE_FROM_CLOSEST_BOUND_STATUS, EXCLUDE_FROM_CALCULATIONS` | No `PADDOCK_ID`. |
| `LIVESTOCK_SOURCE.WEIGH_RECORD_IAM` / `WEIGH_RECORD_MOB` | Raw per-record weight (grams), `ID_IAM`/`ID_MOB` linkage | No `PADDOCK_ID`. |
| `LIVESTOCK_SOURCE.WEIGH_SPAN_IAM` | `FARM_ID, ID_IAM, NEW/OLD_WEIGHT_GRAMS, NEW/OLD_OBSERVATION_DATE, DAYS, WEIGHT_DELTA_GRAMS, ADG` | No `PADDOCK_ID`. |
| `LIVESTOCK_SOURCE.SEQUENCE_WEIGHT_CLEANED_IAM` | `ID_IAM, FARM_ID, COUNTRY, STATE, REGION_ID, SPECIES, BREED, SEX, BIRTH_DATE/YEAR/MONTH/DAY, ANTECEDENT/PREVIOUS/WEIGH_DATE+AGE+WEIGHT triples, SPAN_DAY, ADG_DAY` | No `PADDOCK_ID`. |
| `LIVESTOCK_SOURCE.ADG_FARM` / `ADG_SINGLE` | Farm- or animal-level pre-aggregated ADG | No `PADDOCK_ID` — farm-level only, too coarse to attribute to a specific paddock's tree cover. |

**Blocking issue for the whole family**: none of the 6 weight/ADG tables carry `PADDOCK_ID`.
Attributing a weigh-span to a paddock needs an occupancy join via `PADDOCK_LOAD_HISTORIES`
(complicated by animals changing paddocks mid-span, 12–70+ day spans seen in the archived
investigation) — this materially lowered weight-gain's feasibility vs. the initial lit-review
estimate. See `output/LIT_REVIEW_REPORT.md`'s gap analysis.

### Livestock load (known trap, used once in archived investigation)
| Table/View | Columns | Issue |
|---|---|---|
| `PADDOCK_SOURCE.ANIMAL_LOAD_PER_PADDOCK_DAILY` | `FARM_ID, SPECIES, PADDOCK_ID, OBSERVATION_TIMESTAMP, HEAD_IN, HEAD_OUT, HEAD, ANIMAL_LOAD_MJ_DAY` | **Known trap**: despite no upper date bound in the pull query, this view's data only actually exists for 2021-01-01 to 2021-09-01 nationally — an 8-month window in a single year. Confirmed by scanning all 12.4M rows of a prior full pull. This is a property of the *source view*, not a pull bug — do not reuse without re-verifying the date range for any new pull. |

### External (not AgriWebb/Snowflake)
- **AussieGRASS / Long Paddock** — public modelled pasture growth, national. Independent
  comparator, not ground truth (R018, not yet run).

## 4. Cross-Cutting Issues to Keep In Mind

1. **The role is read-only.** No INSERT/CREATE, not even session-scoped temp tables — confirmed by
   a live `003001/42501` access-control error. Any paddock-ID-scoped pull against a national table
   must use chunked `WHERE ... IN (...)` (~1,500 IDs/chunk), not a staging-table join.
2. **BINARY vs TEXT / case-sensitivity is a recurring trap, not a one-off.** At least three
   distinct instances this project: CIBO V1 (TEXT) vs V3 (BINARY) `ENCRYPTED_PADDOCK_ID`; the
   climate CSV's `PADDOCK_ID` matching `beta_records.ENCRYPTED_PADDOCK_ID` (lower-case) rather than
   its plain-UUID `PADDOCK_ID` column; `HEX_ENCODE`'s default uppercase vs. locally-stored
   lower-case hex. **Verify a join key against a real sample before trusting it**, every time, not
   just once per table.
3. **A local pull is not proof the full view schema is present.** Three confirmed cases this
   project of a local file having fewer columns than the Snowflake view it came from
   (`AW_PADDOCKS_CLIMATE`, `DEATH_RECORD_IAM`, `DEATH_RECORD_MOB`). Read the actual file header
   before assuming a column exists — see `[[verify-load-bearing-facts]]`.
4. **Check `/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/` (and `/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb/`)
   before any new Duo-gated pull** — this project has already spent one avoidable Duo push
   re-pulling data that was already local (`PADDOCK_LOAD_HISTORIES`, 2026-08-30).
5. **Every fresh Snowflake connection blocks on a live Duo Mobile push** the user must approve by
   hand. Never retry a failed/timed-out push; always confirm current availability first. See
   `[[agriwebb-duo-discipline]]`.
6. **CIBO's fractional-cover product may itself be contaminated near tree canopy** — B0.4's
   contamination battery (2026-08-30) found the cover×drought interaction on TSDM survives on a
   mechanism-impossible stratum and significantly predicts the `MEAN_BARE` classification. Any
   future use of CIBO's BARE/GREEN/NON_GREEN columns near tree cover should account for this. See
   `output/EXPERIMENT_RESULT.md` and `[[agriwebb-biomass-block0-gated]]`.
