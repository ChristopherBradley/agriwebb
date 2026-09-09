# Experiment Tracker — Tree Cover and Pasture Biomass (Revision 2)

> Fresh run numbering (R001+), not a continuation of the archived investigation's R001-R081.
> Replaces Revision 1's tracker after `idea-review` (run retroactively, see
> `output/IDEA_REVIEW_REPORT.md`) found the design needed hardening against interaction-specific
> confounds before any run should start.
>
> **2026-08-30: STOPPED at Block 0.** B0.4's contamination battery fired (R005, R006) — per
> `EXPERIMENT_PLAN.md`'s own design this gates Block 1 (M1, R007-R015 below) rather than letting it
> proceed. See `output/EXPERIMENT_RESULT.md` for the full writeup. M2 (R016-R019, NICE-to-have)
> is not gated by this and remains open if pursued independently of C1.
>
> **2026-08-30, same day, user-directed follow-up (sign-off given for national raster use) —
> DONE, mixed result.** Investigated whether B0.4's contamination is specifically a near-canopy
> retrieval artefact using per-paddock distance-from-canopy zones (Global Canopy Height v2, PBS
> job, 8,932/9,280 paddocks). Mechanism-impossible-stratum signature does NOT reproduce with a
> distance-based exposure (p=0.16/0.59 vs. original p=0.013) — one gate clears. BARE-band
> signature DOES persist even in the 40-160m "shelter zone" (p<0.001, sign flipped) — one gate
> still fires, with an unresolved caveat about near_pct/shelter_pct collinearity (-0.54 corr.).
> **Net: distance alone does not rescue C1; Block 1 remains GATED.** See
> `output/EXPERIMENT_RESULT.md` Section 5 for full detail.
>
> **2026-09-02, Revision 3, autonomous overnight run (user-directed, up to 2000 SU authorized) —
> DONE, GATED again, independently reviewed.** Rebuilt the exposure from scratch to rule out cast
> shadow by construction: directional shelter distance (shadow-free vs. shadow-prone compass
> sector, GCH v2-direct, since a direction-sign cross-validation against `indices_multi_layer`
> failed its pre-declared 90% bar — R021), national-scale (~8,900/9,280 paddocks). Result: no
> significant TSDM effect under PPML in either sector (R024 p=0.11, R025 p=0.10, both wrong-signed
> vs. the literature), and the re-run contamination battery fires strongly on GREEN/NON_GREEN
> fractional-cover bands (R028, p=0.0015/p<0.0001) even though TSDM itself shows nothing — the
> third such firing in this project's history. An independent review agent (fresh context)
> confirmed GATE is the correct reading and flagged a new confound hypothesis (canopy may track
> paddock-edges generally, not trees specifically). A robustness follow-up (added pasture-type
> control + alternative clustering) confirmed the contamination finding survives. **Net: Revision
> 3's more careful, shadow-controlled design still finds the same pattern as the two prior
> attempts — GATED, reported as artefact, not proceeding to a positive claim.** See
> `output/experiment/EXPERIMENT_RESULT.md` for full detail.

| Run ID | Milestone | Purpose | System / Variant | Split | Metrics | Priority | Status | Notes |
|--------|-----------|---------|-------------------|-------|---------|----------|--------|-------|
| R001 | M0a | Join-key gate | `HEX(ENCRYPTED_PADDOCK_ID)` match test, 100 known IDs | — | match count | MUST | DONE | PASS — 92/100 IDs, 64,860 rows (`b0_1_joinkey_gate.json`) |
| R002 | M0b | Scoped pull: CIBO TSDM + FEED_ON_OFFER + PASTURE_GROWTH_RATE + PLANT_COMPOSITION + full PADDOCK_LOAD_HISTORIES | ~4.7M rows, beta-ID-filtered | — | rows landed | MUST | DONE | All 5 tables landed: 6.31M+0.89M+9.8k+756 (`pull_biomass_block0.py`) + 2.67M `paddock_load_histories_beta` (`pull_paddock_load_histories_block0.py`, separate Duo session — plan wanted it bundled but the first script missed it). |
| R003 | M0b | Valid-pixel filter + endogenous-selection check | >=80% valid cells; test filter's response to cover x drought first | full panel | n retained, selection test result | MUST | DONE | **No contamination signature** (p=0.41, paddock-FE, property-clustered). Valid-frac 97.5-99.2% across cover-tercile x drought cells; 96.5% of paddock-months (990,622/1,026,263) retained at >=80%. `run_b03_endogenous_selection.py`, `b0_3_endogenous_selection.json`. Filter treated as neutral, safe to apply for B0.4/B1. |
| R004 | M0b | Contamination battery (a): identity-link vs PPML | same spec, two link functions | full panel | gamma under each link | MUST | DONE | **Clean.** gamma significant under BOTH PPML (coef -0.039, p=0.0001) and levels/OLS (coef -29.1, p=0.0075) — not the PPML-only pattern that would flag a multiplicative canopy-offset artefact. |
| R005 | M0b | Contamination battery (b): mechanism-impossible stratum | same interaction, non-grazing/never-stocked | negative-control stratum | gamma | MUST | DONE | **FLAGGED.** Interaction significant (coef -0.026, p=0.013, PPML) even where no grazing/shelter mechanism can operate (874 non-grazing/never-stocked paddocks, 52,055 paddock-months) — same sign/similar magnitude as the full-panel result. |
| R006 | M0b | Contamination battery (c): fractional-cover bands | interaction on BARE/GREEN/NON_GREEN | full panel | gamma per band | MUST | DONE | **FLAGGED (BARE only).** BARE: coef -0.017, p<0.001 (both PPML and levels). GREEN p=0.89, NON_GREEN p=0.18 — not flagged. `run_b04_contamination_battery.py`, `b0_4_contamination_battery.json`. |
| R007 | M1 | Binned drought x cover interaction (anchor) | PPML, paddock FE, month FE, NRM-region clustering | full panel | gamma per bin | MUST | GATED | Pre-declared bins: 0/>0-2/2-5/5-10/10-20/>20% |
| R008 | M1 | Leverage-trimmed robustness | same spec, cover <=50% only | trimmed panel | gamma per bin | MUST | GATED | n~86 dropped |
| R009 | M1 | Terrain x drought controls | add slope/HLI/relief/aspect x drought | full panel | gamma, control coefficients | MUST | GATED | BETA_PADDOCK_TERRAIN, already probed |
| R010 | M1 | Pasture-type x drought controls | add plant-composition/pasture-class x drought | full panel | gamma, control coefficients | MUST | GATED | Already local |
| R011 | M1 | Stocking-rate first-stage placebo | stocking_rate ~ cover x drought, full PADDOCK_LOAD_HISTORIES window | full panel | gamma_s | MUST | GATED | Report as placebo, not covariate |
| R012 | M1 | Destocked-month subsample (secondary) | same anchor spec, destocked only | destocked subset | gamma per bin | NICE | TODO | Demoted from Revision 1's primary check |
| R013 | M1 | Drought-timing randomization inference | time-shifted SPEI per property, re-estimate | full panel | placebo distribution | MUST | GATED | Primary placebo, replaces cover-only permutation |
| R014 | M1 | CHM vintage / fire-confound check | pin acquisition epoch; exclude 2019-20 burnt paddocks | full panel, robustness subset | gamma | MUST | GATED | Public burnt-area mapping |
| R015 | M1 | C1b: TSDM level model (named secondary claim) | property FE | full panel | coefficient, kg/ha per 10pp | MUST | GATED | Connect explicitly to archive's open confound question |
| R016 | M2 | FEED_ON_OFFER_RECORD comparison | check SOURCE column first | overlapping paddock-dates | correlation/agreement | NICE | TODO | Check for circularity before trusting |
| R017 | M2 | PASTURE_GROWTH_RATE_RECORD comparison | derivative comparator | overlapping paddock-dates | correlation/agreement | NICE | TODO | |
| R018 | M2 | AussieGRASS / Long Paddock comparison | public modelled pasture growth | national overlap | correlation/agreement | NICE | TODO | Independent, not ground truth |
| R019 | M2 | Construct-validity battery | rainfall lag, stocking drawdown, destocking recovery, BETA vs V3 agreement | various | multiple | NICE | TODO | 544 overlapping paddocks for BETA-vs-V3 |

## Revision 3 (2026-09-02): directional shelter exposure, replacing isotropic cover_pp10

See `EXPERIMENT_PLAN.md`'s Revision 3 addendum and new Block 0.5 / Block 1 (Revised) sections for
full rationale. Runs below use the already-pulled R002 CIBO TSDM panel — no new Duo/Snowflake
session. Autonomous overnight run, budget up to 2,000 SU.

| Run ID | Milestone | Purpose | System / Variant | Split | Metrics | Priority | Status | Notes |
|--------|-----------|---------|-------------------|-------|---------|----------|--------|-------|
| R020 | M3 | Far-field anomaly diagnosis | leave-one-paddock-out (self-contained) + terrain (BETA_PADDOCK_TERRAIN) correlation | shadow pilot data (reused, no new pull) | driver identification | MUST | **LOO part DONE, single-paddock-driven — good news for B1'**; terrain part BLOCKED | **LOO result (job 178047462, 24/30 paddocks with far-field pixels)**: pooled far-field (160m+) north-minus-south EVI gap = +0.034; excluding just ONE paddock (`2188b14c...`, 10.7ha, `FARM_ID ebdf9d90-...`) drops it to +0.0038 — that single paddock explains ~89% of the pooled anomaly. **This is much better than a broad landscape-scale gradient**: it means the far-field pattern that worried B0.5 is very likely a paddock-specific outlier, not something that would also creep into the 0-160m window C1' actually uses — de-risks proceeding with the 160m cap. Quick look at that paddock's own already-local attributes (`shadow_pilot_paddocks.gpkg`, no Duo needed): unremarkable slope/relief (1.80/7.06, near the pilot's low end, not a rough-terrain outlier), but it IS one of the most northerly/low-latitude paddocks in the pilot (−26.25°, in the top quartile closest to the Tropic of Capricorn) — a plausible partial lead, since that's exactly where the "sun is in the north essentially year-round" assumption this whole design leans on is weakest. **2026-09-03 update: terrain part now DONE too** — the full `BETA_PADDOCK_TERRAIN` field set turned out to already be local for all 30 pilot paddocks (`analysis_table_v2.parquet`, from the archived mortality investigation's own earlier pull), no Duo needed after all. Via `/spatial-analysis`: none of 6 terrain fields (slope/steepness/relief/elevation/HLI/curvature) correlate significantly with the anomaly (all p>0.09) — second independent line of evidence the anomaly is paddock-specific, not systematic. Full detail: `output/spatial-analysis/analysis_report.md`. |
| R021 | M3 | Direction-sign cross-validation | `indices_multi_layer` shelter_N/S vs. pilot's own `bearing_to_canopy_deg` classification, same 30 paddocks, `src/agriwebb/validate_multilayer_direction.py` | 30 pilot paddocks, 36,262 tight-bearing pixels | pixel-level agreement % | MUST | **DONE — FAILS the 90% bar** | Direction resolved with high confidence (shelter_N = shadow-free/pixel-north-of-tree; ~3x hit-rate gap over the reversed hypothesis, symmetric 63.1%/64.1% N/S hit rates). But absolute agreement only 63.6% (<90% bar) — symmetric shortfall points to a tree-definition/reach-length mismatch between `indices_multi_layer`'s shelterbelts-pipeline tree classification and the pilot's GCH-height-threshold classification, not a residual direction bug. **Triggers the pre-registered fallback**: national exposure extraction (R022/R023) will use GCH v2-direct distance+bearing (extending `compute_pixel_canopy_distance.py` to all beta paddocks) instead of `indices_multi_layer` for the shelter-distance exposure itself. `indices_default_windmethod`'s tree-source typing (R023/B0.5d) is unaffected by this gate and can still proceed as planned. |
| R022 | M4 | National directional exposure extraction | GCH v2-direct distance+bearing (fallback per R021), `src/agriwebb/compute_directional_shelter_national.py`, adapted from `compute_canopy_distance_zones.py`'s proven national pattern | ~9,280 beta paddocks | covariate table | MUST | **DONE** | 8,932/9,280 paddocks (identical success count to the original isotropic extraction — same known ~348 unmatched/invalid-geometry paddocks, not a new problem). Attempt 1 (8GB) OOM'd at 2,405 paddocks; attempt 2 (16GB) completed the rest cleanly in 26min, 11.92GB peak. Output `output/experiment/data/paddock_directional_shelter.parquet`: `pct_canopy` mean 8.74%, `pct_shadow_free_sheltered` mean 19.90%, `pct_shadow_prone_sheltered` mean 19.48% (corr −0.15, not collinear — usable as two separate covariates). |
| R023 | M4 | Tree-source typing extraction | zonal tree-source digit (linear/non-linear/core/edge) within shelter radius, `src/agriwebb/extract_tree_source_typing.py`, `indices_default_windmethod` (unaffected by R021's gate — different data source) | ~9,280 beta paddocks | covariate table | MUST | **DONE** | 8,739/9,280 paddocks, clean run (1m42s, 830MB). `output/experiment/data/paddock_tree_source_typing.parquet`: mean 32.7% sheltered, 3.2% linear-sourced, 15.1% non-linear-sourced (remnant bush dominates linear/deliberate shelterbelts by ~5x in this cohort — worth noting in write-up). |
| R024 | M5 | C1' anchor: shadow-free-sector interaction | PPML, paddock FE, month FE, property-clustered, LINEAR `pct_shadow_free_sheltered` × drought (preliminary reading — binned/fully-controlled version not yet built, see note below) | 480,902 paddock-months, 8,069 paddocks, 94 properties | coef, p | MUST | **DONE — NOT significant** | PPML coef −0.000487, p=0.110. Levels/OLS coef −0.877, p=0.045 (barely sig., but PPML is the pre-registered primary estimator). Wrong sign vs. literature-predicted "shelter buffers drought" direction either way. |
| R025 | M5 | C1' comparison arm: shadow-prone-sector interaction | identical spec, `pct_shadow_prone_sheltered` | same panel | coef, p | MUST | **DONE — NOT significant** | PPML coef −0.000567, p=0.099. Levels p=0.089 (also not sig.). Magnitude comparable to R024, not smaller — does NOT show the "shadow-prone bigger than shadow-free" pattern pure shadow contamination would predict, but neither arm clears significance anyway. |
| R026 | M5 | Contamination re-test (a): identity-link vs. PPML | on `pct_shadow_free_sheltered` (built into R024's fit) | same panel | — | MUST | **DONE — not the specific artefact signature, but not clean either** | PPML not sig., levels sig. — the REVERSE of the "PPML-sig-but-levels-not" multiplicative-offset signature the battery was designed to catch, so not flagged by that specific rule, but PPML/levels disagreement is still present and worth noting honestly. |
| R027 | M5 | Contamination re-test (b): corrected mechanism-impossible stratum | genuinely non-vegetated PASTURE_STATE only (Yard/Feedlot/Laneway/Pen/NonAgriculture/Badland/ErosionZone/Erosion_zone) | 50,737 paddock-months, 854 paddocks | coef, p | MUST | **DONE — clean null, as it should be** | PPML coef +0.000376, p=0.283. Fixes R005's stratum-definition error found 2026-08-31. This gate clears. |
| R028 | M5 | Contamination re-test (c): BARE-band re-test | `pct_shadow_free_sheltered` vs. MEAN_BARE/GREEN/NON_GREEN | same panel | coef, p per band | MUST | **DONE — FIRES on GREEN and NON_GREEN** | BARE: PPML p=0.071 (borderline). **GREEN: PPML p=0.00146 (significant). NON_GREEN: PPML p=1.36e-5 (highly significant).** The exposure significantly predicts satellite classification bands even though R024 found no significant TSDM effect — same species of finding as Block 0's original R006 BARE-band artefact, now showing in different bands under the corrected directional exposure. **Per this plan's own pre-registered rule, a re-fired battery means GATE, report as artefact — not a partial success.** |
| R029 | M5 | C2: tree-source moderator | `pct_shadow_free_sheltered` × drought × `pct_sheltered_linear` (continuous) | 470,211 paddock-months, 7,891 paddocks | coef, p | NICE | **DONE — not significant** | PPML p=0.413. Moot given R024's anchor is already null — no further weight put on this. |

**Robustness follow-up (`src/agriwebb/run_c1prime_robustness_v2.py`), per the independent review's
two flagged gaps**:
- **Pasture-diversity:drought control + approximate-state clustering on R028**: GREEN p=0.0050,
  NON_GREEN p=0.0040 (BARE p=0.068, similar to before) — **the contamination signature survives**
  both an added control and a completely different clustering scheme. This is the single most
  important robustness result: it directly answers the reviewer's "unlikely to be rescued" as a
  demonstrated fact, not just an assertion, for the finding that actually drives GATE.
- **R024/R025 under approximate-state clustering (6 clusters)**: shadow-free coef unchanged
  (−0.000487, coefficients don't depend on the clustering choice) but SE *shrank* from 0.000305
  (94 property clusters) to 0.000196 (6 state clusters), flipping p from 0.110 to **0.013**.
  **Do not read this as new positive evidence for C1'.** Cluster-robust (CRV1) standard errors are
  well known to become unreliable — often anti-conservative, i.e. too small — with few clusters
  (rule of thumb: <30-50); 6 is well below that, and an SE *shrinking* when clusters get coarser is
  the textbook symptom, not a real precision gain. Shadow-prone (R025) stayed non-significant either
  way (p=0.099 -> p=0.116). Net: neither clustering choice used tonight is fully satisfactory (94
  property clusters is finer than the plan's own concern about ~2-3 independent drought episodes
  wants; 6 state clusters is too few for trustworthy CRV1 asymptotics) — a proper fix (wild cluster
  bootstrap, or genuine NRM regions giving more like 15-20+ clusters) is a legitimate further step,
  not completed tonight. The anchor's own significance should be read as **unresolved by clustering
  choice**, not as flipped to positive.

**Overall Block 1' reading (2026-09-02, autonomous run)**: even after building the shadow control
directly into the exposure definition — Revision 3's entire design goal — C1' does not survive:
(1) no significant TSDM effect under the pre-registered primary estimator (PPML) in either compass
sector, wrong-signed regardless; (2) the re-run contamination battery fires on GREEN/NON_GREEN bands.
This is the **third** instance in this project's history of a pre-registered negative
control/contamination check firing on a tree-cover×outcome claim (see
[[agriwebb-biomass-block0-gated]], [[agriwebb-mortality-negative-control]]) — now confirmed even
under a design specifically built to rule out the shadow explanation.

**Independent review (separate agent, no shared context) — DONE, agrees with GATE.** Confirmed GATE
is the correct, literal application of `EXPERIMENT_PLAN.md`'s own unconditional pre-registered rule.
Two substantive points added, not just a rubber stamp: (1) the shadow-free/shadow-prone split tests
cast-shadow specifically, not a general artefact-vs-real discriminator — a genuine wind-shelter
mechanism would run on the *prevailing-wind* axis, not the sun axis; (2) new confound hypothesis —
canopy may be confounded with paddock-edges generally (fencelines/tracks), not trees specifically,
mechanically consistent with GREEN(−)/NON_GREEN(+)'s near-mirror-swap pattern and explaining why
*both* compass sectors came back null. Reviewer also flagged the wrong clustering variable
(property, not the pre-registered NRM-region/state) and an unused-but-available pasture-type
control — see the robustness follow-up above, which closed both gaps and confirmed the contamination
finding survives.

**Caveat carried forward**: this used a LINEAR exposure term (matching B0.4's own "preliminary
battery" scope), not original Block 1's full pre-declared BINNED/controlled spec (terrain,
stocking-rate placebo, drought-timing randomization) — those add power a linear preliminary read
doesn't have, though a contamination signature this robust (survives an added control AND a
different clustering scheme) is very unlikely to be rescued by them.

## Deferred (unchanged from Revision 1)

- Archived-mortality re-fit — cut entirely, would need a separately-labelled Stage 6 of the
  archive if ever revisited.
- Richer-covariate horse-race, height-scaled exposure, Sentinel-2 downscaling — need a national
  raster path the user has asked not to be used without sign-off; not needed for C1/C1b.
- Ideas H/I/J/K/L/N from `IDEA_REPORT.md` — unchanged deferral status.
