# Experiment Result — Tree Cover and Livestock Mortality

> Plan: `output/EXPERIMENT_PLAN.md` · Tracker: `output/EXPERIMENT_TRACKER.md`
> Upstream scoping: `output/LIVESTOCK_DEATHS.md`
> Track: **B (Spatial / GIScience)** · Date: 2026-08-26
> Runs executed: **R001–R031** (M0–M5 complete). R033/R034 not run — gated by design.

## 1. Summary

Canopy cover was extracted from the 1 m DINOv3 CHM v2 for 6,792 Australian AgriWebb paddocks and
regressed against all-cause livestock mortality with animal-days as the exposure offset and
property fixed effects. **The primary claim fails, and it fails in an informative way.**

The association is **positive and significant, not negative**: a +10 percentage-point increase in
paddock canopy cover comes with a **19% higher** mortality rate within the same property
(RR 1.190, 95% CI 1.040–1.361, p = 0.011). It survives every covariate in the ablation, every
canopy threshold, both measurement extents, all three clustering radii, leave-one-property-out,
and spatial block CV.

**It also survives the negative control, which is what sinks it.** In yards, feedlots, laneways
and pens — where stock are confined and cannot be sheltered by paddock trees — canopy cover
predicts mortality just as strongly (RR 1.236, CI 1.122–1.362, p = 1.8 × 10⁻⁵). A shelter
mechanism cannot operate there. Two pre-registered gates fired against the analysis: the
non-null negative control (B5) and significant residual spatial autocorrelation after fixed
effects (B4.1, Moran's *I* = 0.182, p = 0.001).

**The conclusion is not that trees increase mortality.** It is that paddock canopy cover is
marking something else — most plausibly proximity to infrastructure and the way stock are
managed near it — and that this cross-sectional design cannot separate that from shelter. The
result is a well-powered null on the shelter hypothesis, not evidence against trees.

## 2. Per-Claim Outcomes

| Claim | Success criterion | Observed | Verdict |
|---|---|---|---|
| **C1** — more canopy → lower mortality within property | RR < 1, CI excluding 1, stable under adjustment, monotone dose–response | RR = **1.190** (CI 1.040–1.361). Sign is opposite. Dose–response monotone but *upward* (top quintile RR 1.504). Negative control non-null. | ❌ **FAIL** |
| **C2** — the association is property-internal, not a between-property/spatial artefact | Mundlak within-component holds; residual Moran's *I* ns after FE; stable under LOO and spatial CV | Within-component holds (Mundlak within RR 1.147, CI 1.013–1.298; between−within 0.845, p = 0.51 — no between-property component). LOO 1.092–1.224, 0 sign flips. Spatial CV 1.152–1.218. **But residual Moran's *I* = 0.182, p = 0.001 after FE.** | ⚠️ **PARTIAL** — within-property leg passes, spatial-independence leg fails |
| **A1** (anti-claim) — the coefficient is a size/stocking/denominator artefact rather than shelter | Effect stable under stepwise entry; **negative control null** | Effect stable (1.089 → 1.238 across S0–S6), so it is not paddock size or stocking. **Negative control is NOT null** (RR 1.236, p = 1.8 × 10⁻⁵), at the same magnitude as the main effect. | ✅ **ANTI-CLAIM SUPPORTED** — the association is confounded |

Per `EXPERIMENT_PLAN.md` B5: *"a non-null negative control invalidates B1 and the analysis stops
there."* That gate is honoured — no shelter interpretation is drawn from R005.

## 3. Key Numbers

### Analysis sample
3,985 grazing paddocks · 154 property clusters · 51,609 deaths · **599 million animal-days** ·
51% of paddocks recorded zero deaths. Fixed-effect models use 3,399 paddocks / 93 properties
(586 paddocks in 61 properties with zero deaths carry no identified fixed effect and are dropped).

### Main anchor — B1 (Table 1)
| Run | Model | n | properties | RR per +10 pp cover | 95% CI | p |
|---|---|---|---|---|---|---|
| R004 | Poisson + property FE | 3,399 | 93 | 1.439 | 1.078–1.920 | 0.013 |
| **R005** | **Negative Binomial + property FE (primary)** | **3,399** | **93** | **1.190** | **1.040–1.361** | **0.011** |
| R006 | Quasi-Poisson + property FE | 3,399 | 93 | 1.439 | 1.078–1.920 | 0.013 |

Dispersion α = 4.18 — severe overdispersion, so the NB estimate is the one to read; Poisson and
quasi-Poisson agree in sign and overstate the magnitude, exactly as expected.

### Negative control — B5 (the decisive result)
| Sample | n | properties | RR | 95% CI | p |
|---|---|---|---|---|---|
| Grazing paddocks (shelter possible) | 3,399 | 93 | 1.190 | 1.040–1.361 | 0.011 |
| **Yards / feedlots / laneways / pens (shelter impossible)** | **166** | **22** | **1.236** | **1.122–1.362** | **1.8 × 10⁻⁵** |

### Within vs between property — B2 (Table 2)
| Specification | RR | 95% CI | p |
|---|---|---|---|
| R007 pooled, no property control | 1.123 | 0.983–1.283 | 0.086 |
| R008 property fixed effects | 1.190 | 1.040–1.361 | 0.011 |
| R009 GEE Poisson exchangeable (RE analogue) | 1.404 | 1.037–1.900 | 0.028 |
| R010 Mundlak — within component | 1.147 | 1.013–1.298 | 0.031 |
| R010 Mundlak — between minus within | 0.845 | — | 0.513 |

The between-property component is indistinguishable from zero. The signal is entirely a
*within-property* contrast — which is what C2 asked for, and is why the negative control was
needed to interpret it. 110 of 154 properties carry real within-property cover variation (median
within-property SD 4.1 pp), so the design is identified.

### Confound ablation — B3 (Figure 2)
1.089 (cover only) → 1.177 (+area) → 1.123 (+species) → 1.175 (+stocking) → 1.160 (+shape) →
1.176 (+geography) → **1.238 (+property FE)**. No covariate removes it.

### Dose–response — B3 (Figure 4)
Relative to the zero-cover quintile: Q2 (0.5 pp) 1.233, Q3 (2.0 pp) 1.307, Q4 (5.7 pp) 1.219,
**Q5 (16.3 pp) 1.504 (CI 1.058–2.138)**. Broadly monotone upward. Spline barely beats linear
(ΔAIC = −2.5), so a linear term is adequate.

### Robustness — B4/B5
| Check | Result |
|---|---|
| MAUP: canopy threshold 1/2/3/5 m, interior | 1.177 / 1.190 / 1.202 / 1.227 |
| MAUP: same, + 100 m external buffer | 1.225 / 1.237 / 1.249 / 1.272 |
| Cluster radius 1 / 3 / 8 km | 1.145 / 1.190 / 1.182 |
| Leave-one-property-out (154 refits) | 1.092–1.224, **0 sign flips** |
| Spatial block CV (5 property-blocks) | 1.152–1.218 |
| Exposure ≥ 1k / 10k / 50k animal-days | 1.154 / 1.190 / 1.178 |
| Bookkeeping records removed | 1.170 (CI 1.016–1.348) |
| Zero-inflation (ZINB vs NB) | NB preferred (AIC 18,984 vs 18,988) — no structural zeros |
| **Sheep-only paddocks** (n = 632) | 1.200 (0.988–1.458), p = 0.066 |
| **Cattle-only paddocks** (n = 830) | 0.920 (0.756–1.120), p = 0.407 |

The species split fails its pre-registered ordering in an interesting way: cattle show **no**
association at all, sheep a weak positive one. If shelter were driving anything, sheep should
show a *protective* effect and show it most strongly.

Cover measured over the paddock **plus a 100 m external ring** gives a consistently *larger*
positive coefficient than cover inside the fence — the opposite of what a shelter mechanism
predicts, and consistent with the confounder being about where a paddock sits rather than what
grows in it.

## 4. Diagnostics

**Block 0 sanity — all gates passed.**

| Gate | Result |
|---|---|
| B0.1 area agreement (px count × cos²lat vs `area_ha`) | median ratio **1.0019** (p05 1.0006, p95 1.0042) ✅ |
| B0.2 tile-spanning accumulation | only **7 / 6,792** paddocks off by > 5% ✅ |
| B0.3 property-cluster recovery vs 2,333 known farm ids | homogeneity **0.945** (gate ≥ 0.90), completeness 0.922, ARI 0.803 ✅ |
| B0.4 offset reproduces published rate | exact ✅ |
| B0.5 tile coverage | 226 uncovered paddocks are all non-Australian and carry **0** deaths ✅ |

**B4.1 residual spatial autocorrelation — FAILED.** Moran's *I* on deviance residuals, k = 8
nearest neighbours, 999 permutations: **0.325 (p = 0.001) without FE → 0.182 (p = 0.001) with
property FE.** Fixed effects removed 44% of the spatial structure and left the rest. Per plan,
this means the reported confidence intervals are too narrow and no inference here is final
without a spatial error model. It also independently corroborates the negative control: something
spatially structured and unmodelled is driving both.

**Spatial checks considered and skipped** (with reasons, per plan):
- *GWR / MGWR* — skipped. The hypothesis is a paddock-scale mechanism, not spatially varying
  coefficients, and property FE already absorbs regional variation. Given B4.1's result this is
  now worth revisiting, and is listed in Next Steps.
- *Alternative spatial weight matrices (queen / rook / distance-band)* — skipped. Paddocks are
  irregular and non-tessellating, so kNN is the only defensible weighting; three arbitrary
  alternatives would add noise, not evidence.
- *Wind-direction-aware leeward shelter* — deferred to the shelterbelt-layer re-run (R033).

## 5. Intermediate Artifacts

All under `output/experiment/data/` — see `data/README.md` for the full index and schemas.

| File | Content |
|---|---|
| `analysis_table.parquet` / `features.gpkg` | one row per paddock: cover metrics, covariates, property cluster, sample flags (gpkg for QGIS) |
| `hist_canopy_height_v2_{interior,buf100m}.parquet` | 256-bin canopy-height histograms — every threshold metric derives from these |
| `cover_canopy_height_v2_{interior,buf100m}.csv` | cover fractions at 1/2/3/5 m + mean height |
| `regression_coefficients.csv` | all 20 fitted specifications, R004–R031 |
| `metrics.json` | Mundlak, dose–response, Moran's *I*, LOO, spatial CV, MAUP, ZINB |
| `maup_sweep.csv`, `dose_response.csv` | figure inputs |
| `diagnostics.json` | Block 0 gate results |

Figures in `output/experiment/figures/`: `fig1_negative_control.png` (decisive),
`fig2_coefficient_trajectory.png`, `fig3_within_between.png`, `fig4_dose_response.png`,
`figA2_maup_sensitivity.png`.

## 6. Known Limitations and Deviations from Plan

1. **Residual spatial autocorrelation invalidates the reported CIs.** Stated above; the point
   estimates are stable, the uncertainty is understated.
2. **Property identity is inferred, not known.** `farm_id` is null for the 4,685 zero-death
   paddocks because the raw `beta_records_<date>.csv` bridge is not synced to gadi. DBSCAN
   clusters at 3 km were validated at homogeneity 0.945 and the estimate is stable across 1/3/8 km,
   but syncing that CSV would remove the assumption entirely.
3. **R028 is weaker than planned.** The bookkeeping-artefact phrases quoted in
   `LIVESTOCK_DEATHS.md` ("Historic Culls cleanup", "THESE ANIMALS WHERE DUPLICATES", 2,019 head)
   **do not occur** in the attributed CSV on gadi. The filter matches only what is present here —
   7 records / 927 head. The sensitivity check therefore excludes far less than intended.
4. **S5 was substituted.** The plan's "record-span length" covariate is not computable: the
   occupancy-span file is not on gadi, and span is only defined for paddocks that recorded a death,
   so using it would condition on the outcome. Geographic position (lat/lon) was substituted — it
   guards the same confound and is computable. Documented in the code.
5. **R029 without fixed effects.** ZINB will not converge with 93 property dummies; it was fitted
   against an NB also without FE, so the AIC comparison is internally valid but not FE-adjusted.
6. **Negative control is small** (166 paddocks, 22 properties). Its CI is nonetheless *tighter*
   than the main effect's and excludes 1 by four orders of magnitude, so the conclusion does not
   rest on a marginal p-value. Still, a larger confined-stock sample would strengthen it.
7. **No causal claim is made or supported.** This is cross-sectional.

## 7. What This Means for Next Steps

> **Both steps below were executed on 2026-08-26. Results: `EXPERIMENT_RESULT_STAGE2.md`.**
> Step 2 refuted the infrastructure hypothesis proposed here (and a land-quality alternative);
> step 1 ran but found that `OBSERVATION_DATE` is largely a data-entry date, which invalidates
> the B6 design on this pull. The claim verdicts in section 2 are unchanged.

The cross-sectional design is exhausted — it cannot separate shelter from siting, and the
negative control proves the confounding is real rather than hypothetical. Two things follow:

1. **Run B6 (cold-stress event windows).** This is now the priority rather than an extension.
   It makes each paddock its own control, so any time-invariant siting confound — including
   whatever is driving the negative control — differences out. BARRA-R2 is confirmed local at
   `/g/data/ob53/BARRA2`, so no Snowflake pull is needed. The design is already specified.
2. **Identify the confounder before re-running on the shelterbelt layers.** The leading candidate
   is infrastructure proximity: yards, laneways and homestead paddocks are both treed (windbreaks,
   gardens, remnant vegetation) and are where sick or at-risk stock get moved and where deaths are
   most reliably observed. That is a testable hypothesis — distance-to-homestead / distance-to-yard
   is derivable from the paddock geometry and `PASTURE_STATE`, and adding it as a covariate would
   show whether it absorbs the effect. Swapping in richer shelter layers (R033) before this is
   understood would only measure the same confound more precisely.
