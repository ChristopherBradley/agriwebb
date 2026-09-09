# Research Proposal: One Shared Confound or Three? Triangulating This Project's Gated "Wrong-Signed Cover" Findings

**Status**: REVISE-addressed after 1 round (capped at 1 round — no Codex MCP configured, subagent
reviewer used, matching this project's own established precedent for the biomass work's
`refine-research` pass; not independently re-scored to confirm ≥9/10, given the modest scope of
this analysis).
**Final Score**: 7.0/10 (Round 1, subagent review) — CRITICAL/IMPORTANT items addressed in the
revision above; not re-scored.
**Anchor Preserved**: yes (reviewer-confirmed, no drift).

> **Track**: B (Spatial / GIScience / observational statistics), same as the biomass work. No
> deep-learning/foundation-model primitive is used anywhere — confirmed appropriate by review
> (Frontier Leverage 9/10).
>
> **Output location note**: saved under `output/refine-logs-livestock-deaths/` rather than the
> project-standard `output/refine-logs/`, to avoid overwriting the biomass investigation's
> completed refinement history that already lives there (referenced as "Upstream" by
> `output/EXPERIMENT_PLAN.md`).

## Problem Anchor

- **Bottom-line problem**: this project has independently found the same "wrong-signed cover"
  pattern three separate ways — Stage 1's cross-sectional cover-mortality regression, B6's
  chill×cover case-crossover, and the pasture-biomass work's BARE-band contamination signature.
  Is there one shared confound (e.g. a latent "poorly-monitored / remote / heavily-treed paddock"
  type that cover proxies for), or are these three unrelated artefacts?
- **Must-solve bottleneck**: no prior analysis has tested for shared structure *across* these
  three independently-diagnosed, independently-gated pipelines.
- **Non-goals**: identifying the confound's exact causal identity; re-litigating any pipeline's own
  gate decision; treating B6 as a primary quantitative input (per idea-review, it is a naive
  per-paddock "contribution to `chill×cover`" that is mechanically confounded with the paddock's
  own cover value — near-tautological if used as a co-equal axis).
- **Constraints**: zero new Snowflake/Duo session; small additive/corrective code changes to
  already-run scripts only; no GPU; PBS batch per project convention (compute itself is trivial).
- **Success condition**: a defensible per-paddock join of three genuinely comparable measures,
  tested for correlation beyond what cover alone predicts. Either a positive result (shared
  structure) or a clean negative (no shared structure beyond cover) counts as success; an
  ambiguous/underpowered result does not.

## Method Thesis

- **One-sentence thesis**: a per-paddock join-and-correlate analysis of three already-derivable
  "artefact strength" measures — Stage 1's GLM deviance residual, Biomass's BARE-band paddock
  fixed effect, and the death-attribution cross-source disagreement rate — on the shared
  `ENCRYPTED_PADDOCK_ID` space (verified ~99% overlap across pipelines, N=2,338 for the primary
  3-way join) is sufficient to distinguish "one shared confound" from "three independent
  artefacts." No new model, no new data collection.
- **Dominant contribution**: the first cross-pipeline triangulation test in this project's history.
- **Optional supporting contribution**: none.
- **Explicit non-contributions**: not a new causal-identification method; not a resolution of the
  confound's specific identity.
- **Why this is the smallest adequate intervention**: all three underlying models already exist
  and already compute (but discard) the needed per-paddock quantities; the only new work is two
  small extraction-and-save additions, one data-path fix, and one join/correlate script.

## Proposed Method

### Complexity Budget

- **Frozen, inputs already live**: `run_b04_contamination_battery.py`'s BARE-band `fepois` fit;
  `build_paddock_deaths.py`'s per-paddock disagreement output.
- **Frozen spec, corrected read path**: `run_mortality_models.py`'s R019 GLM fit — same
  model, but must read `analysis_table.parquet`/`features.gpkg` from
  `output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/` (the live
  `output/experiment/data/` was repurposed for the Biomass work and no longer holds these files).
  This is a stated, one-line-scale setup step, not a hidden assumption.
- **New**: (a) save `run_mortality_models.py`'s R019 `mres.resid_deviance` + `PADDOCK_ID` instead
  of discarding it after Moran's I; (b) save `run_b04_contamination_battery.py`'s BARE-band
  `pyfixest.fixef()` (paddock-level fixed effect, one value per paddock, no aggregation ambiguity)
  keyed by `ENCRYPTED_PADDOCK_ID`; (c) one join-and-correlate script with explicit ID
  case-normalization, `deaths_head`-weighted Spearman-primary correlation, and a two-tier
  remoteness composite (terrain full-cohort; terrain+infrastructure-distance on a smaller subset).
- **Intentionally excluded**: any new model class; B6 as a primary axis; any new Snowflake pull;
  confound-identity adjudication; the Biomass month-aggregation robustness pair (made moot by
  using `.fixef()` instead of `.resid()` — a net simplification found during review).

### System Overview

```
[R019 GLM fit,                    [BARE-band fepois fit,                 [build_paddock_deaths.py,
 read path -> archive data]        inputs already live]                   unmodified]
   |  save resid_deviance             |  save .fixef() per paddock            |  deaths_head_disagree,
   |  + PADDOCK_ID                    |  keyed by ENCRYPTED_PADDOCK_ID        |  deaths_head, ID
   v                                  v                                       v
 stage1_paddock_residual.csv     biomass_bare_paddock_fixef.csv        deaths_per_paddock_*.csv
   +----------------+-----------------+------------------+--------------------+
                     v
   JOIN on ENCRYPTED_PADDOCK_ID.str.lower() (terrain file is uppercase — normalize
   explicitly; assert non-trivial post-join row count)
                     v
   Primary join N = 2,338 (Stage1 ∩ Biomass-BARE ∩ Death≥1)
   + cover_pp10 (full cohort) + terrain remoteness proxy (N=2,338)
   + terrain+infra-distance composite (secondary tier, N≈1,883)
                     v
   Claim C1: deaths_head-weighted Spearman (primary) + unweighted Pearson (robustness),
   raw -> cover-partial -> terrain-remoteness-partial -> terrain+infra-partial (secondary tier)
   -> deaths_head≥5 sensitivity cut -> B6 footnote (reported separately, never primary)
                     v
        paddock_artefact_triangulation.csv / .json + write-up
```

### Core Mechanism

- **Input**: three per-paddock scalars (Stage 1 GLM residual; Biomass BARE-band paddock fixed
  effect; death-disagreement rate) + `cover_pp10` + a two-tier remoteness composite, joined on
  `ENCRYPTED_PADDOCK_ID`.
- **"Architecture"**: none in the ML sense — a statistical join plus a pre-registered
  correlation/partial-correlation test order (Claim C1).
- **Why this is the main novelty**: none of the three residual-shaped quantities is novel on its
  own; asking whether they co-vary across pipelines beyond what cover alone explains is the new
  question.

### Modern Primitive Usage

None. Confirmed correct by review (this is a small tabular join/correlate problem on already-
fitted classical models; no LLM/VLM/diffusion/RL primitive would add leverage).

### Integration Point

Standalone cross-pipeline analysis step, consuming three existing pipelines' outputs; does not
modify or re-run any of them beyond the corrected read path (Stage 1) and the two extraction
additions.

### Training Recipe (Analysis Recipe — no model is trained)

1. Point at `analysis_table.parquet`/`features.gpkg` in the archive location; re-run
   `run_mortality_models.py`'s R019 fit exactly as published; **mandatory correctness check** —
   confirm the recovered aggregate coefficient matches the already-published value before trusting
   the newly-saved residual array; save `mres.resid_deviance` + `PADDOCK_ID`/`ENCRYPTED_PADDOCK_ID`.
2. Re-run `run_b04_contamination_battery.py`'s BARE-band fit (inputs already live); same
   correctness check; call `.fixef()` (not `.resid()`) and save the paddock-level fixed effect,
   naturally keyed by `ENCRYPTED_PADDOCK_ID` (no row-alignment risk, unlike `.resid()`).
3. Read the current `deaths_per_paddock_*_SENSITIVE.csv`; compute
   `deaths_head_disagree / deaths_head` on the ≥1-death subset; retain `deaths_head` as the
   weighting variable.
4. Assemble `cover_pp10` (full cohort); terrain remoteness proxy
   (`beta_paddock_terrain_2026-08-26.csv`, IDs explicitly lower-cased — a naive uppercase join
   silently returns 0 rows); infra-distance (`infrastructure_distance.csv`, 33.5% coverage,
   secondary tier only).
5. Join on `ENCRYPTED_PADDOCK_ID` (lower-cased); assert non-trivial post-join row counts; run the
   Claim C1 test order (weighted-Spearman primary, unweighted-Pearson robustness, `deaths_head≥5`
   sensitivity cut).

### Failure Modes and Diagnostics

| Failure mode | Detection | Fallback |
|---|---|---|
| Re-fit doesn't reproduce the published aggregate coefficient | Mandatory correctness check | Debug the extraction edit / archive-copy fidelity before proceeding to the join |
| Join silently returns far fewer rows than expected (case mismatch, etc.) | Explicit post-join row-count assertion | Fix the join key normalization before interpreting any result |
| Usable joined N too small to be informative | N is now known (2,338 primary / 1,883 secondary) — not expected, but re-check if inputs change | Report as data-limited rather than force an interpretation |

### Novelty and Elegance Argument

- **Closest prior work**: general satellite-data-pitfalls literature (Jain 2020; Wuepper et al.
  2025) establishes the problem *class*; neither tests whether independently-run pipelines on the
  same spatial cohort share a confound signature.
- **Why this stays focused**: three axes, one join, one pre-registered test order, no new model —
  the smallest design that can distinguish "shared confound" from "three unrelated artefacts."

## Claim-Driven Validation

### Claim C1 (ANCHOR): The three per-paddock artefact-strength measures share variance beyond what `cover_pp10` predicts, and that shared variance is better explained by a remoteness/monitoring-quality composite than by cover.

- **Anti-claim to rule out**: the three measures are mutually uncorrelated once cover is
  partialled out (each independently depends on cover in its own pipeline; no shared confound
  distinct from cover exists).
- **Dataset / split / task**: primary join N = **2,338** (Stage1 `in_analysis` ∩ Biomass BARE
  panel ∩ Death≥1); secondary remoteness-composite tier N ≈ **1,883**. Diagnostic
  correlation/partial-correlation analysis, not a predictive model — no train/test split.
- **Baseline family + isolating ablations**: raw Spearman (deaths_head-weighted, primary) +
  unweighted Pearson (robustness) → cover-partial → terrain-remoteness-partial (N=2,338) →
  terrain+infra-remoteness-partial (N≈1,883) → `deaths_head≥5` sensitivity cut → B6 footnote
  (reported separately, never primary).
- **Decisive metric**: the weighted, cover-partialled Spearman correlation among the three axes,
  with paddock-level bootstrap CIs; the same statistic under the remoteness composite instead of
  cover, at both coverage tiers.
- **Success criterion**: POSITIVE = cover-partialled correlations remain significant
  (pre-registered α=0.05) for ≥2 of 3 pairwise comparisons, AND the remoteness composite explains
  materially more shared variance than cover alone. NEGATIVE = not significant, or significant but
  not better explained by remoteness than by cover.
- **Failure interpretation**: a clean null is a real, reportable answer; an underpowered result is
  not expected (N is confirmed adequate) but if it occurs must be reported as data-limited, not as
  a null.
- **Seeds / variance protocol**: paddock-level bootstrap CIs (not applicable in the stochastic-
  training sense — this is observational data).
- **Compute envelope**: minutes; two cheap re-fits + one small join/correlate script on ≤2,921 rows.

### Simplicity / Deletion Check

- **Overbuilt variant ruled out**: the original 4-axis Idea 2 (including B6 as a co-equal input).
- **Comparison setup**: 3-axis primary result is the main finding; B6's raw correlation with the
  other axes and with cover is reported as a separately-caveated footnote, explicitly noting its
  near-tautological confound with cover.
- No formal pass/fail bar for the footnote — reported for transparency, not tested as a claim.

### Frontier Necessity Check

Not applicable — confirmed by review (Frontier Leverage 9/10, correctly no ML primitive used).

## Experiment Design Handoff

- **Anchor claim ID**: C1 (single-claim design).
- **Must-prove claims (ordered)**: C1 only.
- **Must-run ablations**: raw + weighted Spearman; cover-partial; terrain-remoteness-partial
  (N=2,338); terrain+infra-remoteness-partial (N≈1,883, secondary tier); `deaths_head≥5`
  sensitivity cut; B6 footnote (reported, not primary).
- **Critical datasets / splits / metrics**: `analysis_table.parquet`/`features.gpkg` (archive
  path — corrected read location, see Complexity Budget); `cibo_tsdm_v3_beta.parquet` +
  `run_b04_contamination_battery.py`'s existing fit (live, no path fix needed);
  `deaths_per_paddock_*_SENSITIVE.csv`; `beta_paddock_terrain_2026-08-26.csv` (ID case must be
  lower-cased before joining); `infrastructure_distance.csv` (33.5% coverage, secondary tier only).
  Metric: weighted/unweighted Spearman/Pearson partial correlations + bootstrap CIs.
- **Strongest baseline family**: raw unconditioned pairwise correlation.
- **Central frontier primitive**: none.
- **Highest-risk assumptions**: N-adequacy is resolved (2,338 / 1,883, both workable). The
  remaining live assumption is that `deaths_head`-weighted, Spearman-primary is the right
  statistical treatment for the disagreement axis's zero/one-inflated distribution — defensible
  and reviewer-endorsed, but should be treated as a stated, fixed design choice downstream, not
  silently varied.
- **Hard constraints**: zero new Snowflake/Duo session; PBS batch; no GPU; no user-stated deadline.
- **Must-run vs. nice-to-have**: must-run = primary join, cover-partial, terrain-remoteness-
  partial, both correctness checks, case-normalization + row-count assertion. Nice-to-have =
  infra-distance secondary tier, `deaths_head≥5` cut, B6 footnote.
- **Known evaluation pitfalls to avoid**: reporting unweighted/Pearson as primary given the
  documented 70.5%-zero mass point; silent case-mismatch joins; leaving the archive-data copy
  inside the live `output/experiment/data/` directory after this analysis (keep it scoped/separate
  to avoid recreating the exact directory-reuse confusion that caused the original data-path gap).

## Compute & Timeline Estimate

- **Estimated compute**: minutes — two cheap model re-fits (seconds-to-low-minutes each, per the
  original scripts' own logs) + one small join/correlate script on ≤2,921 rows. No GPU. PBS batch
  per project convention, well under typical walltime budgets.
- **Data / annotation cost**: zero.
- **Timeline**: single-session-scale implementation (two small script edits, one data-path fix,
  one new analysis script).
- **Biggest bottleneck**: none compute-wise; the only real open question is whether the review's
  endorsed statistical treatment (weighted Spearman) is judged sufficient once results are seen, or
  whether a more formal weighted-regression/meta-analytic treatment of the three axes is warranted
  — a decision best made by `experiment-design` once the actual joined data is in hand.

## Open Weaknesses

- Not independently re-scored after Round 1's revisions (capped at 1 round, matching this
  project's established precedent without Codex MCP) — the CRITICAL/IMPORTANT fixes are addressed
  as designed, but a second review round could still surface further gaps, particularly around the
  exact statistical formalization of "shared variance" (the proposal uses pairwise partial
  correlations plus a qualitative PCA-style check; a more formal common-factor/SEM approach was
  considered out of scope for a diagnostic triangulation of this size but is a legitimate
  alternative `experiment-design` could consider).
- The archive-data-path fix (Change 1) is a real, if small, piece of new work that Round 0's
  proposal did not budget for — flagged explicitly here so `experiment-design`/`deploy-experiment`
  do not discover it mid-run.
- Whether "materially more" shared variance explained by remoteness than by cover (the POSITIVE
  success criterion) is judged qualitatively, not against a pre-piloted effect-size threshold —
  appropriate for an exploratory diagnostic but should be stated as an interpretive call at
  write-up time, not treated as a hard statistical bar.
