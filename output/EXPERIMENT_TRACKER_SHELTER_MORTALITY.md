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

| Run ID | Milestone | Purpose | System / Variant | Split | Metrics | Priority | Status | Notes |
|---|---|---|---|---|---|---|---|---|
| R001 | M0 | Build paddock×month panel | `build_paddock_month_panel.py` | 2019-01→2026-06 | rows, paddocks, farms, animal-days, deaths | MUST | **DONE** | 114,796 analysis-ready paddock-months, 3,361 paddocks, 37 farms, 42,397 head (arm1). 36/37 farms have ≥2 shade classes |
| R002 | M0 | Build farm×month panel | `build_farm_month_panel.py` | 2023-01→2025-12 | baseline by species/age/sex/breed | MUST | **DONE** | Reproduces design-notes §5 exactly: sheep 5.42%/yr, cattle 1.55%/yr |
| R003 | M0 | Model machinery: convergence, null calibration, power | `verify_model_machinery.py --coding three`, 200 within-farm permutations + 100 thinned draws per RR | sheep, arm1 | converged?, α, null rejection rate, power | MUST | **DONE** | Converges 9.9 s/fit, α=79 (MoM); null rejection **0.050** → cluster-robust SEs are correctly sized, **no bootstrap needed**. Power **0.82 / 0.38 / 0.14** at RR 0.7 / 0.8 / 0.9 — the design is power-limited for realistic effects |
| R003b | M0 | Power under the binary coding | `--coding binary`, 120 draws | sheep, arm1 | null rejection, power | MUST | **DONE** | Null rejection 0.033 (conservative); power 0.77 / 0.33 / 0.17; median estimate attenuated (0.75 @ truth 0.7) because `any` pools limited with ample. **Three-class stays primary** |
| R003c | M0 | Power under the continuous coding | `--coding continuous` (log m²/head, per SD), 120 draws | sheep, arm1 | null rejection, power | MUST | **DONE, NOT COMPARABLE** | Null rejection 0.025; power 0.73 / 0.45 / 0.25 — but the injected effect is per-SD, not a class contrast, so the implied truth is ~√rr and the apparent power advantage is a scale artefact. See pre-registration §9.1 caveat |
| R004 | M0 | Panel ↔ his view reconciliation | aggregate panel to farm-year vs `MONTHLY_FARM_DEATH_RATES_..._MOB` | 2023–2025, 37 farms | % difference in deaths and animal-days | MUST | TODO | **Halt gate**: >2% mismatch stops everything downstream |
| R005 | M1 | Legacy-attribution companion build | `build_paddock_deaths.py --span-rule legacy` | all | deaths placed, % multi-paddock matches | MUST | TODO | Writes `_legacy`-suffixed outputs; already implemented |
| R006 | M1 | Stage 1 replication, legacy attribution | archived cross-sectional NB, property FE | grazing paddocks | RR per +10 pp cover | MUST | TODO | Target for comparison: archived R005 = 1.190 |
| R007 | M1 | Stage 1 replication, corrected attribution | same spec, corrected occupancy join | grazing paddocks | RR, Δ vs R006 | MUST | TODO | **C2**. Does the arbitrary tie-break explain the wrong sign? |
| R008 | M2 | **Primary estimate** | farm-FE NB, 3-class shade sufficiency (confirmed primary by R003/R003b) | sheep, arm1, 30 farms | RR(limited), RR(ample), CI, α by ML | MUST | TODO | The headline number. Nothing before M3 is a claim. **Caption must carry the power curve: 0.82/0.38/0.14 at RR 0.7/0.8/0.9** — a null here is inconclusive, not evidence of no effect |
| R009 | M2 | Companion RE fit | `glmmTMB nbinom2`, `(1\|farm)+(1\|region)` | same | RR, θ, DHARMa residuals | NICE | TODO | For comparability with his cattle GLMM; a between+within blend, never the causal estimate |
| R010 | M2 | Dispersion baseline | intercept + offset only | same | α, AIC | MUST | TODO | Report overdispersion honestly (Stage 1 cross-section: α = 4.18) |
| R011 | M3 | **G1 confined-paddock negative control** | primary spec on yard/pen/feedlot/laneway | 6,202 paddock-months, 691 paddocks, 2,638 deaths | RR, CI | MUST | TODO | **THE GATE.** Must be null. Stage 1's confined RR was 1.236 vs grazing 1.190 — that is what failure looks like |
| R012 | M3 | G2 Mundlak within/between | pooled NB + farm-mean of shade class | sheep, arm1 | within RR, between RR, difference | MUST | TODO | Between-farm Spearman is −0.37 while within was +1.19: the two disagree in sign |
| R013 | M3 | G3 permutation null | 1,000 within-farm shuffles of shade class | sheep, arm1 | permutation two-sided p | MUST | TODO | The reference distribution, not the asymptotic p |
| R014 | M3 | G4 residual spatial autocorrelation | Moran's I on centroids after farm FE | sheep, arm1 | I, p at 1/3/8 km | MUST | TODO | Stage 1's I = 0.182, p = 0.001 was a fired gate |
| R015 | M3 | G5 state-wise refits | primary spec by `GEO_STATE` | NSW 21, Vic 7, Tas 4, Qld 3, SA 2 farms | RR per state | MUST | TODO | Forest plot; Qld/SA expected uninformative |
| R016 | M3 | G5b leave-one-farm-out | primary spec, 30 refits | sheep, arm1 | RR range, sign flips | MUST | TODO | Stage 1: 0 sign flips, RR 1.09–1.22 |
| R017 | M4 | Move arm — arm7 (drop ≤7 d) | primary spec, arm7 outcome | sheep | RR, Δ | MUST | TODO | 10,828 events / 61,363 head |
| R018 | M4 | Move arm — arm7r (reassign to origin) | primary spec, arm7r outcome | sheep | RR, Δ | MUST | TODO | What the DB owner actually does; 87.9% of ≤7 d deaths have a known origin |
| R019 | M4 | Occupancy rule — legacy | primary spec on legacy attribution | sheep | RR, Δ | MUST | TODO | Pairs with R007 at panel grain |
| R020 | M4 | Exposure — continuous `cover_pp10` | primary spec, continuous canopy | sheep | RR per +10 pp | MUST | TODO | Direct comparison to Stage 1's headline |
| R021 | M4 | Exposure — binary none vs any | primary spec, binary | sheep | RR | MUST | TODO | Simplicity check: if this matches, the paper uses it |
| R022 | M4 | Exposure — shadow-free directional fraction | primary spec | sheep | RR | MUST | TODO | Revision 3's axis (`EXPERIMENT_RESULT.md` §7) |
| R023 | M4 | Quality stratum | text-bearing `FATE_DETAILS` only | sheep | RR, Δ | MUST | TODO | 33% of head; a farm selector in disguise, so a stratum not a filter |
| R024 | M4 | Management — rotational | primary spec | 30 farms, 101,112 paddock-months | RR | MUST | TODO | The move rules bite here and not on set-stocked farms |
| R025 | M4 | Management — set-stocked | primary spec | 7 farms, 13,684 paddock-months | RR | MUST | TODO | Expected wide CI |
| R026 | M4 | Outcome unit — death records | primary spec, records not head | sheep | RR, Δ | MUST | TODO | A 500-head bulk entry is one event, not 500 |
| R027 | M4 | Window — his 2023–2025 | primary spec | sheep | RR, Δ | MUST | TODO | Comparability with his study window |
| R028 | M4 | Near-canopy zone sensitivity | primary spec + `pct_b_0_20`, `pct_b_20_40` | sheep | RR, Δ | NICE | TODO | Shadow-pilot follow-through |
| R029 | M4 | Tornado assembly | collate R017–R028 | — | Δ RR per axis | MUST | TODO | Figure 3 |
| R030 | M4 | Merino vs non-Merino | primary spec, Holm-corrected | sheep | RR per stratum | NICE | TODO | Merino carries 66% of sheep deaths here |
| R031 | M5 | Drought × shelter, base | primary spec + `shade_class × (SPEI-3 ≤ −1)` | 2,204 farm-months, 8,461 deaths, 32 farms | interaction RR | COND | BLOCKED by R011 | Only runs if G1 is null |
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
