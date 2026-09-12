# Experiment Tracker — Shelter × Livestock Mortality

> Plan: `output/EXPERIMENT_PLAN_SHELTER_MORTALITY.md`. Locked design:
> `output/PREREGISTRATION_SHELTER_MORTALITY.md`.
> Fresh numbering (R001+). Not a continuation of the archived Stage 1–5 R001–R081, nor of the
> pasture-biomass tracker in `EXPERIMENT_TRACKER.md`.
>
> **Hard gate**: M5 does not start until M3/G1 (confined-paddock negative control) has been run and
> reported. Three prior investigations in this project were stopped by an equivalent gate that was
> reached too late; here it is scheduled before the mechanism block, not after.
>
> Panels are already built (M0 inputs complete). R001–R002 are already done and are recorded as
> such.
>
> **2026-09-09 — M0/R004, M2, M3 and M4 ran in one pass**
> (`src/agriwebb/run_shelter_mortality_analysis.py`, smoke-tested first). Full write-up:
> **`output/EXPERIMENT_RESULT_SHELTER_MORTALITY.md`**. Headline: the primary estimate is
> **ample RR 0.863 (0.679–1.096, p 0.23)** — null, and INCONCLUSIVE at this design's power
> (0.38 for RR 0.8), never evidence of no effect. **G4 fired** (residual Moran's I 0.27–0.30,
> p 0.001 — larger than Stage 1's fired 0.182). **G1 clears only because it is too imprecise to
> fail**: its CI, 0.51–3.18, contains the primary estimate. **G3 was not run as specified** — no
> 1,000-shuffle permutation p-value exists. The one non-null cell in the whole robustness grid is
> `cover_pp10` at **1.248, p 0.013**, reproducing the archived wrong-signed finding under corrected
> attribution and showing it to be measure-specific.
>
> **Owed before anything is claimed**: the G3 permutation p, a spatial correction answering G4, and
> a negative control with enough deaths to be capable of failing. The binding constraint on the
> study is **farms** — 90 for 80% power at RR 0.8, 403 at RR 0.9
> (`src/agriwebb/power_vs_farm_count.py`), which is what
> `src/agriwebb/export_shelter_cells_for_partner.py` exists to obtain.

| Run ID | Milestone | Purpose | System / Variant | Split | Metrics | Priority | Status | Notes |
|---|---|---|---|---|---|---|---|---|
| R001 | M0 | Build paddock×month panel | `build_paddock_month_panel.py` | 2019-01→2026-06 | rows, paddocks, farms, animal-days, deaths | MUST | **DONE** | 114,796 analysis-ready paddock-months, 3,361 paddocks, 37 farms, 42,397 head (arm1). 36/37 farms have ≥2 shade classes |
| R002 | M0 | Build farm×month panel | `build_farm_month_panel.py` | 2023-01→2025-12 | baseline by species/age/sex/breed | MUST | **DONE** | Reproduces design-notes §5 exactly: sheep 5.42%/yr, cattle 1.55%/yr |
| R003 | M0 | Model machinery: convergence, null calibration, power | `verify_model_machinery.py --coding three`, 200 within-farm permutations + 100 thinned draws per RR | sheep, arm1 | converged?, α, null rejection rate, power | MUST | **DONE** | Converges 9.9 s/fit, α=79 (MoM); null rejection **0.050** → cluster-robust SEs are correctly sized, **no bootstrap needed**. Power **0.82 / 0.38 / 0.14** at RR 0.7 / 0.8 / 0.9 — the design is power-limited for realistic effects |
| R003b | M0 | Power under the binary coding | `--coding binary`, 120 draws | sheep, arm1 | null rejection, power | MUST | **DONE** | Null rejection 0.033 (conservative); power 0.77 / 0.33 / 0.17; median estimate attenuated (0.75 @ truth 0.7) because `any` pools limited with ample. **Three-class stays primary** |
| R003c | M0 | Power under the continuous coding | `--coding continuous` (log m²/head, per SD), 120 draws | sheep, arm1 | null rejection, power | MUST | **DONE, NOT COMPARABLE** | Null rejection 0.025; power 0.73 / 0.45 / 0.25 — but the injected effect is per-SD, not a class contrast, so the implied truth is ~√rr and the apparent power advantage is a scale artefact. See pre-registration §9.1 caveat |
| R004 | M0 | Panel ↔ his view reconciliation | aggregate panel to farm-year vs `MONTHLY_FARM_DEATH_RATES_..._MOB` | 2023–2025, 37 farms | % difference in deaths and animal-days | MUST | **DONE** | **PASSES.** deaths +2.3%, animal-days −3.1% over 37 farms; per-farm median ratio 0.999 / 1.00. Gate was on animal-days (our panel counts only paddock-attributable grazing deaths) |
| R005 | M1 | Legacy-attribution companion build | `build_paddock_deaths.py --span-rule legacy` | all | deaths placed, % multi-paddock matches | MUST | TODO | Writes `_legacy`-suffixed outputs; already implemented |
| R006 | M1 | Stage 1 replication, legacy attribution | archived cross-sectional NB, property FE | grazing paddocks | RR per +10 pp cover | MUST | TODO | Target for comparison: archived R005 = 1.190 |
| R007 | M1 | Stage 1 replication, corrected attribution | same spec, corrected occupancy join | grazing paddocks | RR, Δ vs R006 | MUST | TODO | **C2**. Does the arbitrary tie-break explain the wrong sign? |
| R008 | M2 | **Primary estimate** | farm-FE NB, 3-class shade sufficiency (confirmed primary by R003/R003b) | sheep, arm1, 30 farms | RR(limited), RR(ample), CI, α by ML | MUST | **DONE** | ample **0.863 (0.679–1.096, p 0.23)**; limited 1.090. 68,060 pm, 1,810 paddocks, 30 farms, 36,040 deaths. α_ML = **33.05** (MoM gave 79). **INCONCLUSIVE at power 0.38 for RR 0.8**, not evidence of no effect |
| R009 | M2 | Companion RE fit | `glmmTMB nbinom2`, `(1\|farm)+(1\|region)` | same | TODO | For comparability with his cattle GLMM; a between+within blend, never the causal estimate. **Not run 2026-09-09** | TODO | For comparability with his cattle GLMM; a between+within blend, never the causal estimate |
| R010 | M2 | Dispersion baseline | intercept + offset only | same | α, AIC | MUST | TODO | α reported for the primary spec (33.05 ML) but the intercept-only baseline was **not fitted**. Stage 1 cross-section: α = 4.18 |
| R011 | M3 | **G1 confined-paddock negative control** | primary spec on yard/pen/feedlot/laneway | 6,202 paddock-months, 691 paddocks, 2,638 deaths | RR, CI | MUST | **DONE — PASSES WEAKLY** | ample **1.278 (0.515–3.175, p 0.60)**; limited 0.946. 5,957 pm, 488 paddocks, 46 farms, 2,294 deaths (fewer than the 6,202/691/2,638 advertised: `with_variation` drops no-variation farms here too). Opposite sign to grazing, so it does not meet the pre-registered failure condition — **but its CI contains the primary estimate, so it could not have failed**. See `EXPERIMENT_RESULT_SHELTER_MORTALITY.md` §5 |
| R012 | M3 | G2 Mundlak within/between | pooled NB + farm-mean of shade class | sheep, arm1 | within RR, between RR, difference | MUST | **DONE — UNINFORMATIVE** | within **0.911 (0.771–1.076)**; between **0.712 (0.072–7.03)**. The between CI spans two orders of magnitude, so the sign disagreement noted here is neither confirmed nor refuted |
| R013 | M3 | G3 permutation null | 1,000 within-farm shuffles of shade class | sheep, arm1 | permutation two-sided p | MUST | **PARTIAL** | **Not run as specified.** The script reuses the stored **200-draw** null from `verify_model_machinery` and reports only that the observed 0.863 lies inside its 95% body [0.737, 1.265]. **No 1,000-shuffle permutation p-value exists.** Owed before any claim |
| R014 | M3 | G4 residual spatial autocorrelation | Moran's I on centroids after farm FE | sheep, arm1 | I, p at 1/3/8 km | MUST | **DONE — GATE FIRED** | ❌ **I = 0.288 / 0.299 / 0.265 at knn 4/8/16, all p = 0.001** — larger than Stage 1's fired 0.182. Spatial structure survives farm FE. Deviation: kNN weights, not the planned 1/3/8 km bands (paddock density varies too much for a fixed radius) |
| R015 | M3 | G5 state-wise refits | primary spec by `GEO_STATE` | NSW 21, Vic 7, Tas 4, Qld 3, SA 2 farms | RR per state | MUST | **DONE** | NSW **0.776** (30,816 pm), Vic **0.741** (19,988), Tas **0.839** (9,870). SA and Qld dropped by the ≥3 farms / ≥50 deaths rule. Same direction in all three |
| R016 | M3 | G5b leave-one-farm-out | primary spec, 30 refits | sheep, arm1 | RR range, sign flips | MUST | **DONE** | 30 refits, RR **0.829–0.939**, **0 sign flips**. The most reassuring block in M3 |
| R017 | M4 | Move arm — arm7 (drop ≤7 d) | primary spec, arm7 outcome | sheep | RR, Δ | MUST | **DONE** | **0.795 (0.607–1.040, p 0.094)** |
| R018 | M4 | Move arm — arm7r (reassign to origin) | primary spec, arm7r outcome | sheep | RR, Δ | MUST | **DONE** | **1.078 (0.729–1.596, p 0.71)** — sign flips against arm7, on a choice that ought to be second-order |
| R019 | M4 | Occupancy rule — legacy | primary spec on legacy attribution | sheep | RR, Δ | MUST | TODO | Pairs with R007 at panel grain. **Not run 2026-09-09** (needs the R005 legacy build) |
| R020 | M4 | Exposure — continuous `cover_pp10` | primary spec, continuous canopy | sheep | RR per +10 pp | MUST | **DONE — NON-NULL** | ❌ **1.248 (1.048–1.486, p 0.013)** — the only non-null cell in the twelve-axis grid. Stage 1's 1.190 **reproduces** under corrected attribution, so the wrong sign is not a tie-break artefact. It is measure-specific: sufficiency 0.863, binary 0.925, shadow-free 0.998 |
| R021 | M4 | Exposure — binary none vs any | primary spec, binary | sheep | RR | MUST | **DONE** | **0.925 (0.756–1.132, p 0.45)**. Matches the primary in direction, so the simplicity check is satisfied |
| R022 | M4 | Exposure — shadow-free directional fraction | primary spec | sheep | RR | MUST | **DONE** | **0.998 (0.986–1.010, p 0.74)** — flat |
| R023 | M4 | Quality stratum | text-bearing `FATE_DETAILS` only | sheep | RR, Δ | MUST | TODO | 33% of head; a farm selector in disguise, so a stratum not a filter. **Not run 2026-09-09** |
| R024 | M4 | Management — rotational | primary spec | 30 farms, 101,112 paddock-months | RR | MUST | **DONE** | **0.943 (0.764–1.163)**, 59,485 pm |
| R025 | M4 | Management — set-stocked | primary spec | 7 farms, 13,684 paddock-months | RR | MUST | **DONE** | **0.560 (0.285–1.100)**, 8,575 pm — wide, as expected |
| R026 | M4 | Outcome unit — death records | primary spec, records not head | sheep | RR, Δ | MUST | **DONE** | **0.970 (0.839–1.120)** |
| R027 | M4 | Window — his 2023–2025 | primary spec | sheep | RR, Δ | MUST | **DONE** | **1.048 (0.887–1.238)**, 33,866 pm |
| R028 | M4 | Near-canopy zone sensitivity | primary spec + `pct_b_0_20`, `pct_b_20_40` | sheep | RR, Δ | NICE | TODO | Shadow-pilot follow-through. **Not run 2026-09-09** |
| R029 | M4 | Tornado assembly | collate R017–R028 | — | Δ RR per axis | MUST | TODO | Figure 3. **Not run**; the raw grid is in `shelter_mortality_results.json` → `M4_robustness` |
| R030 | M4 | Merino vs non-Merino | primary spec, Holm-corrected | sheep | RR per stratum | NICE | TODO | Merino carries 66% of sheep deaths here |
| R031 | M5 | Drought × shelter, base | primary spec + `shade_class × (SPEI-3 ≤ −1)` | 2,204 farm-months, 8,461 deaths, 32 farms | interaction RR | COND | COND — see note | G1 is null **on the letter of the rule only** (R011). A gate that cannot reject is not evidence, so M5 should not be treated as green-lit; `EXPERIMENT_RESULT_SHELTER_MORTALITY.md` §5 reads G1 as untested, not passed |
| R032 | M5 | + terrain × drought | R031 + channel 1 | same | interaction RR, % absorbed | COND | BLOCKED | Treed paddocks are gullies; gullies hold moisture |
| R033 | M5 | + pasture type × drought | R031 + channel 2 | same | interaction RR, % absorbed | COND | BLOCKED | `CROP_TYPE` |
| R034 | M5 | + distance-to-water × drought | R031 + channel 3 | 949 paddocks with water metrics | interaction RR, % absorbed | COND | BLOCKED | New covariate class from his paddock water metrics |
| R035 | M5 | Stocking-response placebo | does the farm destock treed paddocks differently in drought? | sheep | placebo coefficient | COND | BLOCKED | Channel 4 |
| R036 | M5 | Confined stratum × drought | R031 on the confined stratum | 6,202 paddock-months | interaction RR | COND | BLOCKED | Channel 5, mechanism-impossible |
| R037 | M5 | Channel attenuation table | collate R031–R036 | — | attenuation per channel | COND | BLOCKED | Table 5; the B6 lesson made explicit |
| R038 | M6 | Cattle secondary | primary spec, cattle | ~540 deaths/yr, 35 farms | RR, CI | NICE | TODO | Expected underpowered; report the CI, not a p-value |
| R039 | M6 | Age / sex strata | Holm-corrected or hierarchical shrinkage | sheep | forest plot | NICE | TODO | **0–6-month sheep class excluded** until the DB owner answers how lambs enter exposure |
| R040 | M6 | Figures and tables | — | — | — | MUST | TODO | Tables 1–5, Figures 1–3 |

**Legend**: MUST = required for the main paper · NICE = appendix · COND = conditional on the M3
gate · BLOCKED = must not start yet.
