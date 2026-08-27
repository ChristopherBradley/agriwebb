# Refinement Report

**Problem**: Turn `EXPERIMENT_PLAN.md`'s pasture-biomass investigation into an elegant,
problem-anchored method before `deploy-experiment` commits real Duo-gated pulls and raster-
processing effort — run retroactively (after `experiment-design`, not before it) at the user's
explicit request to use judgment on whether it would lower risk.
**Initial Approach**: bundle two claims — does cover affect biomass (C1), and does a richer
cover covariate explain the archived investigation's mortality puzzle (C2) — across a 5-block plan.
**Input Source**: `IDEA_REPORT.md` + `LIT_REVIEW_REPORT.md` + `EXPERIMENT_PLAN.md` (all three
existed; Steps 1.1/1.2 of the skill's own workflow were skipped accordingly).
**Date**: 2026-08-27
**Rounds**: 1 / 5 (capped — see Process Adaptation)
**Final Score**: 6.25/10 (Round 0, not re-scored after revision)
**Final Verdict**: REVISE-addressed, not independently confirmed READY

## Process Adaptation
Two adaptations from the skill's default protocol, both driven by this environment and this
session's constraints:
1. **No Codex MCP configured** — the "GPT-5.4 review" step (Phase 2) was run as a general-purpose
   subagent instead, instructed to play the same adversarial reviewer role at equivalent rigor.
2. **Capped at 1 review + 1 revision**, not the full loop-to-≥9 protocol. The single review round
   was unusually decisive — it identified a load-bearing factual correction (see below) plus a
   small, well-specified set of CRITICAL/IMPORTANT fixes, all addressed in the Round 1 revision.
   Given this session's time/token budget and that the fixes were clear rather than contested,
   further rounds were judged lower-value than handing the corrected proposal back to
   `experiment-design` for a re-plan. The revision has **not** been independently re-scored.

## Problem Anchor
- **Bottom-line problem** (corrected in Round 1): does paddock-level tree cover change satellite
  pasture biomass — tested on its own merits, not as a vehicle for resolving the archived
  mortality investigation.
- **Why it was corrected**: Round 0's anchor described the archived investigation as ending in "a
  real, unexplained puzzle." The reviewer read the archived investigation's own `EXPERIMENT_RESULT.md`
  directly and found that is incomplete: Stage 1's negative control **fired** — cover predicted
  mortality just as strongly (RR 1.236, CI 1.122–1.362, p=1.8×10⁻⁵) in confined settings where
  shelter is physically impossible — and residual spatial autocorrelation survived property FE
  (Moran's *I* = 0.182, p=0.001). The archive's own anti-claim table records
  **"ANTI-CLAIM SUPPORTED — the association is confounded."** This had been dropped from this
  session's own framing across `LIT_REVIEW_REPORT.md`, `IDEA_REPORT.md`, and `EXPERIMENT_PLAN.md`
  — all three carried the simplified "unexplained puzzle" framing; see Corrections Propagated
  below for what was fixed.

## Output Files
- Initial proposal: `output/refine-logs/ROUND_0_INITIAL_PROPOSAL.md`
- Review: full text captured in this report's Raw Reviewer Response section below (subagent output,
  not saved as a separate file — no `threadId`/Codex thread to persist since no MCP was used)
- Revision: `output/refine-logs/ROUND_1_REFINEMENT.md`
- Final proposal: `output/refine-logs/FINAL_PROPOSAL.md`

## Score Evolution

| Round | Problem Fidelity | Method Specificity | Contribution Quality | Frontier Leverage | Feasibility | Validation Focus | Venue Readiness | Overall | Verdict |
|-------|------------------|--------------------|-----------------------|--------------------|--------------|-------------------|-------------------|---------|---------|
| 1     | 5                | 5                  | 6                     | 9                  | 8            | 6                 | 6                 | 6.25    | REVISE  |

(No Round 2 score — process capped after one round; see Process Adaptation.)

## Round-by-Round Resolution Log

| Round | Main Reviewer Concerns | What This Round Simplified / Modernized | Solved? | Remaining Risk |
|-------|-------------------------|------------------------------------------|---------|----------------|
| 1 | (1) Anchor omits the archived investigation's fired negative control and Moran's I. (2) Estimator undecided (OLS vs. Tobit — Tobit inconsistent under FE); offset/link language conflated with PPML's actual use case; time FE/clustering unspecified; SPEI-1 too short for a slow-accumulating variable. (3) C1/C2 bundling is rhetorical not structural; C2 cannot deliver what it promises given (1). (4) Missing a biomass-side negative control and spatial-autocorrelation gate — the archive's own most valuable methods were absorbed as results, not as method. (5) Static wind-sheltered-fraction cut was defensible; *seasonal* wind-sheltered fraction was wrongly lumped in and is actually the strongest deferred idea. | Rewrote the Problem Anchor with the negative-control/Moran's I facts; pre-committed to PPML+FE+month-FE+cluster-robust-with-wild-bootstrap as the single estimator, SPEI-3/6 primary, Tobit deleted; cut C2 (mortality re-fit) entirely, re-scoped as a possible separately-labelled Stage 6 of the archive, not this proposal's claim; added a biomass negative control and residual Moran's I gate as must-run checks; recorded seasonal wind-sheltered fraction as the prioritized first follow-on. | Yes, all CRITICAL/IMPORTANT items addressed | Two Open Weaknesses remain unresolved by design (see FINAL_PROPOSAL.md): no external validation anchor for the proprietary TSDM product; no sample-representativeness check of the beta cohort. Both flagged, neither blocking. |

## Overall Evolution
- The method became genuinely more concrete: six previously-undecided estimator choices (OLS vs.
  Tobit, offset/link handling, time FE, clustering level, SPEI horizon, quality-filter threshold)
  are now pre-committed, single choices.
- The dominant contribution became sharper by subtraction: one outcome (TSDM), one claim (C1), one
  identification strategy (paddock-FE drought interaction) — down from two claims, two datasets,
  two units of analysis.
- Modernity stayed intentionally conservative (no ML/frontier primitive) but adopted the correct
  *econometric* modernization the reviewer named (PPML, wild cluster bootstrap) instead of settling
  for "no modernization needed" across the board.
- Drift was corrected, not avoided — Round 0 had already drifted (the anchor's factual basis was
  wrong); Round 1's fix is a correction, not a prevention.

## Final Status
- **Anchor status**: corrected (not originally preserved — see above).
- **Focus status**: tight — one claim, four supporting checks, no undecided estimator choices.
- **Modernity status**: intentionally conservative on ML, appropriately modern on econometric
  method (PPML, wild cluster bootstrap).
- **Strongest parts of final method**: the paddock-FE drought interaction as sole anchor (absorbs
  every time-invariant confounder in one line); the restored negative-control/spatial-gate
  discipline borrowed correctly from the archived investigation's actual contribution, not its
  conclusion.
- **Remaining weaknesses**: no TSDM external validation anchor; no cohort-representativeness
  check; the archived mortality puzzle remains genuinely open (this proposal does not and cannot
  close it).

## Final Proposal Snapshot
- One claim (C1): does tree cover change satellite pasture biomass, tested via a paddock-FE
  drought×cover interaction.
- Estimator: PPML + FE + month FE, cluster-robust with wild bootstrap, single specification.
- Four required checks: contamination gate, permutation placebo, destocked-subsample, biomass
  negative control + residual Moran's I.
- Everything richer-covariate (linear/blocky, wind-sheltered, height-scaled, Sentinel-2) and the
  archived-mortality re-fit: explicitly deferred, not part of this claim.
- Canonical version: `output/refine-logs/FINAL_PROPOSAL.md`.

## Method Evolution Highlights
1. **Correcting the anchor** — the single most consequential change; without it, the whole
   investigation risked building toward a claim ("closes the puzzle") the archived data cannot
   support.
2. **PPML + FE as the pre-committed estimator**, replacing an undecided OLS/Tobit menu and a
   mis-filed offset/link choice.
3. **Cutting C2 entirely** rather than deferring it quietly — makes the scope cut explicit and
   default, per the reviewer's Q2 analysis that the C1/C2 coupling was rhetorical, not structural.

## Pushback / Drift Log

| Round | Reviewer Said | Author Response | Outcome |
|-------|---------------|-------------------|---------|
| 1 | Keep linear/blocky on the biomass outcome only (drop the mortality re-fit, but keep the richer covariate on C1) | Rejected for this round — linear/blocky's own land-quality confounding (explicitly named by the reviewer as its weakness) doesn't disappear just because the outcome changes, and it depends on an unconfirmed, actively-changing raster path not needed for the narrower C1-only scope | Deferred, not adopted |
| 1 | Restore a small pre-declared specification-curve grid (8-12 cells) as a forking-paths defense | Accepted in spirit but narrowed — since C2 (the re-analysis this defense was protecting against) is cut entirely, the sharpest form of the concern no longer applies; the quality-filter and SPEI thresholds are pre-declared instead of swept | Adopted, narrowed |

## Remaining Weaknesses
See `FINAL_PROPOSAL.md`'s Open Weaknesses section (TSDM external validation, cohort
representativeness, the still-open mortality puzzle, seasonal-wind-fraction follow-on, and the
unconfirmed richer-covariate raster path).

## Raw Reviewer Response

<details>
<summary>Round 1 Review (subagent, no Codex MCP)</summary>

Overall score 6.25/10, verdict REVISE. Full findings: (1) Problem Fidelity 5/10 — anchor omits the
archived investigation's fired negative control (confined-stock RR 1.236 vs. grazing RR 1.190) and
residual Moran's I=0.182 (p=0.001) after FE; the archive's own anti-claim table already states
"ANTI-CLAIM SUPPORTED — the association is confounded." (2) Method Specificity 5/10 — undecided
estimator (OLS vs. Tobit, Tobit inconsistent under FE), unspecified time FE and clustering level
for the panel, SPEI-1 too short a horizon for pasture drought response, no numeric contamination-
gate pass/fail rule. (3) Contribution Quality 6/10 — C1/C2 bundling is rhetorical (different
outcome, dataset, unit of analysis, identification strategy), not structural; C2 cannot deliver
"closes the puzzle" given (1). (4) Frontier Leverage 9/10 — correct to use no ML/frontier
primitive; the honest modernization available is econometric (PPML, wild cluster bootstrap), not
ML. (5) Feasibility 8/10. (6) Validation Focus 6/10 — missing a biomass-side negative control and
a residual spatial-autocorrelation gate, the two most valuable methodological contributions of the
archived investigation. (7) Venue Readiness 6/10 — no external validation anchor for the
proprietary TSDM product; no sample-representativeness characterization of the early-adopter beta
cohort (Stage 5 already showed this cohort differs systematically). On the wind-sheltered-fraction
cut specifically: static sheltered-fraction is correctly cut (confounded with deliberate
management, no better identified than linear/blocky), but seasonal sheltered-fraction (wind
rotates on fixed geometry, differencing out deliberate placement) is the strongest natural-
experiment argument in the entire idea set and should be recorded as the priority follow-on rather
than lumped in with the correctly-cut static version. Verdict: REVISE, not RETHINK — C1 is sound,
well-anchored, and feasible; the fixes needed are specific and addressable, not a fundamental
reframing.

</details>

## Next Steps
- Hand `FINAL_PROPOSAL.md` back to `experiment-design` for a re-plan (single-claim, single-block
  scope, much smaller than the original `EXPERIMENT_PLAN.md`) — or, if the user prefers, treat this
  refinement as sufficient guidance to update `EXPERIMENT_PLAN.md` directly without a full
  experiment-design re-run, given how narrow the resulting scope is.
- Before touching any richer-covariate raster (deferred scope, not needed for C1): confirm with the
  user which of `/scratch/xe2/cb8590/gch_v2_ag_indices/` vs.
  `/scratch/xe2/cb8590/barra_trees_s4_ag_noxy_df_4326_2025/indices/` is current, per their explicit
  instruction not to proceed without sign-off (the latter is under active concurrent development).
- Separately: `LIT_REVIEW_REPORT.md` and `IDEA_REPORT.md` both carry the same "unexplained puzzle"
  simplification this refinement corrected — worth a light patch to each so future sessions don't
  re-inherit the incomplete framing.
