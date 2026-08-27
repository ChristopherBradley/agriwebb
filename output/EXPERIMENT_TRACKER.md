# Experiment Tracker — Tree Cover vs Livestock Mortality

Sample (unless noted): Australian paddocks, `PASTURE_STATE == Grazing`, `animal_days >= 10,000`,
bookkeeping-artefact deaths removed. Outcome `deaths_head`, offset `log(animal_days)`,
cluster-robust SE by property cluster.

| Run ID | Milestone | Purpose | System / Variant | Split | Metrics | Priority | Status | Notes |
|--------|-----------|---------|------------------|-------|---------|----------|--------|-------|
| R001 | M0 | Zonal extraction | 256-bin height histogram per paddock, accumulated across tiles | all 7,018 | px count, cover frac @1/2/3/5 m, mean height | MUST | DONE | 128 tiles, 18.5 GB; 190 paddocks span tiles |
| R002 | M0 | Buffer extraction | same, 100 m external ring | all 7,018 | cover frac @2 m, buffer | MUST | DONE | feeds B4.4 |
| R003 | M0 | Sanity gates B0.1–B0.5 | — | all | area agreement, px-count agreement, cluster homogeneity, offset identity | MUST | DONE | **gate: homogeneity >= 0.90** |
| R004 | M1 | Main anchor | Poisson GLM + FE | analysis sample | RR, CI, AIC | MUST | DONE | reference spec |
| R005 | M1 | Main anchor | **Negative Binomial GLM + FE** | analysis sample | **RR per +10pp cover, 95% CI** | MUST | DONE | **RR 1.190 [1.040,1.361] p=0.011 — POSITIVE, opposite of C1** |
| R006 | M1 | Main anchor | Quasi-Poisson + FE | analysis sample | RR, dispersion | MUST | DONE | dispersion cross-check |
| R007 | M2 | Naive baseline | NB, no FE | analysis sample | RR | MUST | DONE | shows the confounded answer |
| R008 | M2 | Primary FE | NB + property FE | analysis sample | RR | MUST | DONE | = R005 |
| R009 | M2 | Random intercepts | NB + property RE | analysis sample | RR, ICC | MUST | DONE | efficiency comparison |
| R010 | M2 | Mundlak | NB + within & between cover | analysis sample | within vs between coef | MUST | DONE | **Table 2, Figure 2** |
| R011 | M3 | Ablation S0 | cover + offset only | analysis sample | coef | MUST | DONE | trajectory start |
| R012 | M3 | Ablation S1 | + log(area_ha) | analysis sample | coef | MUST | DONE | |
| R013 | M3 | Ablation S2 | + MAIN_SPECIES | analysis sample | coef | MUST | DONE | |
| R014 | M3 | Ablation S3 | + stocking intensity | analysis sample | coef | MUST | DONE | |
| R015 | M3 | Ablation S4 | + perimeter/area | analysis sample | coef | MUST | DONE | |
| R016 | M3 | Ablation S5 | + record-span length | analysis sample | coef | MUST | DONE | |
| R017 | M3 | Ablation S6 | + property FE | analysis sample | coef | MUST | DONE | **Figure 1** |
| R018 | M3 | Dose-response | cover quintiles + RCS spline (4 knots) | analysis sample | bin RRs, spline, dAIC | MUST | DONE | **Figure 3** |
| R019 | M4 | Residual Moran's I | kNN k=8, pre/post FE | analysis sample | I, p | MUST | **DONE — FAILED** | I=0.325 no-FE -> 0.182 with FE, both p=0.001; CIs understated |
| R020 | M4 | Leave-one-property-out | NB + FE, refit x N properties | analysis sample | coef distribution | MUST | DONE | |
| R021 | M4 | Spatial block CV | hold out whole property clusters | analysis sample | coef stability across folds | MUST | DONE | stability, not skill |
| R022 | M4 | Threshold sweep | cover @ 1/2/3/5 m, interior | analysis sample | RR x 4 | MUST | DONE | MAUP |
| R023 | M4 | Extent sweep | cover @ 1/2/3/5 m, +100 m buffer | analysis sample | RR x 4 | MUST | DONE | **Table 3**, appendix A2 |
| R024 | M4 | Cluster-eps sweep | eps = 1/3/8 km | analysis sample | RR x 3 | MUST | DONE | FE grouping sensitivity |
| R025 | M5 | **Negative control** | Yard/Feedlot/Laneway paddocks | n=376 | RR — expect null | MUST | **DONE — FAILED** | **RR 1.236, p=1.8e-5 — NOT null; shelter reading of B1 invalidated** |
| R026 | M5 | Exposure grid | animal_days >= 1k | varies | RR | MUST | DONE | |
| R027 | M5 | Exposure grid | animal_days >= 50k | varies | RR | MUST | DONE | |
| R028 | M5 | Bookkeeping records | with vs without cleanup deaths | analysis sample | RR x 2 | MUST | DONE | free-text identified |
| R029 | M5 | Zero-inflation | ZINB vs NB | analysis sample | Vuong, AIC | MUST | DONE | ~2/3 zeros |
| R030 | M5 | Species split | sheep-only | n~541 | RR | MUST | DONE | |
| R031 | M5 | Species split | cattle-only | n~395 | RR | MUST | DONE | |
| R032 | M5 | Consolidate | all results -> report | — | — | MUST | DONE | `output/experiment/EXPERIMENT_RESULT.md` |
| R033 | M6 | Re-run on shelterbelt layers | swap exposure layer, repeat M0–M5 | — | — | NICE | BLOCKED | waiting on user's national layers |
| R034 | B6 | Cold-stress event windows | paddock-day panel x BARRA-R2 | — | interaction coef | NICE | DEFERRED | `/g/data/ob53/BARRA2` confirmed local |


**Outcome (2026-08-26):** M0-M5 complete, R001-R031 executed. C1 FAILS (sign opposite and negative control non-null), C2 PARTIAL (within-property leg passes, spatial-independence leg fails), anti-claim A1 SUPPORTED. See `output/experiment/EXPERIMENT_RESULT.md`.

## Stage 2 runs (2026-08-26)

| Run ID | Purpose | Result | Status |
|--------|---------|--------|--------|
| R035 | cover vs distance to infrastructure | +0.05 pp/e-fold, p=0.49 | DONE — hypothesis leg fails |
| R035b | cover vs distance to property core | −0.54 pp/e-fold, p=0.038 | DONE |
| R036 | mortality vs distance to infrastructure | RR 0.991 [0.897,1.095], p=0.86 | DONE — hypothesis leg fails |
| R037 | does distance absorb the cover effect? | 1.211 → 1.216, no absorption | DONE — **refuted** |
| R038 | cover effect near vs far from core | 0.94 vs 1.34, interaction p=0.0007 | DONE — strong moderation |
| R038c | is 'far' just 'large'? | corr 0.095; holds in all size terciles | DONE |
| R039 | is unimproved country more treed? | +3.37 pp, p=0.0008 | DONE — yes |
| R040 | does pasture class absorb the effect? | 1.249 → 1.275, no absorption | DONE — **refuted** |
| R041 | effect within each pasture class | unimproved 1.230, improved 1.387 | DONE — present in both |
| R041b | pasture × distance joint strata | near 0.91/1.02, far 1.50/1.35 | DONE — **Figure 5** |
| R042 | B6 primary case-crossover | chill 1.034 ns; chill×cover **1.130**, p=3.5e-11 | DONE — **wrong sign** |
| R043 | same-day chill window | chill×cover 1.055, p=2.0e-4 | DONE |
| R044 | chill components × cover | tasmin 0.843, rain 1.066, wind ns | DONE |
| R045 | sheep-only | chill×cover 0.974, p=0.60 | DONE — **null in the key species** |
| R046 | cattle-only | chill×cover 1.104, p=0.070 | DONE |
| R047 | cold season May–Sep | chill×cover 1.097, p=0.0014 | DONE |
| R048 | multi-head events ≥5 head | chill×cover 1.211, p=6.8e-13 | DONE |
| R049 | **weekday falsification test** | weekend OR **0.442**, p=2.6e-120 | DONE — **B6 design invalidated** |
| R050 | weekday pattern × cover | OR 0.954, p=0.16 | DONE |

**Stage 2 outcome:** both named confounders refuted; effect localised to paddocks far from the
operational core; B6 executed but its outcome variable is partly a data-entry date. See
`output/experiment/EXPERIMENT_RESULT_STAGE2.md`.

## Stage 3 runs (2026-08-26) — Snowflake re-pull

| Run ID | Purpose | Result | Status |
|--------|---------|--------|--------|
| — | schema probe (metadata only) | found CREATION_DATE / LATEST_EVENT_DATE / LAST_MODIFIED_DATE + terrain & daily-load views | DONE |
| R051 | true FARM_ID vs DBSCAN proxy | 1.1869 vs 1.1898 — 0.25% apart | DONE — **proxy vindicated** |
| R052 | cluster vs truth, all 6,792 paddocks | homogeneity 0.953, completeness 0.913 | DONE |
| R053 | cover vs terrain | slope +14.05 pp/log-unit, p=8.6e-5 | DONE — trees are on steep ground |
| R054 | mortality vs terrain | slope RR 1.273, p=0.53 | DONE — deaths are not |
| R055 | does terrain absorb the effect? | 1.187 → 1.238 | DONE — **refuted** |
| R056 | cover effect by slope stratum | flat 1.089 ns, steep 1.281 p=0.00016 | DONE — moderator only |
| R057 | entry lag vs cover | β=−0.005, p=0.83 | DONE — no relationship |
| R058 | B6, entry lag ≤ 2 days | chill×cover **1.163**, p=9.7e-13 | DONE — **stronger, not weaker** |
| R059 | B6, entry lag ≤ 7 days | chill×cover 1.139, p=4.2e-11 | DONE |
| R060 | B6, backfilled > 30 days | chill×cover 1.021, p=0.72 | DONE — attenuated as expected |

**Stage 3 outcome:** five candidate explanations now refuted (infrastructure, land quality,
terrain, recording delay, cluster proxy). No shelter effect at any stage. Association robust and
unexplained. See `output/experiment/EXPERIMENT_RESULT_STAGE3.md`.

## Stage 4 runs (2026-08-26) — executing Stage 3's next steps

| Run ID | Purpose | Result | Status |
|--------|---------|--------|--------|
| R061 | lambing season, approx exposure | RR 1.071, p=0.28 (null) | DONE — superseded by R069 |
| R062 | other months, approx exposure | RR 1.262, p=0.003 | DONE — superseded by R070 |
| R063 | season interaction, approx exposure | ratio 0.867, p=0.008 | DONE |
| R069 | **lambing season, TRUE monthly exposure** | **RR 0.815 [0.692,0.958], p=0.013** | DONE — **significant protective, new finding** |
| R070 | other months, TRUE monthly exposure | RR 1.077, p=0.60 (null) | DONE |
| R067 | at-risk pool comparison | proxy median 21d vs real median 882d | DONE — 42x undercount |
| R068 | correlation of the two at-risk measures | corr 0.445 | DONE |
| R071 | B6 primary, real at-risk pool | chill×cover **1.096**, p=9.4e-9 | DONE — **confirms Stage 3, not an artefact** |
| R072 | sheep-only, real at-risk | 0.959, p=0.29 (null) | DONE |
| R073 | cattle-only, real at-risk | 1.101, p=0.035 | DONE |
| R074 | BARRA vs SILO weather agreement | tmin r=0.76, **rain r=0.17** | DONE — BARRA rain is a poor match |
| R075 | blended SILO+BARRA chill, primary | OR 0.949, p=0.46 | DONE — **refuted on verification, see below** |
| R076 | blended chill, sheep-only | OR 0.592, p=0.034 | DONE — **refuted, n=248 selection artefact** |
| R077 | blended chill, cattle-only | OR 1.597, p=0.15 (ns) | DONE |
| — | verification: BARRA chill on the SAME 935-stratum subset | OR 1.013, p=0.85 (null) | DONE — **proves R075/R076 were selection, not measurement** |

**Stage 4 outcome:** predation/lambing refined into a genuine new finding (lambing-season
protection, appropriately caveated); B6's cold-stress conclusion confirmed against the real
at-risk pool; a SILO-driven reversal was checked and refuted before being reported as real.
Standing Stage 1 conclusion unchanged. See `output/experiment/EXPERIMENT_RESULT_STAGE4.md`.

## Stage 5 runs (2026-08-27) — chasing the lambing-season finding (Stage 4 next step #1)

| Run ID | Purpose | Result | Status |
|--------|---------|--------|--------|
| R078 | sheep-only, lambing season, true exposure | RR 0.953, p=0.70 | DONE — **effect nulls out, not strengthens** |
| R079 | sheep-only, other months, true exposure | RR 1.046, p=0.91 | DONE |
| R080 | sheep-only, formal season interaction | ratio 0.749, p=0.43, n=522 | DONE — ns |
| R081 | all-species interaction, true exposure (script-ified reproduction of Stage 4's inline number) | ratio 1.005, p=0.98, n=3042 | DONE — same conclusion as Stage 4's cited 0.934/p=0.70 |
| — | coverage-gap root cause | `ANIMAL_LOAD_PER_PADDOCK_DAILY` = 2021-01-01 to 2021-09-01 only, 100% of 12.4M rows | DONE — **source table is an 8-month single-year window, not a pull bug** |
| — | coverage vs onboarding date | 99.8% of covered paddocks predate 2021-09-01 vs 15.2% of uncovered | DONE — coverage is a near-deterministic onboarding split |

**Stage 5 outcome:** both of Stage 4's proposed checks came back against the lambing-season
finding — sheep-only restriction moves the estimate to null, and the 53% coverage gap is an
onboarding-cohort artefact from a source table that only has 8 months of data from a single year
(2021), not a genuine multi-year monthly exposure panel. The lambing-season result is downgraded
from "real, caveated" to "not currently supportable" pending a proper multi-year exposure pull.
Stage 1's canopy-mortality association remains unexplained. See
`output/experiment/EXPERIMENT_RESULT_STAGE5.md`.
