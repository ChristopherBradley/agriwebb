> **Addendum (2026-08-27, after `idea-review`)**: this document is left as the frozen
> refine-research output. A subsequent `idea-review` pass (`output/IDEA_REVIEW_REPORT.md`, verdict
> PROCEED WITH CHANGES) found this proposal's headline claim — "paddock FE absorbs every
> time-invariant confounder" — overstated: it protects the *level* of cover but not the
> drought×cover *interaction*, which is identified off anything time-varying that correlates with
> both cover and drought (terrain, pasture type, drought-driven management response, retrieval
> artefacts) — and this project's own B6 case-crossover already demonstrated exactly this failure
> mode on a different outcome. It also found the TSDM external-validation gap below, labelled
> "unresolved," has untried candidate fixes already in the project's own schema probe, and a
> blocking technical risk (join-key encoding mismatch) neither this document nor Revision 1 of
> `EXPERIMENT_PLAN.md` caught. **`output/EXPERIMENT_PLAN.md` (Revision 2) is the current,
> corrected operational plan — read that, not this document, for what to actually run.**

# Research Proposal: Tree Cover and Pasture Biomass — A Paddock-FE Drought-Interaction Test

**Status**: REVISE-addressed after 1 round (adapted process — see note below; not independently
re-scored to confirm ≥9/10, given time/token budget for this session).
**Round 0 Score**: 6.25/10 (subagent review, no Codex MCP configured), Verdict: REVISE.
**Anchor Preserved**: corrected, not preserved as originally stated — Round 0's anchor materially
misstated the archived investigation's conclusion (omitted its fired negative control and residual
spatial autocorrelation). Fixed in Round 1; see `REFINE_REPORT.md` for the full account.

**Process note**: this skill's standard loop (iterate review↔revise until score ≥9 or 5 rounds) was
capped at one review + one revision, given the narrow, well-specified nature of the Round 0
review's findings and this session's time/token budget. The revision below addresses every
CRITICAL and IMPORTANT item the reviewer raised; it has not been sent back for re-scoring. Treat
this as "ready to hand to `experiment-design` for a re-plan," not as an independently verified 9/10.

## Problem Anchor
- **Bottom-line problem**: does paddock-level tree cover change satellite-derived pasture
  biomass on AgriWebb beta farms? This is tested as its own question, on its own merits — not as a
  vehicle for resolving the archived mortality investigation.
- **Must-solve bottleneck**: nobody has tested cover-vs-biomass at this scale (national,
  paddock-level, multi-year satellite panel) with a design strong enough to survive the specific
  failure mode — confounding with something spatially/managerially structured, not shelter — that
  the archived investigation's own negative control and residual-autocorrelation gate already
  demonstrated this dataset is prone to on a *different* outcome (mortality).
- **Non-goals**: resolving the archived investigation's mortality puzzle. Its Stage 1 negative
  control already fired (cover predicts mortality just as strongly, RR 1.236 vs. 1.190, in
  confined settings where shelter is physically impossible) and residual spatial autocorrelation
  survived property FE (Moran's *I* = 0.182, p=0.001) — its own anti-claim table records
  **"ANTI-CLAIM SUPPORTED — the association is confounded."** No covariate refinement on that
  frozen cross-sectional table can undo a fired negative control. This proposal does not attempt
  to.
- **Constraints**: CPU-bound observational statistics on gadi; one new Duo-gated Snowflake pull
  (`CIBO_HISTORICAL_TSDM_80X80_V3`); SILO climate and national tree/shelter-category rasters
  already local; `shelterbelts` conda env.
- **Success condition**: a drought×cover interaction effect (or a clean, diagnostically-verified
  null) on satellite pasture biomass that survives a contamination check, a placebo, a
  grazing-pressure-free subsample, a biomass-side negative control, and a residual
  spatial-autocorrelation gate — the same diagnostic discipline that gave the archived
  investigation's own results their credibility, applied here to a cleaner design.

## Method Thesis
- **One-sentence thesis**: a paddock-fixed-effects drought×cover interaction on satellite TSDM —
  which absorbs every time-invariant confounder in one estimating equation, rather than requiring
  five stages to eliminate them one at a time as the archived investigation did — is the sharpest,
  most defensible test of whether tree cover changes pasture biomass in this dataset.
- **Dominant contribution**: C1 (below).
- **Optional supporting contribution**: none this round, by design (see Explicit
  non-contributions).
- **Explicit non-contributions**: resolving the archived mortality puzzle; any richer tree-cover
  covariate (linear-vs-blocky, wind-sheltered fraction, height-scaled exposure, Sentinel-2
  downscaling) — all deferred, see Open Weaknesses.
- **Why this is the smallest adequate intervention**: one outcome (TSDM), one pre-committed
  estimator (PPML + FE, no undecided menu), one anchor identification strategy (the paddock-FE
  interaction), one new data pull.

## Proposed Method

### Complexity Budget
- **Frozen/reused**: the archived investigation's residual-Moran's-*I* diagnostic (B4.1, reused
  read-only); `cover_pp10` as the sole cover covariate.
- **New**: a PPML+FE estimator for a continuous non-negative outcome (TSDM is not a count — the
  archived investigation's NB/Poisson-offset machinery for mortality counts is not reused as-is);
  SPEI-3/6 drought-period definitions per property; a biomass-side negative control; destocked-month
  subsample reuse from `PADDOCK_LOAD_HISTORIES`.
- **Intentionally rejected**: Tobit (inconsistent under FE — incidental parameters problem); the
  archived-mortality re-fit; all richer cover covariates (deferred, not needed for this claim).

### System Overview
1. Pull + quality-filter `CIBO_HISTORICAL_TSDM_80X80_V3` (≥80% valid-pixel-count paddock-months)
   → paddock-month TSDM panel, beta cohort.
2. Contamination diagnostic (B0): does the retrieval read canopy as biomass? Numeric go/no-go gate
   (see Failure Modes).
3. Descriptive triptych (TOTAL/GREEN/DRY TSDM ~ `cover_pp10`, property FE, placebo-banded) —
   context for C1, not itself a claim.
4. **Anchor**: paddock-FE drought×cover interaction (PPML, SPEI-3/6-defined periods, wild cluster
   bootstrap SEs).
5. Robustness suite: destocked-month subsample; biomass negative-control stratum; residual
   Moran's *I* with spatial-block-CV fallback.

### Core Mechanism
- **Input**: paddock-month TSDM (total/green/dry, kg DM/ha, quality-filtered), `cover_pp10`,
  paddock/property identifiers, SILO SPEI-3/6.
- **Estimator**: PPML with paddock FE (interaction model) / property FE (descriptive level model)
  plus month-of-sample FE; cluster-robust SEs at property with a wild cluster bootstrap for the
  interaction terms (154 clusters is not comfortably asymptotic for standard cluster-robust
  inference).
- **Why this is the main contribution**: applies the archived investigation's own diagnostic
  rigor (negative control, spatial-autocorrelation gate, honest null reporting) to a design that
  doesn't inherit its specific, already-demonstrated failure mode.

### Modern Primitive Usage
None. No LLM/VLM/diffusion/RL component is appropriate or central — classical fixed-effects
econometrics on a remote-sensing-derived panel. The reviewer explicitly validated this call
(scored 9/10) and additionally flagged that "no ML" should not be read as "no modern methods" —
the honest modernization here is econometric: PPML over an ad hoc offset/link choice, and a wild
cluster bootstrap over naive cluster-robust SEs on a modest number of clusters. Both adopted above.

### Integration Point
Reuses the `extract_zonal_layer.py`-style zonal-extraction pattern already established in the
archived investigation, applied to the new CIBO pull instead of canopy height. No new backbone.

### Training Recipe (estimation recipe — not applicable in the ML sense)
PPML + FE as specified above; SPEI-3 (or SPEI-6) primary drought-period threshold (SPEI ≤ −1.0),
SPEI-1 and continuous rainfall-anomaly as named robustness, not a sweep; 80% valid-pixel-count
quality filter, both thresholds pre-declared here rather than left tunable post-hoc.

### Failure Modes and Diagnostics
- **Contamination artefact** → B0's amplitude/BARE/valid-pixel-count diagnostic, with a numeric
  pass/fail rule to be fixed before running (e.g. cover's effect on seasonal amplitude
  distinguishable from zero at the same CI width used for the level effect) → fallback: stop.
- **Grazing-management artefact** → destocked-subsample must replicate the direction found in the
  full panel.
- **Residual spatial structure the FE doesn't absorb** → Moran's *I* gate; fallback is spatial-block
  CV, reusing the archived investigation's own code path.
- **Narrow dose range** (median cover 2%, confirmed directly against the archived analysis table)
  may limit interaction resolution even with paddock FE → report CIs honestly; a wide CI that
  doesn't exclude a meaningful effect is a different, more honest finding than a false precise
  null.

### Novelty and Elegance Argument
No prior work tests cover-vs-biomass at paddock scale nationally with a paddock-FE drought
interaction; the closest analogue (Hernández-Salmerón et al. 2022) is a global meta-analysis, not
a within-paddock causal-flavoured design on satellite data. This proposal's delta is narrow: one
outcome, one identification strategy, borrowed diagnostic discipline from a related but distinct
investigation — not a general shelterbelt-characterization exercise.

## Claim-Driven Validation

### Claim C1 (ANCHOR): Within paddocks, tree cover's association with satellite pasture biomass
crosses over by climate period (negative/null in wet periods, positive in drought), and survives a
contamination check, a grazing-pressure-free subsample, a negative control, and a spatial gate.
- **Anti-claim to rule out**: (a) satellite-retrieval artefact; (b) grazing-management artefact;
  (c) unabsorbed spatial structure, not a paddock-specific effect.
- **Dataset / split / task**: `CIBO_HISTORICAL_TSDM_80X80_V3` (new pull), paddock-month panel
  2017–2026, beta cohort; SILO SPEI-3/6 (already local, `/g/data/xe2/datasets/Climate_SILO/`);
  destocked-month and biomass-negative-control strata from already-trusted `PADDOCK_LOAD_HISTORIES`.
- **Baseline family + isolating ablations**: single PPML+FE specification (no menu) vs.
  permutation placebo (a); destocked-only subsample (b); residual Moran's *I* / spatial-block CV
  (c).
- **Decisive metric**: γ, δ (drought-period, wet-period interaction coefficients), wild-cluster-
  bootstrap CIs.
- **Success criterion**: opposite-signed γ/δ matching the literature's global direction, surviving
  all four checks above.
- **Failure interpretation**: a clean, diagnostically-verified null is a complete result, not a
  failed experiment.
- **Seeds/variance protocol**: wild cluster bootstrap; 1,000 within-property permutations for
  placebo.
- **Compute envelope**: 2-3 analyst-days once the pull lands.

### Simplicity / Deletion Check
- **Overbuilt variant ruled out**: the archived-mortality re-fit and the full richer-covariate
  horse-race (`EXPERIMENT_PLAN.md`'s original Block 3) — cut entirely, not merely deferred to a
  later block, because the mortality re-fit specifically cannot deliver what it promised (see
  Problem Anchor).

### Frontier Necessity Check
Not applicable — no frontier primitive is central; validated as the correct call by the reviewer.

## Experiment Design Handoff
- **Anchor claim ID:** C1
- **Must-prove claims:** C1 only
- **Must-run ablations:** contamination gate, permutation placebo, destocked-subsample, biomass
  negative control, residual Moran's *I*/spatial-block CV
- **Critical datasets / splits / metrics:** `CIBO_HISTORICAL_TSDM_80X80_V3` (pull required — one
  Duo push), SILO SPEI-3/6 (local), `PADDOCK_LOAD_HISTORIES` (local, trusted)
- **Strongest baseline family:** `cover_pp10`, PPML+FE, single specification
- **Central frontier primitive:** none
- **Highest-risk assumptions:** CIBO pull's beta-filtered size unknown until run; median 2% cover
  dose range may limit interaction resolution
- **Hard constraints:** one Duo push; no GPU; no richer-covariate raster needed for this scope
  (defers the national-raster-path confirmation question entirely — it is not on this proposal's
  critical path)
- **Must-run vs. nice-to-have boundary:** C1 + its four checks are must-run. Everything else from
  `IDEA_REPORT.md`/`EXPERIMENT_PLAN.md` (richer covariates, mortality re-fit, phenology, stability
  outcomes, mediation, overstocking) is deferred, pending C1's result.

## Compute & Timeline Estimate
- No GPU. ~2-3 analyst-days for C1 once the CIBO pull lands (down from Round 0's ~3-5 days and the
  original `EXPERIMENT_PLAN.md`'s implicit ~7-9 days across its full Block 0-3 scope).
- Data cost: one Duo-gated pull; everything else already local.
- Biggest bottleneck: the CIBO pull's unknown post-filter size.

## Open Weaknesses
- **No external validation anchor for TSDM.** The CIBO product is a commercial remote-sensing
  output with no independent ground-truth check planned. The reviewer flagged this as
  near-disqualifying for a headline claim at a strong remote-sensing venue. This proposal does not
  resolve it — no field-cut or published-benchmark comparison dataset has been identified for this
  project. Needs a decision (accept as a stated limitation, or scope in a validation step) before
  a paper-grade write-up, though it does not block running C1 itself.
- **No sample-representativeness characterization of the beta cohort** against national
  agricultural land — Stage 5 of the archived investigation already showed early-adopter cohorts
  in this exact dataset differ systematically on mortality, exposure, and cover. The same caution
  likely applies to any biomass claim's generalizability and is not yet addressed here.
- **Deferred, not solved**: the archived mortality puzzle remains open. If revisited, the
  reviewer's recommended framing is a separately-labelled **Stage 6 of the archived investigation**
  (not folded into this proposal), with a negative-control decomposition as a mandatory
  component and a pre-declared (not post-hoc swept) classification threshold — and the reviewer's
  own power check (the confined-stock negative control is small, ~n=166-205 depending on exposure
  filter, across ~22-43 properties) should be resolved before committing to that path.
- **Seasonal wind-sheltered fraction** (prevailing wind rotates on fixed geometry) is recorded as
  the strongest deferred follow-on — closer to a natural experiment than any cover covariate tried
  so far — but requires new raster processing (seasonal wind inputs to the sibling repo's
  `shelter_categories.py`), not a zonal join against an existing product, and is out of scope for
  this round.
- **National `linear_categories`/richer-covariate raster path** — per the user's direct
  correction, "linear_categories" has been superseded/folded into a newer "shelter_categories"
  pipeline stage; the candidate current path
  (`/scratch/xe2/cb8590/barra_trees_s4_ag_noxy_df_4326_2025/indices/`) is explicitly **not to be
  used without the user's sign-off**, since it is under active concurrent development. Moot for
  this proposal's must-run scope (no richer covariate needed for C1), but relevant if any deferred
  idea above is picked up later.
