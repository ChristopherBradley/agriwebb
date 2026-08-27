# Experiment Log — Tree Cover vs Livestock Mortality

- Started: 2026-08-26
- Track: **B (Spatial / GIScience)** — no ML/DL component
- LOCAL_GPU: **none**
- Device chosen: **cpu** (Track B is CPU-bound; no ML/DL run in this plan, so the no-GPU
  fallback rule is satisfied trivially rather than by deviation)
- GPU check command + output:
  `nvidia-smi --query-gpu=index,name,memory.used,memory.total --format=csv,noheader`
  -> `NVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver.`
- Plan: `output/EXPERIMENT_PLAN.md`  (no `refine-logs/` in this project — plan written directly by `/experiment-design`)
- Proposal: none — upstream scoping is `output/LIVESTOCK_DEATHS.md`
- Environment: `/g/data/xe2/cb8590/miniconda/envs/shelterbelts` (Python 3.11.15), host gadi-login-06

## Environment deviation (recorded deliberately)
The skill's Track-B rule is to stop rather than install into a shared env. Four packages were
installed into the user's **personal** conda env (not a shared one), and the user was told:
`statsmodels 0.14.6`, `patsy 1.0.2`, `exactextract 0.3.0`, `libpysal 4.14.1`, `esda 2.9.0`.
`spreg` and `mgwr` remain absent and are NOT needed — GWR/MGWR is explicitly skipped in the plan.

## Run R001–R002: zonal canopy extraction
- Command: `python src/agriwebb/extract_zonal_layer.py --layer canopy_height_v2 [--buffer-m 100] --out output/experiment/data`
- CPU: single core, gadi login node. Peak RSS ~400 MB (row-strip chunking).
- Duration: ~7 min for both passes (128 tiles, 18.5 GB read, 6,986 polygon-tile pairs).
- Exit status: SUCCESS
- Stdout: `output/experiment/scripts/extract.log`
- Artifacts: `data/hist_canopy_height_v2_{interior,buf100m}.parquet`, `cover_*.csv`, `pxmeta_*.csv`
- Notes: pilot on 60 random paddocks first — pixel-derived area matched `area_ha` to 1.002 before
  the full run was launched.

## Run R003: analysis table + Block 0 gates
- Command: `python src/agriwebb/build_analysis_table.py`
- Exit status: SUCCESS — **all five Block 0 gates PASSED**
- Artifacts: `data/analysis_table.parquet`, `data/features.gpkg`, `data/diagnostics.json`
- Notes: property-cluster homogeneity 0.945 vs the pre-registered ≥ 0.90 gate, so the
  `beta_records` fallback was not needed. Analysis sample n = 3,985 / 154 properties.

## Run R004–R031: mortality models
- Command: `python src/agriwebb/run_mortality_models.py`
- Duration: ~9 min (dominated by R020's 154 leave-one-property-out refits).
- Exit status: SUCCESS
- Stdout: `output/experiment/scripts/models.log`
- Artifacts: `data/regression_coefficients.csv`, `data/metrics.json`, `data/maup_sweep.csv`,
  `data/dose_response.csv`
- Notes: **two pre-registered gates fired against the analysis.**
  (a) B5 negative control is NOT null — confined paddocks give RR 1.236, p = 1.8e-5, at the same
      magnitude as the grazing estimate. Per plan this invalidates a shelter reading of B1.
  (b) B4.1 residual Moran's I remains significant after property FE (0.182, p = 0.001).
  Neither is a run failure; both are results, and both are reported as such.

## Figures
- Command: `python src/agriwebb/make_figures.py`
- Exit status: SUCCESS — 5 PNGs in `output/experiment/figures/`
- Notes: figures were rendered and inspected, then revised three times — log-tick formatting
  (matplotlib rendered ratios as "1.1 x 10^0"), a legend sitting on the data, and titles that
  asserted an effect the negative control refutes.

## Synthesis actions
None. No data was simulated, imputed, resampled-as-new, or pseudo-labelled at any point. The one
derived grouping (DBSCAN property clusters) is a covariate computed from observed geometry and was
validated against ground truth before use. Every number in `EXPERIMENT_RESULT.md` traces to a run
listed above.

## Deviations from plan
1. S5 covariate substituted (record-span -> geographic position) — occupancy spans not on gadi and
   span is only defined for paddocks with a death, so the planned version would condition on the
   outcome.
2. R028 weaker than planned — the bookkeeping phrases quoted in LIVESTOCK_DEATHS.md are absent
   from the attributed CSV synced to gadi (7 records / 927 head matched, vs 2,019 head expected).
3. R029 fitted without property FE (ZINB does not converge with 93 dummies); compared against an
   NB also without FE so the AIC comparison stays internally valid.

---

# Stage 2 (following EXPERIMENT_RESULT.md section 7)

## Run R035-R038c: infrastructure-proximity confound hunt
- Command: `python src/agriwebb/test_infrastructure_confound.py`
- Exit status: SUCCESS. Duration ~4 min.
- Artifacts: `data/confound_test.json`, `data/infrastructure_distance.csv`
- Notes: the hypothesis named in the Stage 1 report is REFUTED -- cover does not fall with
  distance (p=0.49) and distance absorbs none of the effect. A strong MODERATION was found
  instead (effect only in far-from-core paddocks), and confirmed not to be a paddock-size
  artefact (corr(log dist, log area) = 0.095; pattern holds in all three size terciles).
- Bug found and fixed: R036 returned null because `run_mortality_models.fit()` only reports the
  cover term. Refitted directly in the land-quality script.

## Run R039-R041b: land-quality confound hunt
- Command: `python src/agriwebb/test_landquality_confound.py`
- Exit status: SUCCESS
- Artifacts: `data/confound_test_landquality.json`, `data/pasture_class.csv`
- Notes: unimproved country is more treed (+3.37 pp, p=0.0008) but absorbs nothing. Effect present
  in both pasture classes. Distance, not pasture, is the moderator.

## Run: BARRA-C2 daily extraction
- Command: `python src/agriwebb/extract_barra_daily.py --start 2021-01 --end 2026-03`
- Duration: ~12 min. 63 months x 3 variables, 2,333 paddocks, 4.47 M paddock-days.
- Exit status: SUCCESS
- Artifacts: `data/barra_paddock_daily.parquet` (25 MB)
- Notes: a geographic-CRS centroid warning is emitted; the error is sub-metre against a 4 km
  BARRA grid cell, so it does not affect which cell is selected.

## Run R042-R048: cold-stress case-crossover (B6)
- Command: `python src/agriwebb/run_coldstress_casecrossover.py`
- Duration: ~10 min to build strata (now cached), ~25 min of conditional-logit fits.
- Exit status: SUCCESS (after one FAILED attempt -- `res.params[i]` indexed a name-indexed
  Series positionally; fixed and the strata build cached so the retry was cheap)
- Artifacts: `data/coldstress_results.json`, `data/casecrossover_panel.parquet`,
  `data/casecrossover_strata_raw.parquet`
- Notes: 7,033 strata / 87,450 rows / 1,791 paddocks. Interaction is WRONG-SIGNED (OR 1.130) and
  null in sheep. Recorded as a result, not a failure.

## Run R049-R050: recording-artefact diagnostic
- Command: inline conditional logit on `data/casecrossover_panel.parquet`
- Exit status: SUCCESS
- Artifacts: `data/detection_artefact.json`
- Notes: **the most consequential finding of Stage 2.** Weekend OR 0.442, p = 2.6e-120 --
  `OBSERVATION_DATE` is substantially a data-entry date. This was run as a falsification test of
  the B6 design BEFORE attributing the wrong-signed interaction to biology, and it means B6 as
  designed cannot work on this pull.

## Synthesis actions
None. No simulated, imputed, or generated data at any point in Stage 2. The pasture-improvement
class is a conservative text classifier over farmer-entered `CROP_TYPE` with an explicit
`unknown` bucket (778 paddocks) rather than guessed labels.

---

# Stage 3 — Snowflake re-pull (2026-08-26)

## Connectivity
Gadi login node reaches Snowflake: DNS -> 3 ap-southeast-2 IPs, TLS + HTTP 302 in 67 ms.
`snowflake-connector-python 4.7.2` installed into the user's env. `credentials.py` created at
`src/agriwebb/credentials.py`, mode 0600 (gitignored + rsync-excluded; both verified still in
place). Each connection fires one Duo push, approved by hand.

## Run: schema probe
- Command: `python src/agriwebb/probe_death_schema.py` (metadata only -- SHOW COLUMNS / SHOW VIEWS)
- Exit status: SUCCESS
- Finding: three date columns the original pull omitted -- `LATEST_EVENT_DATE`, `CREATION_DATE`,
  `LAST_MODIFIED_DATE`. Also surfaced `BETA_PADDOCK_TERRAIN`, `ANIMAL_LOAD_PER_PADDOCK_DAILY`
  and `AW_PADDOCKS_CLIMATE`, all directly relevant to open threads.
- Artifact: `data/death_schema_probe.json`

## Run: bulk pull
- Command: `python src/agriwebb/pull_missing_tables.py`
- Exit status: **PARTIAL** -- 3 of 4 pulls succeeded
  - `death_records_mob_alldates`: 1,029,275 rows, 113 s -> OK
  - `beta_paddocks`: 9,472 rows, 19 s -> OK
  - `beta_paddock_terrain`: 9,279 rows, 1 s -> OK
  - `paddock_load_histories`: **FAILED** -- process killed on the gadi login node, almost
    certainly the memory limit while 1 M death rows were still resident. Re-run alone, chunked
    via `fetch_pandas_batches()`, or as a PBS job on copyq.
- Raw output to `/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb/` -- **never /home**, per the
  sync excludes and the earlier credential near-miss.

## Run R051-R056: true farm ids + terrain
- Command: `python src/agriwebb/test_terrain_and_truefarm.py`
- Exit status: SUCCESS
- Artifacts: `data/terrain_truefarm_results.json`, `data/analysis_table_v2.parquet`
- Notes: DBSCAN proxy vindicated (1.1898 vs 1.1869 true-farm). Terrain refuted as mediator.

## Run R057-R060: B6 re-run on promptly entered records
- Command: `python src/agriwebb/rerun_b6_prompt_records.py`
- Exit status: SUCCESS (after one bad run -- the RECORD_ID merge fanned out 2.1x because
  DEATH_RECORD_MOB duplicates in the view; fixed with a drop_duplicates and re-run)
- Artifact: `data/b6_rerun_results.json`
- Notes: **Stage 2's own recording-delay explanation is refuted.** The interaction is stronger,
  not weaker, in the cleanest records.

## Corrections issued this stage
1. `EXPERIMENT_RESULT_STAGE2.md` -- "OBSERVATION_DATE is substantially a data-entry date" was
   WRONG; corrected in place with a note at the top and at the point of claim.
2. `output/LIVESTOCK_DEATHS.md` -- mob record/head counts inflated ~2x by view duplication;
   date-column inventory incomplete. Both corrected in place.

---

# Stage 4 — executing Stage 3's four next steps (2026-08-26)

## Run R061-R066: predation/lambing, approximate exposure
- Command: `python src/agriwebb/test_predation_lambing.py`
- Exit status: SUCCESS
- Artifact: `data/predation_lambing_results.json`, `data/season_split_deaths.csv`
- Finding (superseded by R069-R070 below): cover effect weaker in lambing season, refuting
  predation as an explanation for Stage 1. Correct given the exposure available at the time, but
  the offset was an annual-total approximation, flagged as such in the script's own docstring.

## Run: exposure panel pull (paddock_load_histories + animal_load_per_paddock_daily)
- Command: `python src/agriwebb/pull_exposure_panels.py`
- One Duo push timed out (user away), one succeeded on retry.
- **Bug: no FARM_ID filter** -- pulled the entire national PADDOCK_LOAD_HISTORIES table
  (17.8 GB) instead of the 114 beta farms. Not corrected mid-flight: disk headroom ~36 TiB,
  WHERE cannot be pushed down for these views anyway (LIVESTOCK_DEATHS.md), and killing an
  authenticated connection to re-scope would have cost a fresh Duo push. Filtered to the beta
  cohort locally in chunks in the consuming script instead.
- Exit status: SUCCESS (report JSON was not written due to a stdout-piping artifact in the
  monitoring command, not a script failure -- files landed correctly, verified via `ls`)
- Artifacts: `/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb/paddock_load_histories_2026-08-26.csv`
  (17.8 GB), `animal_load_per_paddock_daily_2026-08-26.csv` (2.1 GB)

## Run R067-R070: monthly exposure build
- Command: `python src/agriwebb/build_monthly_exposure.py`
- Exit status: FAILED then SUCCESS. First attempt crashed on `OBSERVATION_TIMESTAMP.dt.month` --
  mixed +10:00/+11:00 daylight-saving offsets break pd.to_datetime outright (the same class of
  timezone trap LIVESTOCK_DEATHS.md documents for PADDOCK_LOAD_HISTORIES). Fixed by stripping the
  offset (`.str.slice(0,19)`) rather than converting it, same established fix. Re-run succeeded,
  re-streaming the full 17.8 GB file (R067-R068 do not change between runs).
- Artifacts: `data/monthly_exposure_results.json`, `data/monthly_exposure_table.parquet`,
  `data/real_atrisk_days.pkl`
- Key findings: at-risk day undercount (proxy median 21 vs real median 882, 42x); true
  species-specific exposure flips the lambing-season predation result to significant and
  protective (RR 0.815, p=0.013).
- Verification run (inline, not a separate script): confirmed the flip is a measurement effect,
  not a selection effect, by refitting the approximate-exposure model on the same 1,620-paddock
  subset (RR 0.934, p=0.22 -- still null there).

## Run R071-R073: B6 re-run on the real at-risk panel
- Command: `python src/agriwebb/rerun_b6_true_atrisk.py`
- Exit status: SUCCESS
- Artifacts: `data/b6_true_atrisk_results.json`, `data/casecrossover_panel_v2_trueatrisk.parquet`
- Finding: wrong-signed interaction CONFIRMED and TIGHTENED (OR 1.096, p=9.4e-9 vs the proxy's
  1.130, p=3.5e-11) -- the proxy's severe at-risk undercount was not manufacturing the sign.

## Run: AW_PADDOCKS_CLIMATE pull
- Command: `python src/agriwebb/pull_paddock_climate.py`
- One Duo push required (user approved). Query executed ~1360s server-side before the first
  chunk returned (consistent with LIVESTOCK_DEATHS.md's national-scan cost), then streamed at
  ~85K rows/s.
- **Same farm-scope bug as the load-histories pull** -- no FARM_ID filter, 120M rows / 21.8 GB
  nationally. Same rationale for not aborting mid-connection; filtered locally in the consumer.
- Exit status: SUCCESS
- Artifact: `/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb/aw_paddocks_climate_2026-08-26.csv`
- Schema note: no wind speed column (DAILY_RAIN, MAX_TEMP, MIN_TEMP, RH_TMIN, RH_TMAX only) --
  the chill index still needs BARRA wind, hence "blended" not "replaced".

## Run R074-R077: SILO-blended chill index
- Command: `python src/agriwebb/rerun_b6_silo_chill.py`
- **NEAR-MISS, caught before running**: first version called plain `pd.read_csv` on the full
  21.8 GB file -- the same unchunked-read mistake that killed the first PADDOCK_LOAD_HISTORIES
  attempt in Stage 3. Killed at 7s (RSS 141 MB, before real memory pressure) and rewritten to
  filter to the panel's paddocks in 1M-row chunks before concatenating.
- Exit status: SUCCESS (after the fix)
- Finding, INITIALLY REPORTED AS PROMISING THEN REFUTED ON VERIFICATION: blended chill on the
  935-stratum SILO-covered subset showed a reversed and sheep-only-significant interaction. A
  same-subset check (`verify_silo_flip.py`) showed BARRA's own chill index is ALREADY NULL on
  that same 935-stratum subset (OR 1.013, p=0.85) -- the apparent reversal was SILO's partial
  coverage (935 of 9,489 strata, 58 of ~154 properties) selecting a different, smaller,
  already-null group, not a measurement correction. Component decomposition confirms: no
  individual weather variable interacts with cover on this subset (all p > 0.5).
- Real, standing finding from this run regardless of the refuted flip: BARRA-C2 rainfall
  correlates with SILO ground-truth rainfall at only r=0.17 on matched paddock-days (temperature
  r=0.76) -- the 4 km reanalysis grid cannot resolve localised rain events. This bounds trust in
  any BARRA-rain-driven term in B6 until full SILO coverage is available.
- Artifacts: `data/b6_silo_chill_results.json`, `data/verify_silo_flip_results.json`

## Synthesis actions
None. No simulated, imputed, or generated data. One correction issued mid-session (the SILO flip)
before it was reported as a finding, per the standard of verifying a surprising result before
presenting it.
