# Refinement Report — Livestock-Deaths Idea 2 (Three-Pipeline Triangulation)

**Problem**: This project independently found the same "wrong-signed cover" pattern three separate
ways (Stage 1 mortality cross-section, B6 chill×cover case-crossover, Biomass BARE-band
contamination) — is there one shared confound, or three unrelated artefacts?
**Initial Approach**: Idea 2 from `output/IDEA_REPORT_LIVESTOCK_DEATHS.md`, as corrected by
`output/IDEA_REVIEW_REPORT_LIVESTOCK_DEATHS_IDEA2.md` (verdict REVISE on the original 4-axis idea;
narrowed to 3 axes, B6 demoted to a footnote).
**Input Source**: `IDEA_REPORT_LIVESTOCK_DEATHS.md` + the dedicated Idea 2 idea-review (both read
in full; Steps 1.1/1.2 of this skill skipped per its own rule, since both documents already fully
worked out the technical gap).
**Date**: 2026-09-07
**Rounds**: 1 / 5 (capped — see note below)
**Final Score**: 7.0/10 (Round 1)
**Final Verdict**: REVISE (all CRITICAL/IMPORTANT items addressed in the revision; not re-scored)

## Note on process deviations from the skill's default

1. **No Codex MCP configured** in this environment (confirmed via `ToolSearch`, consistent with
   both `IDEA_REVIEW_REPORT_LIVESTOCK_DEATHS.md` and `IDEA_REVIEW_REPORT_LIVESTOCK_DEATHS_IDEA2.md`).
   Used the skill's own documented fallback: an independent Claude subagent as reviewer, with
   explicit instructions to verify every load-bearing claim against actual files rather than trust
   the proposal's framing — the same standard this project's idea-review passes have used.
2. **Capped at 1 round**, not iterated to score ≥9/READY. This matches the exact precedent already
   set by this project's own biomass `refine-research` pass (`output/refine-logs/REFINE_STATE.json`:
   *"Capped at 1 round (no Codex MCP; subagent reviewer used). Revision addresses all
   CRITICAL/IMPORTANT items but was not re-scored."*) — reused here rather than re-litigated, given
   the modest scope of this analysis (a diagnostic triangulation, not a paper-scale method).
3. **Output redirected to `output/refine-logs-livestock-deaths/`**, not the skill's default
   `output/refine-logs/`. That directory already holds the biomass investigation's own completed
   refinement history (`FINAL_PROPOSAL.md`, referenced as "Upstream" by `output/EXPERIMENT_PLAN.md`).
   The skill's checkpoint-recovery rule treats a `status: "completed"` state file as "fresh start"
   and would have overwritten those files for an unrelated topic — avoided by using a topic-scoped
   directory instead. This deviation is intentional and should be preserved by any future run of
   this skill in this project: always check `output/refine-logs/REFINE_STATE.json`'s topic before
   reusing the default directory.

## Problem Anchor

- **Bottom-line problem**: is the shared "wrong-signed cover" pattern across Stage 1, B6, and
  Biomass one confound or three?
- **Must-solve bottleneck**: no cross-pipeline test has ever been run.
- **Non-goals**: identifying the confound's exact identity; re-litigating any pipeline's own gate;
  treating B6 as a primary quantitative axis.
- **Constraints**: zero new Snowflake/Duo pull; small additive code changes only; no GPU.
- **Success condition**: a defensible 3-axis per-paddock correlation test, with either a positive
  or a clean negative result counted as success.

## Output Files

- Final proposal: `output/refine-logs-livestock-deaths/FINAL_PROPOSAL.md`
- Score history: `output/refine-logs-livestock-deaths/SCORE_HISTORY.md`
- Round 0: `output/refine-logs-livestock-deaths/ROUND_0_INITIAL_PROPOSAL.md`
- Round 1 review: `output/refine-logs-livestock-deaths/ROUND_1_REVIEW.md`
- Round 1 refinement: `output/refine-logs-livestock-deaths/ROUND_1_REFINEMENT.md`

## Score Evolution

| Round | Problem Fidelity | Method Specificity | Contribution Quality | Frontier Leverage | Feasibility | Validation Focus | Venue Readiness | Overall | Verdict |
|-------|------------------|--------------------|----------------------|-------------------|-------------|------------------|-----------------|---------|---------|
| 1     | 9                 | 6                  | 8                     | 9                  | 4           | 6                 | 5               | 7.0     | REVISE  |

## Round-by-Round Resolution Log

| Round | Main Reviewer Concerns | What This Round Fixed | Solved? | Remaining Risk |
|-------|-------------------------|------------------------|---------|----------------|
| 1 | (1) `run_mortality_models.py`'s hardcoded data path no longer exists (repo restructured for Biomass); (2) terrain file's ID column is uppercase hex, silently joins to 0 rows; (3) death-disagreement axis is 70.5% exactly zero, unweighted Pearson/Spearman ill-specified; (4) proposal called usable N "unknown" when it was directly computable; (5) infra-distance covariate covers only 33.5% of paddocks, not disclosed; (6) `.resid()` needs index-alignment care, `.fixef()` is a cleaner alternative | (1) Added explicit archive-path read step as a stated setup cost; (2) added explicit `.str.lower()` normalization + post-join row-count assertion; (3) committed to `deaths_head`-weighted Spearman as primary, unweighted Pearson as robustness, plus a `deaths_head≥5` sensitivity cut; (4) stated the actual numbers (N=2,338 primary, N≈1,883 secondary) as resolved facts; (5) built an explicit two-tier remoteness composite (terrain full-cohort / terrain+infra restricted); (6) switched the Biomass axis to `.fixef()`, eliminating the month-aggregation ambiguity entirely | Yes — all 3 CRITICAL and all 3 IMPORTANT items addressed, one (6) turned into a net simplification | Not independently re-scored; the statistical-treatment choice (weighted Spearman) is defensible but should be treated as fixed once results are seen, not silently re-litigated downstream |

## Overall Evolution

- The method became fully concrete: every file path, join key, and statistical test is now named,
  including two silent-failure landmines (a broken data path, a case-mismatched join key) the
  original proposal did not know about until independently verified against the actual files.
- The dominant contribution stayed focused throughout — a single 3-axis correlation test, B6 kept
  to a footnote — no scope creep was introduced by the revision.
- Unnecessary complexity was actively *removed*, not just avoided: switching the Biomass axis from
  `.resid()` to `.fixef()` deleted an entire planned robustness ablation (month-aggregation choice)
  that is no longer needed.
- No frontier-ML modernization was applicable or attempted, confirmed correct by review.
- No drift occurred at any point — every correction was additive/corrective to the same anchored
  question.

## Final Status

- **Anchor status**: preserved (reviewer-confirmed, no drift).
- **Focus status**: tight — single claim, three axes, B6 explicitly a footnote.
- **Modernity status**: appropriately conservative — no ML primitive forced in; confirmed correct.
- **Strongest parts of final method**: the join-key space is genuinely already shared across all
  three pipelines (no reconciliation cost); N is confirmed adequate (2,338/1,883) rather than an
  open risk; the Biomass-axis simplification (`.fixef()` over `.resid()`) is a genuine
  improvement surfaced by review, not just a bug fix.
- **Remaining weaknesses**: not independently re-scored after Round 1's fixes; the archive-data-
  path setup step is real, if small, new work Round 0 did not budget for; "materially more shared
  variance" in the POSITIVE success criterion is a qualitative call, not a pre-piloted threshold.

## Method Evolution Highlights

1. Discovering and fixing two silent-failure landmines (broken data path; case-mismatched join
   key) that would have produced either a crash or a silently-wrong (all-null) result if run as
   Round 0 literally described it.
2. Resolving the proposal's own stated "biggest open risk" (usable N) from "unknown" to two
   concrete, adequate numbers, computed directly from files already on disk.
3. A genuine design simplification (Biomass axis: FE level over residual) that removes a planned
   ablation entirely rather than just patching around it.

## Pushback / Drift Log

| Round | Reviewer Said | Author Response | Outcome |
|-------|---------------|-----------------|---------|
| 1 | None of the reviewer's findings were disputed — every CRITICAL/IMPORTANT item was file-verified with concrete evidence (row counts, exact file paths, measured distributions), leaving no basis for pushback | Accepted all fixes; adopted the reviewer's own suggested `.fixef()` simplification beyond what was strictly required | All accepted |

## Remaining Weaknesses

- Not independently re-scored to confirm the fixes actually clear the ≥9/READY bar — a legitimate
  next step if this analysis is judged high-stakes enough to warrant it, but not done here given
  scope (see Note 2 above).
- The weighted-Spearman statistical treatment, while reviewer-endorsed, is still a judgment call
  for a distribution this unusual (70.5% mass at zero); a more formal treatment (e.g. a
  zero-inflated or two-part model for the disagreement-rate axis specifically) was considered out
  of scope for a diagnostic triangulation of this size.

## Raw Reviewer Response

<details>
<summary>Round 1 Review (full)</summary>

See `output/refine-logs-livestock-deaths/ROUND_1_REVIEW.md` for the complete, file-verified review
(scores, drift check, feasibility findings with exact file paths and measured row counts,
statistical-soundness analysis, and ranked actionable fixes).

</details>

## Next Steps

- **Recommended**: proceed to `experiment-design` using `FINAL_PROPOSAL.md`'s Experiment Design
  Handoff section, which is fully populated and self-contained.
- If a second review round is wanted before that (e.g. to confirm the ≥9/READY bar or to get a
  second opinion on the disagreement-rate statistical treatment), that can be run as an additional
  round against this same `FINAL_PROPOSAL.md` before handoff.
