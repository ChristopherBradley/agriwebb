# Research Proposal: Does Tree Cover Change Pasture Biomass, and Does That Explain the Cover-Mortality Puzzle?

**Input source**: `output/IDEA_REPORT.md` + `output/LIT_REVIEW_REPORT.md` + `output/EXPERIMENT_PLAN.md`
(experiment-design already ran; this proposal is a retroactive method-elegance pass on its output,
not a fresh derivation — Steps 1.1/1.2 skipped per the skill's own branching rule).

## Problem Anchor
- **Bottom-line problem**: A prior five-stage investigation on this same AgriWebb dataset
  (archived: `output/archive/2026-08-27_shelterbelt-mortality-stage1-5/`) found a real, robust,
  *wrong-signed* association between paddock tree cover and livestock mortality that survived
  eight candidate confounders (infrastructure, land quality, terrain, recording delay, a
  clustering-proxy artefact, a discovery-delay artefact, predation/lambing timing, and a
  cold-stress interaction that was itself wrong-signed). No mechanism was ever identified.
- **Must-solve bottleneck**: the crude covariate used throughout that investigation
  (`cover_pp10`, a scalar canopy-height-threshold fraction) collapses two agronomically different
  objects — a deliberate linear windbreak and a blocky remnant-bush patch — into one number. If
  that collapse is hiding a real mechanism, the puzzle is an artefact of measurement, not biology.
  This proposal's job is to find out, using pasture biomass (the first-stage mechanism any
  shelter story needs) as the new outcome.
- **Non-goals**: not proposing a new remote-sensing retrieval method; not building a new
  statistical model class beyond fixed-effects regression; not claiming strong causal
  identification beyond the paddock-FE drought-interaction's natural-experiment logic; not
  resolving the archived puzzle definitively — a well-supported "still unresolved, here's what we
  ruled out" is an acceptable and honest outcome, consistent with the archived investigation's own
  standard of evidence.
- **Constraints**: CPU-bound observational statistics on gadi (no GPU); one new Duo-gated
  Snowflake pull required (`CIBO_HISTORICAL_TSDM_80X80_V3`, 373M rows nationally); SILO climate
  and national tree/shelter-category rasters already local; `shelterbelts` conda env shared with
  the sibling repo.
- **Success condition**: a reviewer of the *archived* mortality investigation — who already knows
  its standard of evidence (eight ruled-out confounds, transparent reporting of a null/refuted
  result as a finding in its own right, e.g. the Stage 4 SILO reversal that was caught and
  refuted before being reported as real) — would accept this as the same caliber of due diligence
  applied to a new, more diagnostic outcome, not as an unrelated side project wearing the same
  paddock ID column.

## Technical Gap
The lit review (`LIT_REVIEW_REPORT.md`) already establishes: (a) tree cover suppressing pasture
biomass via light competition is well-established at small-plot scale but untested at this
project's paddock/satellite/national scale; (b) the drought-buffering direction-reversal is an
established *global* pattern (Hernández-Salmerón et al. 2022) untested in this climate/dataset;
(c) nothing in the literature distinguishes linear-shelterbelt from remnant-bush cover when
testing biomass or mortality outcomes. `EXPERIMENT_PLAN.md` already operationalizes all three as
Blocks 0-3. The open method question is not "what to test" — that's settled — but **"how many of
these should be bundled into one investigation, and is Block 3 (which itself bundles a two-way
covariate split, a wind-direction covariate, and a full specification-curve re-fit of the archived
mortality model) the minimum necessary evidence or an over-built horse-race?"**

## Method Thesis
- **One-sentence thesis**: within-property/paddock fixed-effects regression of satellite TSDM on
  tree cover, using the *same* linear-vs-blocky decomposition throughout (both the new biomass
  outcome and a re-fit of the archived mortality outcome), is the smallest design that can
  simultaneously answer "does cover affect biomass" and "was the archived covariate sufficient" —
  without needing the wind-sheltered-fraction covariate as well.
- **Why this is (close to) the smallest adequate intervention**: the *sole* reason a richer
  covariate is needed at all is the archived puzzle (mortality was wrong-signed; a crude fraction
  might be masking a mechanism). The linear-vs-blocky split is the covariate most directly aimed
  at *that specific* puzzle (remnant bush occupies worse land; a deliberate windbreak doesn't) and
  is now confirmed cheap (national 10 m rasters already exist, per the user's correction to
  `IDEA_REPORT.md`). The wind-sheltered-fraction covariate (Idea F) answers a *different* question
  — is the mechanism light-competition or microclimate — which is scientifically interesting but
  not required to defend either C1 or C2 as currently scoped, and doubles Block 3's covariate
  surface for a question the paper doesn't need answered to make its point.
- **Why this route is timely**: the national 10 m category rasters were regenerated within the
  last day of this investigation starting — this is a narrow window where the richer covariate is
  both available and current.

## Contribution Focus
- **Dominant contribution**: within-property/paddock evidence on whether tree cover changes
  pasture biomass in this dataset, reported honestly regardless of sign (C1), with the specific,
  literature-grounded drought-interaction test (C1's strongest identification leg) as the anchor
  result.
- **Optional supporting contribution**: whether the linear-vs-blocky decomposition (not the full
  Block 3 horse-race) changes the archived investigation's mortality coefficient (C2, narrowed).
- **Explicit non-contributions**: the wind-sheltered-fraction covariate (Idea F), the
  height-scaled exposure profile (Idea M), and the Sentinel-2 downscaling (Idea N) are all
  deliberately **not** part of the core claim set — see Simplicity/Deletion Check below.

## Proposed Method

### Complexity Budget
- **Frozen/reused**: the archived investigation's fixed-effects modelling harness pattern
  (property FE, cluster-robust SEs), its frozen analysis table (read-only), `cover_pp10` as the
  baseline covariate to beat.
- **New**: a continuous-outcome (not count/offset) regression function for TSDM; the
  linear-vs-blocky zonal covariate; the SPEI-based drought-period definition; the destocked-month
  grazing-pressure-free subsample.
- **Intentionally rejected for the main paper**: wind-sheltered fraction (Idea F), height-scaled
  exposure (Idea M), Sentinel-2 downscaling (Idea N) — see below.

### System Overview
1. Pull + quality-filter `CIBO_HISTORICAL_TSDM_80X80_V3` → paddock-month TSDM panel.
2. Contamination diagnostic (does the retrieval read canopy as biomass?) — go/no-go gate.
3. Main anchor: TOTAL/DRY/GREEN TSDM ~ cover_pp10, property FE, with placebo + destocked-subsample
   robustness.
4. Causal leg: paddock-FE drought × cover interaction (SILO SPEI-defined, BARRA cross-checked).
5. Mechanism leg: same models re-run with `cover_linear`/`cover_blocky` in place of `cover_pp10`,
   on both the new TSDM outcome and a read-only re-fit of the archived mortality outcome.

### Core Mechanism
- **Input**: paddock-month TSDM (total/green/dry, kg DM/ha), `cover_pp10`, `cover_linear`,
  `cover_blocky`, property/paddock identifiers, SILO climate.
- **"Architecture"**: two-stage estimation — Poisson/NB machinery is *not* reused as-is (TSDM is
  continuous, not a count); a fresh OLS-with-property-FE (or Tobit if left-censoring at TSDM=0
  matters) specification is the core estimator, matching the archived investigation's own
  cluster-robust-SE discipline.
- **Why this is the main novelty**: applying the archived investigation's own falsification
  standard (place a covariate's explanatory claim in the same evidentiary framework as the
  original puzzle, not a new one) to a new, more diagnostic outcome and a corrected covariate.

### Optional Supporting Component
- The destocked-paddock-months subsample (Idea C) — cheap, uses only already-trusted
  `PADDOCK_LOAD_HISTORIES` data, and is the one addition that meaningfully strengthens C1 against
  the specific anti-claim (grazing-management artefact) a reviewer would raise first.

### Modern Primitive Usage
- None. No LLM/VLM/diffusion/RL component is central or appropriate here — this is classical
  fixed-effects econometrics on remote-sensing-derived tabular panels. Explicitly not forcing a
  frontier component in.

### Integration into Base Generator / Downstream Pipeline
- Attaches to the existing `extract_zonal_layer.py`-style pattern (zonal extraction from raster to
  paddock polygon) already used for canopy height in the archived investigation, applied instead
  to the national tree/shelter category rasters. No new backbone to train — everything is
  reuse-and-recombine of existing extraction/estimation code.

### Training Plan
Not applicable in the ML sense. "Estimation recipe": property/paddock FE throughout, cluster-robust
SEs at property, cover entered as a spline (matching the archived investigation's dose-response
discipline) or as the linear/blocky pair depending on the block, offset/link chosen appropriately
for a continuous non-negative outcome (not the count-model machinery).

### Failure Modes and Diagnostics
- **Contamination artefact** (canopy read as biomass) → detected by B0's amplitude/BARE
  diagnostic → fallback: stop, don't proceed to any biomass claim.
- **Narrow dose range washes out interaction terms** → detected by wide CIs in B2/B3 →
  mitigation: report the CI honestly, don't chase significance.
- **Destocked-month subsample too sparse** → detected at run time → fallback: grazing-intensity
  covariate instead of a clean subsample.
- **`linear_categories`/`shelter_categories` path is stale or actively being modified by a
  concurrent project** → the user has explicitly flagged this and asked to be checked with before
  that raster is used — treated as a hard gate, not a soft risk.

### Novelty and Elegance Argument
Closest prior work (per the lit review) either (a) tests cover-biomass at small-plot scale with no
mortality link, or (b) never distinguishes shelterbelt structure from remnant bush. This proposal's
delta is narrow and specific: apply the archived investigation's own confound-elimination
discipline to one well-chosen richer covariate, on the one outcome (biomass) that tests the
shelter story's necessary first stage. It is not a general "let's characterize Australian
shelterbelts better" paper — that ambition belongs to the `shelterbelts` sibling project, not here.

## Claim-Driven Validation Sketch

### Claim C1 (ANCHOR): Within-property/paddock, tree cover has a real, signed association with
satellite pasture biomass, and that association is not a satellite-retrieval artefact or a
grazing-management artefact.
- **Anti-claim to rule out**: the association is (a) the CIBO retrieval reading canopy as biomass,
  or (b) a stocking/management difference between treed and open paddocks, not a physical growth
  effect.
- **Dataset / split / task**: `CIBO_HISTORICAL_TSDM_80X80_V3` filtered to the beta cohort,
  paddock-month panel, 2017–2026; destocked-paddock-months as a robustness subsample.
- **Baseline family + isolating ablation**: property-FE regression on `cover_pp10` (the archived
  investigation's own covariate, reused as the baseline) vs. the same on a placebo
  (within-property-permuted) cover; destocked-subsample vs. full-panel as the isolating ablation
  for the grazing anti-claim.
- **Decisive metric**: kg DM/ha per 10 percentage points of cover, for TOTAL and DRY TSDM (GREEN
  reported separately, not folded into the decisive metric, per the lit review's known
  green-vs-total sign-reversal trap).
- **Success criterion**: a TOTAL/DRY effect that beats its placebo distribution, in either
  direction, replicated in sign on the destocked-only subsample.
- **Failure interpretation**: no effect beating placebo is a clean, reportable null (matches the
  Castillo et al. 2020 precedent already in the lit review) — not a failed experiment.
- **Seeds/variance protocol**: cluster-robust SEs at property; placebo built from 100 within-property
  permutations.
- **Compute envelope**: hours to a day on gadi CPU, once the CIBO pull lands.

### Claim C2 (supporting): The linear-vs-blocky decomposition of tree cover has incremental
explanatory power over the scalar `cover_pp10` fraction on both TSDM and the archived mortality
outcome, and the archived investigation's wrong-signed coefficient is not uniform across the two
sub-covariates.
- **Anti-claim to rule out**: `cover_pp10` was already a sufficient statistic — the richer split
  adds noise, not information.
- **Dataset / split / task**: same TSDM panel plus a **read-only** re-fit of the archived
  investigation's frozen mortality analysis table
  (`output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/`).
- **Baseline family + isolating ablation**: `cover_pp10`-only model vs.
  `cover_linear + cover_blocky` model, nested F-test / AIC comparison, on both outcomes.
- **Decisive metric**: whether the mortality model's cover coefficient is statistically
  distinguishable between `cover_linear` and `cover_blocky`.
- **Success criterion**: either (a) a real difference, concentrating the wrong sign in one
  sub-covariate (closes the puzzle), or (b) no difference (a clean robustness result retiring
  "your covariate was crude" as an objection to the archived work) — both are publishable.
- **Failure interpretation**: if the linear/blocky classification itself is too noisy (small-patch
  misclassification) to produce a stable estimate, report that as a measurement-limitation finding,
  don't force a conclusion.
- **Seeds/variance protocol**: n/a (not stochastic); sensitivity sweep over the
  linear/blocky length-width threshold instead.
- **Compute envelope**: a day or two, once the raster path is confirmed with the user.

### Simplicity / Deletion Check (required — this is the core question this refine pass was asked to settle)
- **Overbuilt variant being ruled out**: `EXPERIMENT_PLAN.md`'s current Block 3, which bundles
  `cover_linear`/`cover_blocky` **and** `sheltered_frac` **and** a full ~20–40-specification
  curve, in one block.
- **Comparison setup**: does adding `sheltered_frac` (Idea F) change the answer to C2, or does the
  linear/blocky split alone already answer it? Run the linear/blocky-only version first (C2 as
  scoped above); only add `sheltered_frac` if C2's result is ambiguous enough that a second,
  mechanistically distinct covariate would resolve it.
- **Decisive metric and success criterion**: if the linear/blocky-only model already gives a clear
  answer (either a concentrated sign or a clean null), `sheltered_frac` and the full spec-curve are
  cut from the main result and moved to "sequenced follow-on" status, matching `IDEA_REPORT.md`'s
  own original tiering — this proposal's main correction to `EXPERIMENT_PLAN.md` is to make that
  cut explicit and *default*, not merely available.

### Frontier Necessity Check
Not applicable — no frontier ML primitive is central to this design (see Modern Primitive Usage
above). Skipped explicitly rather than forced.

## Experiment Design Handoff

- **Anchor claim ID:** C1
- **Must-prove claims (ordered):** C1, then C2 (linear/blocky only)
- **Must-run ablations:** placebo cover (C1), destocked-subsample (C1), `cover_pp10`-only vs.
  linear/blocky (C2)
- **Critical datasets / splits / metrics:** `CIBO_HISTORICAL_TSDM_80X80_V3` (needs a fresh pull —
  see correction below), `PADDOCK_LOAD_HISTORIES` (already trusted), SILO SPEI (already local),
  national `shelter_categories`/linear-classification raster (**path pending user confirmation —
  do not use the candidate path without sign-off, per explicit instruction**), archived mortality
  analysis table (read-only).
- **Strongest baseline family per claim:** `cover_pp10` alone, throughout — every richer
  covariate must beat this specific baseline, not a strawman.
- **Central frontier primitive:** none.
- **Highest-risk assumptions:** (1) the CIBO pull's beta-filtered size is unknown until run; (2)
  the national category raster's current, correct path is not yet confirmed; (3) `cover_pp10`'s
  narrow dose range may limit resolution on any interaction/split.
- **Hard constraints:** one Duo push (CIBO pull); no GPU; raster path must be user-confirmed before
  use (explicit instruction, not a soft preference).
- **Must-run vs. nice-to-have boundary:** C1 + C2(linear/blocky-only) + their required ablations
  are must-run. `sheltered_frac` (Idea F), height-scaled exposure (Idea M), Sentinel-2 downscaling
  (Idea N), and all of Ideas H/I/J/K/L are nice-to-have/sequenced follow-ons, explicitly *not*
  needed to defend C1/C2 as scoped here.

## Compute & Timeline Estimate
- No GPU. CPU/analyst time: ~3-5 days total for C1+C2 as scoped (down from `EXPERIMENT_PLAN.md`'s
  implicit ~7-9 days across B0-B3 with the full Idea F + spec-curve bundle included by default).
- Data cost: one Duo-gated Snowflake pull (CIBO); everything else already local.
- Biggest bottleneck: the national raster path confirmation (blocking, per explicit user
  instruction) and the CIBO pull's unknown post-filter size.
