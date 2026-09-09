# Experiment Plan — Shelter × Livestock Mortality (paddock × month panel)

**Problem**: Does shelter reduce livestock mortality on commercial Australian farms — and can that
question be *identified* at all from operational farm-management records, given that this project
has now found a wrong-signed cover–mortality association three independent ways and gated all three?

**Method Thesis**: Replacing (a) an all-time cross-section with a paddock × month panel, (b) a
percent-canopy exposure with a literature-anchored *shade-sufficiency-per-head* class, and (c) an
ambiguous day-level occupancy join with a deterministic one, produces the first specification whose
failure can be attributed to confounding rather than to measurement. The mechanism-impossible
negative control, not robustness to covariates, decides whether anything is claimed.

**Revised after the M0 power simulation (see Risks)**: this design is **both** measurement-limited
**and** power-limited. Carrying the real overdispersion (NB α = 79) and the real clustering (30
effective farms), power is 0.82 at RR 0.7 but only **0.38 at 0.8 and 0.14 at 0.9** — so realistic
shelter effects are out of reach and the earlier reading of the all-cause design as
"confound-limited, not power-limited" (design notes §10) was a factor-of-ten optimistic, because it
assumed independence. The plan is unchanged in structure; what changes is that **a null in Block 2
is an inconclusive result, never evidence of no effect**, and the paper's contribution is the
identification and measurement work, not an effect size.

**Date**: 2026-09-09
**Locked design**: `output/PREREGISTRATION_SHELTER_MORTALITY.md` (steps 1–6 of
`DEATHS_DESIGN_NOTES_2026-09-09.md` §8). **This plan does not re-open those choices.**
**Track**: B — spatial / observational statistics. No deep-learning or foundation-model primitive
is used anywhere, so the frontier-necessity block is **explicitly not applicable and is skipped**
(same call as the biomass work and the livestock-deaths refinement, Frontier Leverage 9/10).

**File-naming note**: written to `EXPERIMENT_PLAN_SHELTER_MORTALITY.md`, not the project-standard
`EXPERIMENT_PLAN.md`, which holds the pasture-biomass investigation's Revision-2 plan (stopped at
Block 0, 2026-08-30) and must not be overwritten. Same for the tracker.

---

## Claim Map

| Claim | Why It Matters | Minimum Convincing Evidence | Linked Blocks |
|---|---|---|---|
| **C1 (primary)** — With a within-farm panel design and a sufficiency-based shade exposure, the shelter–mortality rate ratio is *stable across every measurement choice* and *separable from confounding* by a stratum where the mechanism cannot operate. | This is the whole question. Stage 1 got RR 1.19, survived every covariate, and was still confounded — so "robust to controls" is worthless here. Only a mechanism-impossible control decides it. | The estimate moves < ~10% across the three move arms, both exposure codings and both occupancy rules; **and** the confined-paddock stratum is null while the grazing stratum is not. If the confined stratum matches the grazing one, C1 is answered in the negative and *that* is the result. | B1, B2, B3, B4 |
| **C2 (supporting)** — The previously-reported wrong-signed cover–mortality association is materially attributable to day-level attribution ambiguity in the occupancy join, now removed. | 19–23% of placed mob deaths matched ≥2 paddocks under the old inclusive-end rule and were assigned by an arbitrary `drop_duplicates` tie-break. Ambiguity is not random with respect to cover: treed paddocks are on rotational hill country with more moves. This is a concrete, testable shared-confound candidate for the "one confound or three?" question in `refine-logs-livestock-deaths/FINAL_PROPOSAL.md`. | Re-fitting Stage 1's exact cross-sectional specification on legacy vs corrected attribution changes the RR by more than its own CI half-width. A null change is equally informative and retires the hypothesis. | B1 |

**Anti-claims to rule out**
- *"It is paddock size or stocking density."* — both are in the model; plus a stocking-response placebo in B5.
- *"It is between-farm selection leaking through."* — farm FE, plus an explicit Mundlak within/between decomposition (B3). Note the farm-level correlation runs the *other* way (Spearman −0.37, canopy vs farm annual mortality), so within and between disagree in sign and the decomposition is load-bearing.
- *"It is the arbitrary attribution tie-break."* — C2 / B1.
- *"It is a latent poorly-monitored, remote, heavily-treed paddock type."* — the confined negative control plus the cross-pipeline residual join already proposed in `refine-logs-livestock-deaths/FINAL_PROPOSAL.md`.
- *"It is a lucky draw."* — the within-farm permutation null (B3), not the asymptotic p-value.

---

## Paper Storyline

**Main paper must prove**
1. The panel + sufficiency design is the right instrument (B1 reconciliation, B2 main result).
2. Whatever the estimate is, it is not a measurement artefact (B4).
3. Whether it is causal or confounded, decided by the negative control, not by the author (B3).

**Appendix can support**: the companion random-effects fit for comparability with the AgriWebb DB
owner's cattle GLMM; the state-wise forest plot; the quality-stratum arm; the cattle secondary.

**Experiments intentionally cut**
- **Heat × shelter interaction — cut.** Not for a null main effect (the main effect is now known to
  be *null*, not negative: within farm-month with an animal-day denominator, O/E = 1.01 at THI ≥ 79)
  but for power: 243 heatwave records all-year, ~120 per shade group, analytic detectable RR floor
  ≈ 0.70 against realistic effects of 0.8–0.9. Reported as a descriptive null with the diagnosis.
- **Case-crossover on death dates — cut.** `OBSERVATION_DATE` is a discovery date (83% equal
  `DISPOSAL_DATE`, weekday-clustered 5.7×). B6 is this project's canonical failure of exactly that
  design and R057–R060 already refuted the delay explanation.
- **Cattle as a primary arm — cut to secondary.** ~540 cattle deaths/yr across 35 farms.
- **Lamb (0–6 month) stratum — deferred, not run**, until the DB owner says how lambs enter
  exposure. It currently reads 3.6%/yr, the lowest class, which is biologically impossible.

---

## Experiment Blocks

### Block 1: Reconciliation and the attribution-artefact test — MUST-RUN
- **Claim tested**: C2, and the sanity precondition for C1.
- **Why this block exists**: two things must be true before any estimate means anything — the new
  panel must reproduce numbers we already trust, and the corrected occupancy join must be shown to
  matter or not matter. The second is a live shared-confound hypothesis, not housekeeping.
- **Dataset / split / task**: `paddock_month_panel_SENSITIVE.parquet` and
  `farm_month_panel_SENSITIVE.parquet`; plus the archived
  `2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/analysis_table.parquet` for the
  Stage 1 replication.
- **Compared systems**:
  1. Panel aggregated to farm-year vs his `MONTHLY_FARM_DEATH_RATES_..._MOB` totals.
  2. Stage 1's exact cross-sectional NB spec (property FE, `cover_pp10`, `log_area`,
     `log_stocking`, grazing paddocks) fitted on **legacy** attribution (`--span-rule legacy`)
     vs **corrected** attribution.
  3. Panel collapsed to a cross-section vs the native cross-section, to isolate "panel vs
     cross-section" from "old vs new attribution".
- **Metrics**: absolute and % difference in deaths, animal-days and RR; the share of deaths whose
  paddock changes under the corrected rule; whether that share correlates with `pct_canopy`.
- **Setup details**: `build_paddock_deaths.py --span-rule legacy` writes to a `_legacy`-suffixed
  output, so both attributions exist side by side. Already implemented.
- **Success criterion**: farm-year totals match his view within ~2%; the RR change under corrected
  attribution is reported with a CI either way.
- **Failure interpretation**: totals off by more than a few % ⇒ the offset or the join is wrong and
  **nothing downstream runs**. RR unchanged ⇒ attribution ambiguity is retired as the shared
  confound (a clean negative for C2, and it strengthens the "three independent artefacts" reading).
- **Table / figure target**: Table 1 (cohort description + reconciliation); Table 2 (attribution
  sensitivity).

### Block 2: Main anchor — the pre-registered estimate — MUST-RUN
- **Claim tested**: C1, point estimate.
- **Why this block exists**: it is the paper's headline number.
- **Dataset / split / task**: analysis-ready paddock-months, sheep, arm1 outcome. 68,060
  paddock-months, 1,810 paddocks, **30 farms with within-farm shade variation**, 36,040 deaths,
  470M animal-days.
- **Compared systems**: (i) the pre-registered farm-FE NB rate model; (ii) the companion
  `(1|farm) + (1|region)` `glmmTMB nbinom2` fit, for comparability with his cattle GLMM;
  (iii) an intercept-plus-offset null, to report the dispersion honestly.
- **Metrics**: RR for `limited` and `ample` vs `none`, with cluster-robust CI **and** the
  permutation p-value from B3; NB dispersion α (**estimated by ML, not by moments** — the M0 check
  used a method-of-moments α = 79 only to hold dispersion fixed across permutations); AIC.
- **Power context, mandatory in the caption**: 0.82 at RR 0.7, 0.38 at 0.8, 0.14 at 0.9.
- **Setup details**: `deaths_head_arm1 ~ C(shade_class, Treatment('none')) + C(farm) + C(year) +
  sin1 + cos1 + sin2 + cos2 + log_area + log_stocking + offset(log(animal_days))`. Farms with no
  within-farm variation dropped explicitly.
- **Success criterion**: converges; α reported; RR reported with the inference method chosen in
  advance by the §3.5 calibration check.
- **Failure interpretation**: non-convergence or a separation problem ⇒ collapse `shade_class` to
  binary (`none` vs `any`) as the pre-specified fallback, and say so.
- **Table / figure target**: Table 3 (main result); Figure 1 (RR by class, both specs).

### Block 3: Identification gates — the decision block — MUST-RUN
- **Claim tested**: C1, the half that matters.
- **Why this block exists**: Stage 1 passed every covariate test and was still confounded. This
  block is the only thing standing between an estimate and a claim, and **it runs before B5**.
- **Dataset / split / task**: same panel, plus the confined stratum (6,202 paddock-months, 691
  paddocks, 2,638 deaths, all three classes present).
- **Compared systems / tests**:
  - **G1 Confined-paddock negative control** (yard / pen / feedlot / laneway). Trees cannot shelter
    confined stock.
  - **G2 Mundlak within/between decomposition** — the farm-mean of shade class added to a pooled
    model; reports the within effect and the between effect separately.
  - **G3 Within-farm permutation null**, 1,000 draws, shade class shuffled among the paddocks of
    each farm (whole time series carried with the paddock).
  - **G4 Residual Moran's I** on paddock centroids after farm FE, at 1/3/8 km.
  - **G5 State-wise refits** + leave-one-farm-out, forest plot.
- **Metrics**: RR in the confined stratum with CI; within vs between coefficients and their
  difference; permutation-based two-sided p; Moran's I and p; per-state RRs.
- **Success criterion (the gate)**: **G1 confined-stratum RR CI must include 1 while the grazing RR
  CI excludes it.** G4 must not show significant residual spatial structure. G3 must place the real
  estimate outside the permutation body.
- **Failure interpretation**: if G1 fires, the association is confounded — the paper becomes
  "operational farm records cannot identify a shelter effect, and here is the negative control that
  proves it, plus the measurement corrections that rule out the cheaper explanations." That is a
  publishable and honest result, and it is the **fourth** time this project would have reached it,
  which is itself the contribution. **If G1 fires, B5 does not run.**
- **Table / figure target**: Table 4 (gate battery); Figure 2 (forest plot, incl. the confined
  stratum as its own row).

### Block 4: Measurement robustness — MUST-RUN
- **Claim tested**: C1, stability half.
- **Why this block exists**: the design notes' whole point is that the estimate must not depend on
  the analyst's choices. Every axis here was pre-registered before the estimate was seen.
- **Compared systems** (each a refit of B2's specification, one axis at a time):
  1. move rule: **arm1** (primary) / arm7 / arm7r reassign-to-origin
  2. occupancy rule: corrected / legacy
  3. exposure coding: three-class sufficiency / continuous `pct_canopy` (`cover_pp10`) / binary
     `none` vs `any` / shadow-free directional fraction
  4. quality stratum: text-bearing `FATE_DETAILS` records only (33% of head)
  5. management: rotational (30 farms) vs set-stocked (7 farms)
  6. outcome unit: death **head** vs death **records** (a 500-head bulk entry is one event)
  7. window: 2019-01→2026-06 (primary) vs 2023-01→2025-12 (his study window)
- **Metrics**: RR and CI per cell; a tornado plot of the deviation from the primary.
- **Success criterion**: all cells within roughly ±10% of the primary RR and no sign flips.
- **Failure interpretation**: a sign flip on any axis ⇒ the estimate is a measurement artefact and
  C1 fails on the stability side. Report which axis and stop.
- **Table / figure target**: Figure 3 (tornado); Appendix Table A1 (full grid).

### Block 5: Drought × shelter — CONDITIONAL on Block 3 passing — MUST-RUN if gated open
- **Claim tested**: the mechanism extension — if shelter matters, it should matter more when feed
  and thermal stress are worst.
- **Why this block exists**: it is the only stress-interaction with enough outcome (2,204
  farm-months at SPEI-3 ≤ −1, 8,461 sheep deaths, 32 farms — an order of magnitude more than the
  heatwave arm), and drought is slow-moving so a farm-month rate model is the right instrument, not
  a case-crossover.
- **Compared systems**: the B2 specification plus `shade_class × drought`, then the same with each
  named channel added in turn.
- **The five pre-specified confounder channels** (`agriwebb-fe-interaction-lesson`: FE protects a
  level term's confounders, not an interaction term's — B6 demonstrated this on this data):
  1. terrain × drought (treed paddocks are gullies; gullies hold moisture)
  2. pasture type / `CROP_TYPE` × drought
  3. distance-to-water × drought (new: his paddock water metrics, 949 of our paddocks)
  4. a stocking-response placebo — does the farm destock treed paddocks differently in drought?
  5. the confined stratum, where the mechanism cannot operate
- **Metrics**: interaction RR and CI, before and after each channel; the % of the interaction each
  channel absorbs.
- **Success criterion**: the interaction survives all five with its CI still excluding 1.
- **Failure interpretation**: if any channel absorbs it, report it as confounded and name the
  channel. This is the B6 pattern and it must not be re-learned the expensive way.
- **Table / figure target**: Table 5 (channel-by-channel attenuation).

---

## Run Order and Milestones

| Milestone | Goal | Runs | Decision Gate | Cost | Risk |
|---|---|---|---|---|---|
| **M0 Sanity** | Panels reproduce known aggregates; model machinery is calibrated | R001–R004 | **PASSED**: converges in 9.9 s/fit; null rejection rate 0.050 at 200 permutations, so no bootstrap needed. Remaining gate: farm-year totals within ~2% of his view (R004) | ~1 PBS h (spent) | Resolved. The surprise was power, not calibration — see Risks |
| **M1 Attribution** | Does the corrected occupancy join change Stage 1's answer? | R005–R007 | Reported either way; a >2% totals mismatch **halts everything** | ~1 PBS h | Legacy re-run needs a second full `build_paddock_deaths` pass (~15 min) |
| **M2 Main** | The pre-registered estimate | R008–R010 | Convergence; α reported | ~1 PBS h | Separation in sparse cells ⇒ binary fallback |
| **M3 Gates** | Is it identified? | R011–R016 | **G1 confined control must be null.** If it fires, skip M5 and write the negative | ~3 PBS h (G3 permutation dominates) | This is the gate that has fired 3 times before on this project |
| **M4 Robustness** | Does it depend on analyst choices? | R017–R030 | No sign flips | ~3 PBS h | 7 axes × refits; run as one array job |
| **M5 Drought** | Mechanism extension | R031–R037 | Interaction survives all five channels | ~2 PBS h | Terrain layer needs re-deriving for the panel; water metrics cover only 949 paddocks |
| **M6 Polish** | Figures, forest plots, appendix | R038+ | — | ~1 PBS h | — |

**Must-run**: M0–M4. **Conditional**: M5. **Nice-to-have**: the RE companion fit (M2), the cattle
secondary and the age/sex/breed strata (M6, Holm-corrected).

---

## Compute and Data Budget

- **Total estimated compute**: ~12 PBS CPU-hours on `normal`, 16–32 GB. **No GPU anywhere.**
- **Data preparation**: complete. All four inputs are on disk (§8 of the pre-registration). The only
  remaining build is the `--span-rule legacy` companion pass for M1 and a terrain layer join for M5.
- **Human evaluation**: none.
- **Biggest bottleneck**: not compute — it is the five open questions for the AgriWebb DB owner
  (pre-registration §7). Two of them (how lambs enter exposure; sheep age classes) block the age
  strata; one (paddock geometries for non-beta farms) is the only route to a powered cattle arm.
- **No new Snowflake / Duo session is required for M0–M4.**

---

## Risks and Mitigations

- **Risk — the confined negative control fires again (4th time).** *Mitigation*: the plan already
  specifies the paper this produces, so it is not a wasted run. The measurement corrections in B1
  and B4 are what make the negative result attributable to confounding rather than to sloppiness,
  which is precisely what the previous three gated findings could not say.
- **RESOLVED — cluster-robust inference at 30 farms is correctly sized.** The M0 calibration check
  returned a null rejection rate of **0.050** at 200 within-farm permutations (nominal 0.05), so the
  wild-cluster-bootstrap fallback is **not triggered**. The permutation distribution is still
  retained as the reference for the real estimate.
- **RISK, NOW QUANTIFIED AND BINDING — the design is power-limited, not just confound-limited.**
  Simulation on the real panel, carrying the real overdispersion (NB α = 79) and the real clustering
  (30 effective clusters): power is **0.82 at RR 0.7, 0.38 at RR 0.8, 0.14 at RR 0.9**. The
  estimator is unbiased (median recovered RR matches truth) — the problem is variance. The analytic
  figure in the design notes (detectable RR ≈ 0.96) was roughly a factor of ten optimistic because
  it assumed independence. *Mitigations, all pre-registered before the real fit*: (i) **a null in
  Block 2 is reported as inconclusive with this power curve beside it, never as "no effect"**;
  (ii) exposure coding is chosen on power while still blind — the binary and continuous codings are
  being power-checked and the best-powered becomes primary; (iii) the paper's contribution is
  restated as identification + measurement, not effect size; (iv) the only real lever is more farms,
  which makes question 4 to the DB owner (geometries for non-beta MOB-qualifying farms) load-bearing
  for the sheep arm too, not just for cattle.
- **Risk — `shade_class` is correlated with paddock area** (a big paddock has more canopy and more
  head). *Mitigation*: `log_area` and `log_stocking` are in the model, the exposure is a *ratio*,
  and B4 axis 3 refits on continuous canopy where the ratio structure differs.
- **Risk — within and between farm associations have opposite signs** (Spearman −0.37 between-farm
  vs Stage 1's +1.19 within-farm RR). *Mitigation*: G2 Mundlak makes this explicit rather than
  letting a random-effects fit average the two into something meaningless.
- **Risk — `mean_head` is a monthly mean, not concurrent head on the hottest day.** *Mitigation*:
  stated as a limitation; B4 axis 3 includes codings that do not use it.
- **Decisions taken by the planner, flagged for the user** (`HUMAN_CHECKPOINT`; no project
  `CLAUDE.md` flag is set, so these are logged rather than blocking):
  1. **Analysis window 2019-01 → 2026-06.** Chosen for occupancy-panel quality; his study window is
     2023–2025 and is carried as a B4 axis. Not chosen to favour any result.
  2. **Success threshold "within ~10% of the primary RR, no sign flips" in B4** — a defensible
     default, not a literature norm. Worth fixing before runs start.
  3. **Rotational vs set-stocked cut at a 30-day median stay** — a round number chosen to match the
     "every 2–4 weeks" phrasing in the design notes (4.6), not an estimated breakpoint.
  4. **No synthetic data, no imputation, no pseudo-labels anywhere in this plan.** Missing values
     are preserved as missing, following the DB owner's own convention.

---

## Final Checklist

- [x] Main paper tables are covered (Tables 1–5, Figures 1–3)
- [x] Novelty is isolated — B1 separates "panel vs cross-section" from "old vs new attribution"
- [x] Simplicity is defended — B4 axis 3 tests the three-class exposure against the simpler binary
      and the older continuous coding; if the simpler coding gives the same answer, the paper uses it
- [x] Frontier contribution — **explicitly not claimed**; Track B, no ML primitive, block skipped
- [x] Nice-to-have runs separated from must-run runs
- [x] The decision gate (B3/G1) is specified with both outcomes written down **before** any fit
- [x] No pre-registered choice was re-opened by this plan
