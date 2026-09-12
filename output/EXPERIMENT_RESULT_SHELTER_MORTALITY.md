# Experiment Result — Shelter × Livestock Mortality (M0/R004, M2, M3, M4)

> Plan: `output/EXPERIMENT_PLAN_SHELTER_MORTALITY.md` · Tracker:
> `output/EXPERIMENT_TRACKER_SHELTER_MORTALITY.md` · Locked design:
> `output/PREREGISTRATION_SHELTER_MORTALITY.md`
> Track: **B (Spatial / GIScience)** · Runs landed 2026-09-09, written up 2026-09-12
> Script: `src/agriwebb/run_shelter_mortality_analysis.py` (commit `7402d5b`) ·
> Results: `output/data-scoping/shelter_mortality_results.json` ·
> Log: `output/data-scoping/shelter_mortality_analysis.log`
> Runs executed: **R004, R008, R011–R018, R020–R022, R024–R027** (+ a species=all fit not in the
> tracker). **R005–R007, R009, R010, R019, R023, R028–R030 NOT run.** M5 (R031–R037) not started.

## 1. Summary

The primary estimate is **null and, at this design's power, uninformative**: ample vs none
**RR 0.863 (0.679–1.096, p = 0.23)** on 68,060 paddock-months, 1,810 paddocks, 30 farms, 36,040
sheep deaths. The point estimate lies **inside** the within-farm permutation null's 95% body
[0.737, 1.265].

Per the pre-commitment made in `EXPERIMENT_TRACKER_SHELTER_MORTALITY.md` R008 and restated in the
script's own output, this is **INCONCLUSIVE, not evidence of no effect**. Simulated power on this
panel is 0.82 / 0.38 / 0.14 at RR 0.7 / 0.8 / 0.9 — a real 20% reduction is missed more often than
it is found. The estimate is not a null result; it is a result the study could not have obtained
reliably either way.

Three things are nevertheless learned, and they are the substantive output of this block:

- **G4 fired.** Residual Moran's I after farm FE is **0.27–0.30, p = 0.001** at k = 4, 8 and 16.
  This is *larger* than Stage 1's I = 0.182, p = 0.001 — the value the pre-registration §3.3 names
  as an example of a fired gate. Spatial structure survives the farm fixed effects, so clustering
  on the farm is not the whole correction the design assumed.
- **G1 clears on the letter of the rule, but could not have failed.** The confined-paddock negative
  control returns ample RR 1.278 — opposite in sign to the grazing 0.863, so it does not meet the
  pre-registered failure condition ("the same sign and magnitude"). But its CI is **0.51–3.18**,
  which *contains the primary estimate*. The gate passes because it has almost no power to fail,
  not because the confound was ruled out. See §5.
- **The wrong-signed cover finding reproduces, and is specific to the crude exposure.** Swapping
  exposure for the plain `cover_pp10` of the archived investigations returns **RR 1.248
  (1.048–1.486, p = 0.013)** — the only non-null cell in the entire twelve-axis robustness grid —
  while shade sufficiency (0.863), binary any-shade (0.925) and the shadow-free directional
  fraction (0.998) are all null. See §6.

## 2. Per-Run Outcomes

| Run | Gate / axis | Result | Verdict |
|---|---|---|---|
| R004 | Reconciliation vs his `MONTHLY_FARM_DEATH_RATES_..._MOB` | animal-days −3.1%, deaths +2.3%, 37 farms; per-farm median ratio 0.999 (animal-days) and 1.00 (deaths) | ✅ **PASS** |
| R008 | **Primary estimate** | ample 0.863 (0.679–1.096, p 0.23); limited 1.090 (0.796–1.494, p 0.59) | ⚠️ **NULL — INCONCLUSIVE at 0.38 power** |
| R013 | G3 permutation null | observed 0.863 inside the 95% body [0.737, 1.265] | ⚠️ **PARTIAL** — reused the stored 200-draw null, no fresh 1,000-shuffle p (§4) |
| R011 | **G1 confined negative control** | ample 1.278 (0.515–3.175, p 0.60); limited 0.946. 5,957 paddock-months, 488 paddocks, 46 farms, 2,294 deaths | ⚠️ **PASSES WEAKLY** — CI contains the primary |
| R012 | G2 Mundlak within/between | within 0.911 (0.771–1.076); between 0.712 (0.072–7.03) | ⚠️ **UNINFORMATIVE** — between CI spans two orders of magnitude |
| R014 | **G4 residual Moran's I** | I = 0.288 / 0.299 / 0.265 at knn 4 / 8 / 16, all p = 0.001 | ❌ **FIRED** |
| R015 | G5 state-wise | NSW 0.776 (n 30,816), Vic 0.741 (19,988), Tas 0.839 (9,870). SA and Qld dropped by the ≥3 farms / ≥50 deaths rule | ✅ **CONSISTENT** — same direction in all three |
| R016 | G5b leave-one-farm-out | 30 refits, RR 0.829–0.939, **0 sign flips** | ✅ **STABLE** |
| R017 | Move arm — arm7 | 0.795 (0.607–1.040, p 0.094) | ✅ null |
| R018 | Move arm — arm7r | 1.078 (0.729–1.596, p 0.71) | ✅ null, **sign flips vs arm7** |
| R020 | Exposure — `cover_pp10` | **1.248 (1.048–1.486, p 0.013)** | ❌ **NON-NULL, wrong sign** |
| R021 | Exposure — binary any | 0.925 (0.756–1.132, p 0.45) | ✅ null |
| R022 | Exposure — shadow-free directional | 0.998 (0.986–1.010, p 0.74) | ✅ null |
| R024 | Management — rotational | 0.943 (0.764–1.163, n 59,485) | ✅ null |
| R025 | Management — set-stocked | 0.560 (0.285–1.100, n 8,575) | ✅ null, wide as expected |
| R026 | Outcome unit — death records | 0.970 (0.839–1.120) | ✅ null |
| R027 | Window — his 2023–2025 | 1.048 (0.887–1.238, n 33,866) | ✅ null |
| — | Outcome — `clean` / `raw` | 0.933 (0.742–1.173) / 0.986 (0.687–1.416) | ✅ null |
| — | species = all (not in tracker) | 1.273 (0.914–1.773, n 113,859) | ⚠️ sign flips when cattle are added |

**Gate outcome**: G4 fired. G1 and G2 pass only in the sense that they fail to reject anything.
G5/G5b are the one genuinely reassuring block — direction and magnitude are stable across states
and across every leave-one-farm-out refit.

## 3. Key Numbers

### Primary panel
- 68,060 paddock-months · 1,810 paddocks · **30 farms** · 36,040 sheep deaths (arm1)
- Dispersion by **ML: α = 33.05** (llf −28,071), against the method-of-moments **79.0** used to
  hold α fixed across the machinery-check permutations. Stage 1's cross-section gave 4.18.
- Farms without within-farm shade variation are dropped explicitly, so 30 is the count the
  estimate actually uses — not the 37 qualifying farms.

### Reconciliation (R004)
| | ours | his | Δ |
|---|---|---|---|
| deaths | 41,856 | 40,934 | +2.3% |
| animal-days | 293,272,712 | 302,512,510 | −3.1% |

The gate was placed on **animal-days**, because our paddock-month panel counts only deaths
attributable to a grazing paddock with geometry and occupancy, while his farm-month view counts
every death on the farm. A deaths shortfall would have been coverage, not error; in the event there
is a small deaths *excess* and an animal-days shortfall, both inside the ±few-percent band, and the
per-farm ratios centre on 1.00.

### Power, which governs how every number above is read
| | RR 0.7 | RR 0.8 | RR 0.9 |
|---|---|---|---|
| power at 30 farms | 0.82 | 0.38 | 0.14 |

## 4. Deviations From the Locked Design

Recorded here rather than buried, because the pre-registration is the document these are deviations
*from*.

1. **G3 was not run as specified.** The plan (R013) called for 1,000 fresh within-farm shuffles and
   a permutation p-value. The script instead reads the **stored 200-draw null** from
   `verify_model_machinery.py` and reports only whether the observed RR falls inside its 95% body.
   The script's own docstring says the null is "extended here"; the implementation does not extend
   it. **There is no permutation p-value for the primary estimate.** Given that the pre-registration
   names the permutation distribution as the reference the real estimate is judged against, this
   should be run before anything is claimed.
2. **G4 used kNN weights, not distance bands.** The plan specified Moran's I at 1/3/8 km. The
   script uses row-standardised k-nearest-neighbour weights at k = 4/8/16, with the reason stated
   in the code: paddock density varies enormously between farms, so a fixed radius gives some
   paddocks hundreds of neighbours and others none. Same question, better-conditioned weights —
   but it is a change, and the gate fired under it.
3. **G1 ran on a smaller stratum than the plan advertised.** Pre-registration §3.3 quotes 6,202
   paddock-months / 691 paddocks / 2,638 deaths; the fit used **5,957 / 488 / 2,294** across 46
   farms, because `with_variation()` drops farms with no within-farm shade variation in the
   confined stratum too. The direction is right — report the count the estimate uses — but the
   available-support figure in the pre-registration is now stale.
4. **R010 (dispersion baseline, intercept + offset only) was not fitted.** α is reported for the
   primary spec (33.05 ML) but there is no intercept-only comparison.

## 5. Why G1 Passing Is Not Reassurance

The pre-registered failure condition is that the confined stratum "returns the same sign and
magnitude" as the grazing estimate. It does not: 1.278 against 0.863. But the confined CI is
0.51–3.18, and **0.863 sits comfortably inside it**. The negative control is therefore consistent
with the confound it exists to detect being exactly as large in confined paddocks as in grazing
ones. It cleared the gate by being too imprecise to fail it.

This matters for M5. The tracker blocks R031–R037 on "G1 is null", and G1 is null. Taken literally,
the drought block is unblocked. Taken seriously, it is not: a gate that cannot reject is not
evidence, and this project has already been stopped three times by gates reached too late. The
honest reading is that **G1 is untested, not passed** — 2,294 deaths on 488 confined paddocks
cannot adjudicate a 14% rate difference.

## 6. The Cover Finding Reproduces — and Is Specific to the Crude Measure

`cover_pp10` returns **RR 1.248 per +10 pp canopy (p = 0.013)** in the new panel, with corrected
occupancy attribution, farm FE, Fourier seasonality and an animal-days offset. The archived Stage 1
headline was 1.190. So the wrong-signed association is **not** an artefact of the legacy
attribution tie-break — consistent with the earlier finding that it survives data cleaning (RR/10pp
went 1.222 → 1.348 on the cleanest subset).

What is new is that the sign depends on how exposure is measured:

| exposure | RR | 95% CI | p |
|---|---|---|---|
| `cover_pp10` (canopy % of paddock) | **1.248** | 1.048–1.486 | **0.013** |
| shade sufficiency, 3-class (primary) | 0.863 | 0.679–1.096 | 0.23 |
| any shade vs none (binary) | 0.925 | 0.756–1.132 | 0.45 |
| shadow-free directional fraction | 0.998 | 0.986–1.010 | 0.74 |

Canopy percentage of a paddock and canopy area per head present are different quantities, and the
second is the one with a shelter interpretation. That the association is positive and significant
only under the first is what the shadow-distance pilot and Revision 3 would predict: `cover_pp10`
carries whatever makes treed paddocks different (terrain, gullies, remoteness, paddock role), and
the per-head normalisation plus farm FE absorbs some of it. **This is not proof the 1.248 is
confounded** — G4 firing says residual spatial structure is present under *every* coding — but it
does mean the headline of the archived investigations is measure-specific, which is a reportable
finding in its own right.

Note also that arm7 (0.795) and arm7r (1.078) straddle 1 while differing only in whether deaths
within 7 days of a move are dropped or reassigned to the origin paddock, and that adding cattle
moves the estimate to 1.273. The estimate is not robust to choices that ought to be second-order.

## 7. What This Block Did Not Test

- **M1 entirely** (R005–R007): the legacy-attribution companion build and the two Stage 1
  replications. The `cover_pp10` result in §6 is a panel-grain echo of R006/R007, not a substitute
  for them — C2 (does the tie-break explain the wrong sign?) remains formally untested.
- **R009** the glmmTMB random-effects companion, so there is still no number directly comparable to
  his cattle GLMM.
- **R019** the legacy occupancy rule at panel grain, **R023** the text-bearing quality stratum,
  **R028** near-canopy zone sensitivity, **R030** Merino vs non-Merino.
- **R029/R040** figures and tables.
- **M5 and M6 entirely.**
- Any correction for the spatial structure G4 found. Nothing here re-estimates SEs under a spatial
  correction, so every CI in this document is the one G4 says is incomplete.

## 8. What Follows

The binding constraint is not identification, it is **farms**. `src/agriwebb/power_vs_farm_count.py`
(commit `d0d0935`) recovers SE(log RR) = 0.138 from the permutation null and scales it by
1/√farms, validated against all three simulated power points to within 0.085:

| farms | RR 0.8 | RR 0.85 | RR 0.9 |
|---|---|---|---|
| 30 (ours) | 0.37 | 0.22 | 0.12 |
| 100 | 0.84 | 0.58 | 0.29 |
| 400 | 1.00 | 0.99 | 0.80 |
| 1,440 (his MOB list) | 1.00 | 1.00 | 1.00 |

80% power needs **90 farms at RR 0.8, 170 at RR 0.85, 403 at RR 0.9** — lower bounds, since real
extra farms will be more variable than ours. `src/agriwebb/export_shelter_cells_for_partner.py`
(commit `ee3e7f7`) is the route to them: because every term in the pre-registered model is a group
label or group-level summary, the NB likelihood over paddock-months equals the likelihood over
cell sums, so the estimate can be fitted exactly from aggregated counts that carry no paddock id,
date, farm name or animal id.

Before any of that, three things are owed on this block: the **G3 permutation p-value** that was
specified and not produced; a **spatial correction** answering G4; and a negative control with
enough deaths to be capable of failing.
