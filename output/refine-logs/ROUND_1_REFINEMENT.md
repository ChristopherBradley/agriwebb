# Round 1 Refinement

## Problem Anchor (corrected — see Anchor Check)
- **Bottom-line problem**: does paddock-level tree cover change satellite-derived pasture
  biomass on AgriWebb beta farms — a clean, self-contained test of the shelterbelt-productivity
  question at a scale nobody has tested it at, motivated by (but not required to resolve) an
  archived investigation that found tree cover confounded with something else entirely.
- **Must-solve bottleneck**: whether a within-property/paddock design against a genuinely
  different outcome (satellite biomass, not mortality) and a genuinely different identification
  strategy (paddock-FE drought interaction, not a cross-sectional cover coefficient) produces a
  believable, honestly-reported effect — positive, negative, or a clean null.
- **Non-goals**: resolving the archived mortality puzzle (see Anchor Check — the evidence says
  this design cannot do that); building a new remote-sensing method; claiming the mortality
  question is closed by anything in this proposal.
- **Constraints**: unchanged from Round 0.
- **Success condition**: a signed or null biomass effect that survives a contamination check, a
  grazing-pressure-free subsample, a placebo, and — new in this round — a biomass-side negative
  control and a residual spatial-autocorrelation gate, reusing the exact diagnostic culture the
  archived investigation used on mortality.

## Anchor Check
- **Original bottleneck** (as scoped in Round 0): test whether tree cover changes pasture biomass,
  and whether a richer covariate explains the archived mortality puzzle.
- **What the reviewer found that changes this**: the archived investigation did not end at "real,
  unexplained puzzle." Stage 1's own decisive result (`EXPERIMENT_RESULT.md` B5, lines 20-25,
  60-64) is a **non-null negative control**: cover predicts mortality just as strongly (RR 1.236,
  CI 1.122–1.362, p=1.8×10⁻⁵) in confined settings (yards/pens/laneways) where paddock trees
  cannot physically shelter anything, and residual spatial autocorrelation survives property FE
  (Moran's *I* = 0.182, p=0.001). The investigation's own anti-claim table (line 38) records this
  as **"ANTI-CLAIM SUPPORTED — the association is confounded."** Stages 2-5 then refuted eight
  *named candidates* for what that confound is (infrastructure, land quality, terrain, recording
  delay, cluster-proxy, discovery-delay, predation/lambing, cold-stress interaction) — but the
  design itself had already been told, by its own negative control, that it cannot separate
  shelter from whatever is happening near infrastructure/management. **No covariate refinement on
  that same cross-sectional table can fix a design flaw a negative control already identified.**
- **Does the revised method still address a real bottleneck?** Yes, but a narrower and more
  honest one: does tree cover change pasture biomass at all, tested on genuinely different data
  (a multi-year satellite panel, not the frozen mortality cross-section) with a genuinely
  different identification strategy (paddock FE absorbing every time-invariant confounder in one
  line, rather than a cross-sectional coefficient). This is real, was never actually tested
  before, and does not inherit the mortality design's specific flaw.
- **Reviewer suggestions rejected as drift**: none of the reviewer's core recommendations are
  drift — they tighten the anchor rather than move it. One partial pushback: the reviewer's
  proposed negative-control decomposition of the confined-stock subsample (running
  linear/blocky on it) is good *if* the mortality re-fit were kept — but since that re-fit is
  being cut (see Simplicity Check), that specific sub-recommendation is moot. The general
  principle behind it (biomass needs its own negative control) is kept and applied to biomass
  instead.

## Simplicity Check
- **Dominant contribution after revision**: one claim, one outcome, one dataset. C1 alone —
  within-property/paddock evidence on whether tree cover changes satellite pasture biomass,
  anchored by the paddock-FE drought×cover interaction (not the cross-sectional level effect).
- **Components removed**:
  - **C2 cut entirely** — the linear-vs-blocky re-fit of the archived mortality model. Per the
    review: the coupling to C1 was rhetorical (different outcome, different dataset, different
    unit of analysis, different identification), and no covariate split can repair a design whose
    own negative control already fired. Re-scoped as a candidate **Stage 6 of the archived
    investigation** (a separate, explicitly-labelled deliverable, not this proposal's claim) —
    listed under Open Weaknesses / Deferred, not deleted from the record.
  - **Tobit estimator** — inconsistent under fixed effects (incidental parameters problem),
    removed from the estimator menu entirely rather than left as an option.
  - **Wind-sheltered fraction (Idea F), height-scaled exposure (Idea M), Sentinel-2 downscaling
    (Idea N)** — remain cut from must-run scope, as in Round 0. New in this round: the reviewer's
    distinction between *static* sheltered-fraction (correctly cut — confounded with deliberate
    management, no better identified than the linear/blocky split) and *seasonal* sheltered-fraction
    (wind rotates on fixed geometry — a genuinely stronger natural-experiment argument than
    anything else in the idea set) is recorded as the specific, prioritized first follow-on rather
    than left in an undifferentiated deferred list.
- **Reviewer suggestions rejected as unnecessary complexity**: the reviewer's alternative of
  *keeping* linear/blocky on the biomass outcome only (not the mortality re-fit) was considered
  and rejected for this round — it reintroduces exactly the land-quality confounding the reviewer
  itself flags as linear/blocky's fatal weakness ("remnant bush occupies worse land" is a
  land-quality statement, not a mechanism split), and it depends on an unconfirmed raster path
  that is no longer needed for the now-narrower C1-only scope. Deferred alongside seasonal-F as a
  second-round addition once C1's core result exists and the raster path is confirmed.
- **Why the remaining mechanism is still the smallest adequate route**: a single outcome (TSDM), a
  single pre-committed estimator (PPML + FE, see below), a single anchor identification strategy
  (paddock-FE drought interaction), one new data pull. Nothing about the design is undecided at
  handoff to `deploy-experiment`.

## Changes Made

### 1. Problem Anchor and success condition
- **Reviewer said**: the anchor materially misstates the archived investigation's conclusion by
  omitting the fired negative control and the residual spatial autocorrelation.
- **Action**: rewrote the anchor above to state both explicitly and quote the archive's own
  anti-claim verdict.
- **Reasoning**: an anchor a domain-expert reviewer of the archived work would immediately correct
  is not a safe foundation for anything built on top of it — this needed fixing before any other
  change.
- **Impact on core method**: C2 no longer claims to be able to "close the puzzle" (nothing on the
  archived table can); C1 stands on its own, independent merit instead of borrowed urgency from
  the mortality question.

### 2. Estimator: pre-committed, single primary specification
- **Reviewer said**: the estimator was underspecified (OLS vs. Tobit undecided; Tobit is
  inconsistent under FE; "offset/link" language conflated a rate-model concept with a
  non-negative-outcome problem; time FE unspecified for the level models; clustering level
  unspecified for the panel; SPEI horizon backwards for a slow-accumulating variable like pasture
  drought stress).
- **Action**: **primary specification is now PPML (Poisson pseudo-maximum-likelihood) with
  paddock FE (interaction models) / property FE (level models) + month-of-sample FE, cluster-robust
  SEs at property with a wild cluster bootstrap for interaction terms** (154 clusters is not
  comfortably asymptotic). `log(1+TSDM)` OLS is the one named robustness check. Tobit is removed
  from the menu. **SPEI-3 (or SPEI-6) is primary** for the drought-period definition; SPEI-1 and
  the continuous rainfall-anomaly version are robustness only.
- **Reasoning**: PPML is the standard econometric answer for a non-negative outcome with zeros
  (Silva & Tenreyro), was previously mis-filed under "count-model machinery" and rejected for the
  wrong reason; a 1-month SPEI is closer to a rainfall anomaly than a drought signal for a
  slow-accumulating variable like standing pasture biomass.
- **Impact on core method**: removes six previously-undecided analyst choices from the critical
  path; `deploy-experiment` can now implement this without re-deriving scope.

### 3. Anchor claim promoted: drought interaction over the level effect
- **Reviewer said**: Contribution Focus named the drought interaction as the anchor while C1's own
  decisive metric/success criterion were built on the level effect — an internal inconsistency,
  and the level effect is the leg most exposed to exactly the confounding the archived
  investigation already demonstrated this data can carry.
- **Action**: the paddock-FE drought×cover interaction is now explicitly the sole anchor claim and
  decisive result; the level effect (TOTAL/DRY/GREEN triptych) is demoted to a descriptive,
  placebo-banded table that motivates and contextualizes the interaction, not a claim in its own
  right.
- **Reasoning**: paddock FE absorbs, in one estimating equation, every time-invariant confounder
  the archived investigation spent five stages eliminating one at a time — it is simply a stronger
  design, and the document should say so unambiguously.

### 4. Restored: a biomass-side negative control and a spatial-autocorrelation gate
- **Reviewer said**: the proposal absorbed the archive's *result* but not its *method* — the two
  most valuable methodological contributions of the archived work (a negative control; a residual
  spatial-autocorrelation check) are both absent from the biomass design.
- **Action**: added two new, cheap must-run checks: (a) a **biomass negative control** — TSDM in a
  stratum where the light-competition/shelter mechanism should be structurally absent or minimal
  (candidate: paddocks classified `PASTURE_STATE != 'Grazing'` or a spatially-offset placebo
  cover, in addition to the within-property permutation placebo already planned); (b) **residual
  Moran's *I* on model residuals**, reusing the archived investigation's own B4.1 code path, with
  spatial-block CV as the pre-committed fallback if it fires.
- **Reasoning**: this is the exact diagnostic culture that gave the archived investigation its
  credibility, and it is what makes a positive biomass finding trustworthy rather than merely
  significant.

### 5. Forking-paths discipline restored in miniature
- **Reviewer said**: cutting the specification-curve (Idea G) while retaining any re-analysis of
  cover risks exactly the researcher-degrees-of-freedom problem specification curves exist to
  discipline.
- **Action**: since C2 (the frozen-table re-fit) is cut entirely, the sharpest version of this
  concern no longer applies. What remains: the quality-filter threshold (valid-pixel cutoff) and
  the drought-period definition (SPEI horizon/threshold) are now **pre-declared here, before any
  model is fit**, rather than left as post-hoc tunable defaults — 80% valid-pixel cutoff, SPEI ≤
  −1.0 (3- or 6-month), both stated as the primary spec with one named robustness variant each,
  not a sweep.

## Revised Proposal

### Problem Anchor
*(as corrected above)*

### Method Thesis
- **One-sentence thesis**: a paddock-fixed-effects drought×cover interaction on satellite pasture
  biomass — the strongest identification available in this dataset, absorbing every
  time-invariant confounder the archived mortality investigation spent five stages eliminating
  one at a time — tests the shelterbelt-productivity question cleanly, independent of and without
  relying on the archived mortality puzzle for its motivation.
- **Dominant contribution**: C1 only (biomass, drought-interaction-anchored).
- **Optional supporting contribution**: none retained as must-run this round (level-effect
  triptych is now descriptive context for C1, not a separate claim).
- **Explicit non-contributions**: resolving the archived mortality puzzle (the negative control
  already shows this design class cannot); any richer tree-cover covariate (Ideas E/F/M/N) —
  deferred, see Open Weaknesses.

### Contribution Focus
- **Dominant**: C1 (drought-interaction-anchored biomass effect).
- **Supporting**: none (deliberately, per Simplicity Check).
- **Non-contributions**: as above.

### Proposed Method — Complexity Budget
- **Frozen/reused**: archived investigation's B4.1 Moran's *I* diagnostic code (reused, not
  modified); `cover_pp10` as the sole cover covariate this round; property/paddock identifiers.
- **New**: PPML + FE estimator function for a continuous non-negative outcome; SPEI-3/6 drought
  periods per property; destocked-month flag reuse from `PADDOCK_LOAD_HISTORIES`; a biomass-side
  negative control stratum.
- **Intentionally rejected**: Tobit; the archived mortality re-fit (C2); linear/blocky,
  wind-sheltered, height-scaled, and Sentinel-2-downscaled covariates (all deferred).

### Claim-Driven Validation (revised)

#### Claim C1 (ANCHOR): Within paddocks, tree cover's association with satellite pasture biomass
crosses over by climate period — negative or null in wet periods, positive in drought — and this
is not a retrieval artefact, a grazing-management artefact, or a spatial-autocorrelation artefact.
- **Anti-claim to rule out**: (a) satellite-retrieval artefact (canopy read as biomass); (b)
  grazing-management artefact (treed paddocks stocked/used differently); (c) the effect is really
  spatial structure the FE doesn't absorb, not a paddock-specific cover effect.
- **Dataset / split / task**: `CIBO_HISTORICAL_TSDM_80X80_V3` (fresh pull, beta-filtered),
  paddock-month panel 2017–2026; SILO SPEI-3/6 per paddock (already local); destocked-months
  subsample; a biomass negative-control stratum (non-grazing `PASTURE_STATE`, or spatially-offset
  placebo cover if that stratum is too small).
- **Baseline family + isolating ablations**: `cover_pp10`-only PPML+FE model (the single
  specification, no menu); permutation placebo (anti-claim a); destocked-only subsample
  (anti-claim b); residual Moran's *I* + spatial-block-CV fallback (anti-claim c).
- **Decisive metric**: γ, δ — the drought-period and wet-period interaction coefficients — with
  cluster-robust CIs (wild bootstrap).
- **Success criterion**: γ and δ opposite-signed, direction matching Hernández-Salmerón et al.
  2022's global pattern (positive cover×drought, negative/null cover×wet); AND no contamination
  signature (B0); AND direction consistent on the destocked subsample; AND Moran's *I* on
  residuals not significant, or spatial-block CV confirms the point estimate.
- **Failure interpretation**: a null interaction, or one that fails the negative-control/spatial
  checks, is a complete, publishable, honestly-reported result on its own — matches this project's
  established culture (the archived investigation's own SILO reversal, caught and refuted before
  being reported as real).
- **Seeds/variance protocol**: wild cluster bootstrap (154 property clusters is not comfortably
  asymptotic for standard cluster-robust SEs on an interaction term); 1,000 within-property
  permutations for the placebo (cheap on CPU).
- **Compute envelope**: 2-3 analyst-days once the CIBO pull lands (down from Round 0's ~3-5 days
  and the original `EXPERIMENT_PLAN.md`'s ~7-9 days).

### Simplicity / Deletion Check
- **Overbuilt variant ruled out (this round)**: the archived-mortality re-fit (C2) and the full
  richer-covariate horse-race (Block 3). Both cut entirely from must-run scope, not merely
  reordered.
- **Comparison / decisive metric**: n/a — this is a deletion, not a comparative check, justified
  by the anti-claim table already resolved in Stage 1 of the archived investigation (the negative
  control fired; no covariate split on that table can un-fire it).

### Frontier Necessity Check
Not applicable — unchanged from Round 0.

## Experiment Design Handoff (revised)
- **Anchor claim ID:** C1 (single claim this round)
- **Must-prove claims:** C1 only
- **Must-run ablations:** contamination gate (B0), permutation placebo, destocked-subsample,
  biomass negative-control stratum, residual Moran's *I* / spatial-block CV
- **Critical datasets / splits / metrics:** `CIBO_HISTORICAL_TSDM_80X80_V3` (new pull needed),
  SILO SPEI-3/6 (already local), `PADDOCK_LOAD_HISTORIES` (already trusted)
- **Strongest baseline family:** `cover_pp10` PPML+FE, single specification
- **Central frontier primitive:** none
- **Highest-risk assumptions:** CIBO pull's post-filter size unknown until run; narrow cover dose
  range (median 2%, per the reviewer's direct check of the archived table) may limit interaction
  resolution even with paddock FE
- **Hard constraints:** one Duo push; no GPU
- **Must-run vs. nice-to-have boundary:** C1 + its four checks are must-run. Everything
  cover-covariate-richer (linear/blocky, seasonal wind-sheltered fraction, height-scaled exposure,
  Sentinel-2 downscaling) and the archived-mortality re-fit are nice-to-have / Stage-6-candidate,
  explicitly deferred pending C1's result.
