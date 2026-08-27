# Experiment Plan — Tree Cover and Pasture Biomass (Revised)

> **Revision note (2026-08-27)**: this replaces the original 5-block, two-claim plan after a
> `refine-research` pass caught a load-bearing factual error in that plan's own framing (see
> below) and cut its scope from two claims to one. The original plan's history is preserved in
> git; this file is the corrected, current plan. Canonical method document:
> `output/refine-logs/FINAL_PROPOSAL.md` — read that in full; this file operationalizes it into
> execution blocks and does not repeat its reasoning.

**Problem**: Does paddock-level tree cover change satellite-derived pasture biomass (TSDM) on
AgriWebb beta farms, tested on its own merits via the strongest identification design available
in this dataset (a paddock-fixed-effects drought×cover interaction)?
**Method Thesis**: Paddock fixed effects absorb every time-invariant confounder in one estimating
equation — the same confounders the archived mortality investigation spent five stages eliminating
one at a time — making the drought interaction the sharpest available test of whether tree cover
changes pasture biomass.
**Date**: 2026-08-27 (revised)
**Upstream**: `output/LIT_REVIEW_REPORT.md`, `output/IDEA_REPORT.md`,
`output/refine-logs/FINAL_PROPOSAL.md` (refined method — read this one in full).

## Correction this revision makes

The original `EXPERIMENT_PLAN.md` (and, upstream of it, `LIT_REVIEW_REPORT.md` and
`IDEA_REPORT.md`) described the archived mortality investigation as ending in "a real,
unexplained puzzle." That is incomplete in a load-bearing way: **Stage 1's own negative control
fired.** Cover predicted mortality just as strongly (RR 1.236, CI 1.122–1.362, p=1.8×10⁻⁵) in
confined settings (yards, feedlots, pens) where paddock trees cannot physically shelter anything,
and residual spatial autocorrelation survived property fixed effects (Moran's *I* = 0.182,
p=0.001). The archived investigation's own anti-claim table records
**"ANTI-CLAIM SUPPORTED — the association is confounded."** No covariate refinement on that frozen
cross-sectional table can undo a fired negative control — so this plan **no longer attempts to
resolve the archived mortality puzzle**. It tests a genuinely different, self-sufficient claim
(cover vs. biomass) on genuinely different data (a multi-year satellite panel) with a genuinely
different identification strategy (paddock FE + drought interaction, not a cross-sectional
coefficient), borrowing the archived investigation's diagnostic *discipline* (negative controls,
spatial-autocorrelation gates, honest null reporting) rather than its *conclusion*.

## Claim Map

| Claim | Why It Matters | Minimum Convincing Evidence | Linked Blocks |
|---|---|---|---|
| **C1 (sole claim)** — Within paddocks, tree cover's association with satellite pasture biomass crosses over by climate period (negative/null wet, positive drought) | Tests the shelterbelt-productivity question at a scale nobody has tested it at, with the strongest identification available in this dataset | γ, δ opposite-signed matching the literature's global direction; survives a contamination check, a grazing-pressure-free subsample, a biomass-side negative control, and a residual spatial-autocorrelation gate | B0, B1 |

**Not claimed**: resolution of the archived mortality puzzle; any causal claim beyond the
paddock-FE interaction's natural-experiment logic.

## Paper Storyline
- **Main paper must prove**: C1 survives all four checks (contamination, placebo,
  destocked-subsample, negative-control/spatial gate).
- **Appendix can support**: the descriptive TOTAL/GREEN/DRY level triptych (context, not a claim).
- **Experiments intentionally cut** (see `FINAL_PROPOSAL.md`'s Simplicity/Deletion Check and Open
  Weaknesses for full reasoning):
  - The archived-mortality re-fit (previously "C2") — cut entirely, not deferred as a sub-block.
    If ever revisited, it belongs as a separately-labelled **Stage 6 of the archived
    investigation**, not this proposal.
  - The full richer-covariate horse-race (linear/blocky, wind-sheltered fraction,
    specification-curve sweep) — deferred pending C1's result; not needed for C1 and depends on a
    raster path the user has explicitly asked not to be used without sign-off (see Risks).
  - Height-scaled exposure (Idea M), Sentinel-2 downscaling (Idea N) — deferred, same reason.
  - Tobit as an estimator option — removed (inconsistent under fixed effects).

## Experiment Blocks

### Block 0: Pull, Sanity, and Contamination Gate — `MUST-RUN`
- **Claim tested**: protects C1's anti-claim (a) — satellite-retrieval artefact.
- **Dataset / task**: chunked pull of `CIBO_HISTORICAL_TSDM_80X80_V3` (national, 373M rows,
  filtered locally to the beta cohort post-hoc — WHERE cannot push down, per established
  pattern), one Duo push; ≥80% valid-pixel-count quality filter; regress `BARE`/valid-pixel-count/
  seasonal-amplitude on `cover_pp10` (property FE) with a **pre-declared numeric pass/fail rule**
  (state before running: e.g. cover's amplitude coefficient CI must exclude the level-effect CI
  width to count as "not contamination").
- **Success criterion**: no contamination signature.
- **Failure interpretation**: contamination signature found → **stop**, do not proceed to C1.
- **Priority**: MUST-RUN.

### Block 1: Anchor — Paddock-FE Drought×Cover Interaction, With Full Diagnostic Suite — `MUST-RUN`
- **Claim tested**: C1.
- **Dataset / task**: paddock-month TSDM panel (post-B0 filter); SILO SPEI-3 or SPEI-6
  (`/g/data/xe2/datasets/Climate_SILO/`, already local, no new pull) defining drought/wet periods
  per property (SPEI ≤ −1.0, pre-declared, not swept); destocked-month subsample and a biomass
  negative-control stratum from `PADDOCK_LOAD_HISTORIES` (already trusted, multi-year).
- **Estimator (pre-committed, single specification)**: PPML with paddock FE (interaction model) /
  property FE (descriptive level model) + month-of-sample FE; cluster-robust SEs at property with
  a wild cluster bootstrap for interaction terms (154 clusters is not comfortably asymptotic).
  `log(1+TSDM)` OLS is the one named robustness check. **No Tobit.**
- **Compared systems**: real interaction vs. 1,000-permutation within-property placebo;
  full-panel vs. destocked-only; grazing paddocks vs. biomass negative-control stratum.
- **Metrics**: γ, δ (drought/wet interaction coefficients) with wild-bootstrap CIs; residual
  Moran's *I* on model residuals (reusing the archived investigation's B4.1 code, read-only).
- **Success criterion**: opposite-signed γ/δ matching Hernández-Salmerón et al. 2022's direction,
  surviving the destocked-subsample and negative-control checks, with Moran's *I* non-significant
  (or spatial-block CV confirming the point estimate if it is significant).
- **Failure interpretation**: a clean, diagnostically-verified null is a complete, publishable
  result — matches this project's established culture of honest null/refuted reporting.
- **Table / figure target**: Table 1 (descriptive triptych + placebo band), Table 2 (interaction
  coefficients), Figure 1 (interaction plot), Table 3 (negative control + Moran's *I*).
- **Priority**: MUST-RUN.

## Run Order and Milestones

| Milestone | Goal | Runs | Decision Gate | Cost | Risk |
|---|---|---|---|---|---|
| M0 | Pull + contamination gate | B0 | STOP if contamination signature found | 1 Duo push + chunked pull + hours of analysis | Pull size unknown until run (known-tractable pattern, cf. `PADDOCK_LOAD_HISTORIES`) |
| M1 | Anchor result + full diagnostic suite | B1 | Report regardless of sign | 2-3 analyst-days (all data already local except B0's pull) | Median 2% cover dose range may limit interaction resolution even with paddock FE |

**Must-run**: M0, M1. Everything else is deferred (see Paper Storyline).

## Compute and Data Budget
- No GPU. CPU-bound PPML/econometric estimation on gadi.
- One new Duo-gated Snowflake pull (CIBO TSDM); SILO and `PADDOCK_LOAD_HISTORIES` already local
  and trusted.
- Estimated total: 3-4 analyst-days, down from the original plan's implicit 7-9 days across a
  5-block, two-claim scope.
- Biggest bottleneck: CIBO pull's post-filter size, unknown until run.

## Risks and Mitigations
- **Risk**: the numeric thresholds here (80% valid-pixel cutoff, SPEI ≤ −1.0) are this plan's own
  proposed defaults. **Mitigation**: stated explicitly, pre-declared before any model is fit —
  flagged for the user's review, not hard-coded as unchangeable.
- **Risk**: median cover dose range (2%, confirmed directly against the archived analysis table
  during the refine pass) may limit the interaction's resolution. **Mitigation**: report CIs
  honestly; a wide, uninformative CI is a different and more honest finding than a falsely precise
  null.
- **Risk**: no external validation anchor exists for the proprietary CIBO TSDM product (flagged in
  `FINAL_PROPOSAL.md`'s Open Weaknesses as near-disqualifying at a strong remote-sensing venue).
  **Mitigation**: not resolved in this plan — accepted as a stated limitation for now; revisit if
  a paper-grade write-up is pursued.
- **Risk**: any future work on the deferred richer-covariate ideas (linear/blocky, wind-sheltered
  fraction) needs a national 10m category raster whose current path is **explicitly unconfirmed**
  — the user has identified a candidate (`/scratch/xe2/cb8590/barra_trees_s4_ag_noxy_df_4326_2025/indices/`)
  but has asked not to proceed without their sign-off, since it is under active concurrent
  development in a separate project. **Mitigation**: not on this plan's critical path (C1 needs no
  richer covariate) — confirm only if/when a deferred idea is picked up.

## Final Checklist
- [x] Main paper table covered (B0-B1)
- [x] Contribution is singular, not sprawled (one claim, down from two)
- [x] Simplicity defended (Tobit removed, C2 cut entirely, not deferred as a sub-block)
- [x] Frontier contribution explicitly not claimed
- [x] Nice-to-have/deferred work clearly separated from must-run (M0-M1)
