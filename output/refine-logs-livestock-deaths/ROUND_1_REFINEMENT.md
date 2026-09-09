# Round 1 Refinement

## Problem Anchor

[Copied verbatim from `ROUND_0_INITIAL_PROPOSAL.md`]

- **Bottom-line problem**: This project has independently tested "does tree cover shelter
  livestock / boost pasture productivity" three separate ways, on three separate outcomes, using
  three separate model classes — and gotten three separate but suspiciously similar failures: a
  wrong-signed (or contamination-flagged) cover effect that survives its own pipeline's negative
  control. No prior work in this project has tested whether these three failures share one root
  cause (a latent "poorly-monitored / remote / heavily-treed paddock" type that cover proxies for)
  or are three unrelated problems that happen to look alike.
- **Must-solve bottleneck**: Every prior diagnosis was done within its own pipeline, in isolation.
- **Non-goals**: identifying the exact confound's identity; re-litigating any pipeline's own gate
  decision; treating B6 as a primary quantitative axis.
- **Constraints**: zero new Snowflake/Duo session; small additive code changes only; no GPU.
- **Success condition**: a defensible per-paddock join of three comparable measures, tested for
  shared variance beyond cover, with either a positive or a clean negative counted as success.

## Anchor Check

- **Original bottleneck**: no cross-pipeline test of a shared confound has ever been run.
- **Does the revised method still solve it?** Yes — Round 1's fixes are entirely implementation
  (data paths, join-key case, statistical weighting), not changes to the hypothesis, the axes
  used, or the test logic. The reviewer's Drift Warning was explicitly NONE.
- **Reviewer suggestions rejected as drift**: none — every fix accepted was additive/corrective,
  not a reframing of the question.

## Simplicity Check

- **Dominant contribution after revision**: unchanged — the 3-axis cross-pipeline triangulation
  test, B6 as footnote only.
- **Components removed or merged**: the Biomass axis's "mean-across-months vs. most-extreme-month"
  aggregation ambiguity is **removed entirely** by switching from `pyfixest.resid()` (paddock-month
  grain, needs aggregation) to `pyfixest.fixef()` (one scalar per paddock natively — the paddock
  fixed effect itself, net of period effects). This is a net simplification, not an added
  component: one fewer researcher-degree-of-freedom, one fewer robustness pair to run and report.
- **Reviewer suggestions rejected as unnecessary complexity**: none. All three CRITICAL and all
  three IMPORTANT fixes were accepted as stated or with the FE-level simplification above, which
  the reviewer itself flagged as a legitimate, simpler alternative (Simplification Opportunities).
- **Why the remaining mechanism is still the smallest adequate route**: fixing broken paths and
  join keys and choosing a statistical treatment does not add machinery — it makes the originally-
  intended small design actually executable as described, and in one place (Biomass axis) makes it
  smaller.

## Changes Made

### 1. Data-dependency fix for the Stage 1 axis (CRITICAL #1)
- **Reviewer said**: `run_mortality_models.py` hardcodes `DATA = Path("output/experiment/data")`
  and reads `analysis_table.parquet` from there; that file (and `features.gpkg`, needed for the
  R035-R037 infra-distance covariate) now only exists under
  `output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/`, since the live
  `output/experiment/data/` was repurposed for the Biomass investigation. Running the script today
  as literally described throws `FileNotFoundError`.
- **Action**: added a third, explicitly-budgeted code/setup step: before running R019's extraction,
  either (a) copy `analysis_table.parquet` and `features.gpkg` from the archive path into a
  clearly-labelled read location this analysis uses directly (do **not** copy them back into the
  live `output/experiment/data/`, which is now the Biomass investigation's own working directory
  and copying archival files back into it would re-create exactly the kind of directory-reuse
  confusion that caused this gap), or (b) pass the archive path directly via a `--data-dir`-style
  override if one is easy to add, or by pointing a local copy of the script at the archive path
  explicitly. Either way this is now stated as a real, small, one-line-scale setup step in the
  Complexity Budget, not an unbudgeted assumption.
- **Reasoning**: the reviewer's evidence (file listing on both directories) is decisive and
  directly checkable; the fix does not touch the model spec itself, only where its input is read
  from.
- **Impact on core method**: none — R019's fit, spec, and output are unchanged; only the read path
  is corrected.

### 2. Join-key case normalization (CRITICAL #2)
- **Reviewer said**: `beta_paddock_terrain_2026-08-26.csv`'s `ENCRYPTED_PADDOCK_ID_HEX` is
  uppercase hex while every other pipeline's ID space is lowercase; a naive join returns 0 rows
  silently (verified), not an error.
- **Action**: added an explicit join-step instruction: `.str.lower()` the terrain file's ID column
  before any merge, with a **post-join row-count assertion** (fail loudly if the joined terrain
  block is unexpectedly all-null) as a standing safeguard against this exact silent-failure class
  recurring elsewhere in the pipeline.
- **Reasoning**: directly verified by the reviewer (0 rows without normalization, 6,790 with it) —
  not a judgment call.
- **Impact on core method**: none — corrects a join mechanic, not the design.

### 3. Disagreement-rate statistical treatment (CRITICAL #3)
- **Reviewer said**: the death-disagreement axis is 70.5% exactly 0.00 and 4.4% exactly 1.00 (a
  severe zero/one mass point, not a smooth [0,1] rate), and 33.6% of paddocks have `deaths_head`
  ≤2 — the proposal listed "Pearson/Spearman" without choosing one or addressing the weighting a
  natural `deaths_head`-based inverse-variance weight would fix.
- **Action**: **Spearman is now the stated primary correlation** for every pair involving the
  disagreement-rate axis (appropriate for a variable with a large tied mass at 0/1 — Pearson is
  now explicitly demoted to a secondary/robustness check, not primary, given the mass-point issue
  the reviewer measured). All three pairwise tests are additionally run **weighted by
  `deaths_head`** (already on the same file) as the primary reported version, with the unweighted
  version reported alongside as a stated robustness pair — mirroring how the Biomass aggregation
  question was already handled (report both, don't silently pick one). A sensitivity restriction
  to `deaths_head ≥ 5` (roughly the sample's own median-adjacent cut, chosen to keep N healthy
  per Finding 3 below while removing the noisiest single/double-death paddocks) is added as a
  named secondary check, not a silent filter.
- **Reasoning**: the reviewer's distributional evidence is concrete and file-verified; the fix
  (weighting + Spearman-primary + a stated sensitivity cut) is standard practice for exactly this
  kind of denominator-heteroskedastic rate variable and does not change what the test is asking.
- **Impact on core method**: none on the hypothesis; sharpens what "significant correlation" means
  so the α=0.05 criterion isn't an artefact of unweighted ties.

### 4. Report actual N instead of deferring it (IMPORTANT #4)
- **Reviewer said**: the proposal called usable N "genuinely unknown until measured" but this was
  directly computable from files already on disk; the reviewer computed it: primary 3-axis join
  N = 2,338 paddocks (Stage1 `in_analysis` ∩ Biomass BARE panel ∩ Death ≥1), both healthy.
- **Action**: the Highest-Risk-Assumptions and Claim C1 sections now state these numbers directly:
  **primary join N = 2,338**; remoteness-composite secondary test N ≈ **1,883** once restricted to
  non-null infrastructure-distance (see Change 5). The "N might be too small" failure mode is
  downgraded from a live open risk to a resolved fact (N is adequate) with the actual numbers
  cited, not deferred.
- **Reasoning**: no reason to defer a number that is already computable from existing files —
  doing so ourselves is strictly better evidence than asking the next reader to re-derive it.
- **Impact on core method**: none — this is documentation of a fact, not a design change.

### 5. Infrastructure-distance coverage limitation (IMPORTANT #5)
- **Reviewer said**: `infrastructure_distance.csv` covers only 3,115/9,283 paddocks (33.5%),
  restricted to Stage 1's `in_analysis` subset on properties with a mappable non-grazing/yard
  paddock — not a full-cohort covariate like `cover_pp10` or terrain.
- **Action**: the remoteness/monitoring composite is now explicitly two-tiered rather than one
  covariate: **(a) a terrain-only remoteness proxy** (slope/relief/HLI from
  `beta_paddock_terrain_2026-08-26.csv`, ~9,279/9,283 coverage) run on the full primary-join N=2,338
  as the main remoteness-partialling test; **(b) terrain + infrastructure-distance combined**, run
  as a secondary check restricted to the smaller N≈1,883 subset where both are available, reported
  separately and explicitly labelled as the smaller-N version rather than silently mixed into (a).
- **Reasoning**: this directly follows the reviewer's own posed choice ("(a) use terrain alone
  where infra-distance is missing, or (b) restrict to joint coverage") — both options are kept, at
  different tiers, rather than picking one and losing the other's information.
- **Impact on core method**: none on the hypothesis; makes explicit what was previously an
  implicit, incompletely-specified covariate.

### 6. `pyfixest` extraction alignment note (IMPORTANT #6) + Biomass axis simplification (MINOR #7)
- **Reviewer said**: `.resid()`'s output must be realigned to `ENCRYPTED_PADDOCK_ID` via the
  fitted model's retained row index (pyfixest can drop rows for singleton FE/collinearity), not
  assumed to match input row order; separately, `.fixef()` gives one scalar per paddock natively
  with no aggregation choice, which the reviewer flagged as worth considering over `.resid()`.
- **Action**: **switched the Biomass axis from `.resid()` to `.fixef()`** — the paddock-level fixed
  effect from the already-fitted BARE-band two-way FE model (paddock + period), extracted once per
  paddock with no aggregation ambiguity. This removes both the alignment risk (fixef() is naturally
  keyed by the FE's own levels, i.e. `ENCRYPTED_PADDOCK_ID` directly, not by row) and the
  mean-vs-most-extreme-month robustness pair the original design needed. The Method section now
  states explicitly why: the FE level (a paddock's estimated baseline BARE-classification tendency,
  net of period effects) is the cleaner match to "this paddock's persistent artefact strength,"
  which is conceptually closer to what Stage 1's per-paddock residual and the death-disagreement
  rate both measure (a paddock-level property) than a paddock-month residual would be.
- **Reasoning**: reviewer-verified that `.fixef()` is implemented and runs correctly on the actual
  fitted model in this project's own conda env; adopting it is a genuine simplification the
  reviewer itself surfaced, not a speculative change.
- **Impact on core method**: simplifies the design (removes one ablation, one researcher degree of
  freedom) without changing the hypothesis or the join logic.

## Revised Proposal

**Status**: REVISE-addressed after 1 round (capped at 1 round given no Codex MCP is configured in
this environment and a subagent reviewer was used — matching this project's own established
precedent for the biomass work's `refine-research` pass, see `output/refine-logs/REFINE_STATE.json`'s
note; not independently re-scored to confirm ≥9/10 given the modest scope of this analysis).
**Round 1 Score**: 7.0/10 (subagent review), Verdict: REVISE, Drift: NONE.
**Anchor Preserved**: yes, unconditionally (reviewer-confirmed).

### Problem Anchor

[Unchanged from above / from `ROUND_0_INITIAL_PROPOSAL.md`.]

### Method Thesis

- **One-sentence thesis**: A single per-paddock correlation/partial-correlation analysis, joining
  three already-computable "artefact strength" measures on the shared `ENCRYPTED_PADDOCK_ID` space
  (Stage 1's GLM deviance residual, Biomass's BARE-band paddock fixed effect, and the death-
  attribution cross-source disagreement rate), is sufficient to distinguish "one shared confound"
  from "three independent artefacts" — no new model class, no new data collection.
- **Dominant contribution**: the first cross-pipeline triangulation test in this project's history
  of independently-gated "wrong-signed cover" findings.
- **Optional supporting contribution**: none (unchanged).
- **Explicit non-contributions**: unchanged.
- **Why this is the smallest adequate intervention**: unchanged in spirit; now genuinely smaller
  on the Biomass axis after the `.fixef()` simplification (Change 6).

### Proposed Method

#### Complexity Budget

- **Frozen/reused as-is**: `run_b04_contamination_battery.py`'s existing BARE-band `fepois` fit
  (inputs confirmed present, reviewer-verified); `build_paddock_deaths.py`'s existing per-paddock
  disagreement output.
- **Frozen model spec, corrected read path**: `run_mortality_models.py`'s R019 GLM fit — same
  spec, same data, but must read `analysis_table.parquet`/`features.gpkg` from the archive
  location (`output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/`) rather
  than the now-repurposed `output/experiment/data/` (Change 1). This is now a stated, small,
  one-line-scale path fix, not an unbudgeted assumption.
- **New**: (a) extraction-and-save addition to `run_mortality_models.py` (R019's
  `mres.resid_deviance` + `PADDOCK_ID`); (b) extraction-and-save addition to
  `run_b04_contamination_battery.py` using `.fixef()`, not `.resid()` (Change 6); (c) one join-and-
  correlate analysis script, now with explicit case-normalization (Change 2), `deaths_head`-
  weighting + Spearman-primary (Change 3), and the two-tier remoteness composite (Change 5).
- **Intentionally excluded**: unchanged — no new model class, B6 as primary axis, new Snowflake
  pull, or confound-identity adjudication. Additionally now excluded: the Biomass aggregation
  robustness pair (mean-vs-most-extreme-month), made moot by the `.fixef()` switch.

#### System Overview

```
[run_mortality_models.py R019 fit,          [run_b04_contamination_battery.py BARE fit,     [build_paddock_deaths.py output,
 read path corrected to archive data]        unmodified, inputs already live]                unmodified]
   |  save mres.resid_deviance                  |  save pyfixest .fixef() paddock level          |  read deaths_head_disagree,
   |  + PADDOCK_ID/ENCRYPTED_PADDOCK_ID          |  keyed by ENCRYPTED_PADDOCK_ID                 |  deaths_head, ENCRYPTED_PADDOCK_ID
   v                                             v                                                v
 stage1_paddock_residual.csv                biomass_bare_paddock_fixef.csv                deaths_per_paddock_*_SENSITIVE.csv
   |                                             |                                                |
   +---------------------+-----------------------+-----------------+------------------------------+
                          v
      JOIN on ENCRYPTED_PADDOCK_ID.str.lower() (normalize terrain's uppercase IDs explicitly;
      post-join row-count assertion against silent all-null joins)
                          v
   [assemble: cover_pp10 (full cohort); terrain remoteness proxy (beta_paddock_terrain,
    ~9,279/9,283, full primary-join coverage); infra-distance (infrastructure_distance.csv,
    3,115/9,283, secondary-tier only)]
                          v
   Primary join N = 2,338 (Stage1 ∩ Biomass-BARE ∩ Death≥1)
   Secondary (terrain+infra) join N ≈ 1,883
                          v
   [Claim C1 test order: (1) raw Spearman + deaths_head-weighted Spearman (primary), unweighted
    Pearson (robustness), on the 3 axes; (2) partial, controlling for cover_pp10; (3) partial,
    controlling for terrain-only remoteness proxy (N=2,338); (4) partial, controlling for
    terrain+infra-distance composite (N≈1,883, secondary tier); (5) sensitivity restriction to
    deaths_head≥5; (6) B6 footnote correlation, reported separately, never in the primary test]
                          v
        paddock_artefact_triangulation.csv / .json + write-up
```

#### Core Mechanism / Optional Supporting Component / Modern Primitive Usage / Integration Point / Novelty Argument

Unchanged from `ROUND_0_INITIAL_PROPOSAL.md` except where Changes 1-6 above apply (the Biomass
axis is now `.fixef()` not `.resid()`, and the join step now includes explicit case normalization
and an assertion).

#### Training Plan (Analysis Recipe)

1. Copy or point at `analysis_table.parquet` + `features.gpkg` from the archive path (Change 1);
   re-run `run_mortality_models.py`'s R019 fit exactly as specified; confirm the recovered
   aggregate coefficient matches the already-published value (mandatory correctness check,
   unchanged from Round 0); save `mres.resid_deviance` + `PADDOCK_ID`/`ENCRYPTED_PADDOCK_ID`.
2. Re-run (inputs already live, no path fix needed) `run_b04_contamination_battery.py`'s BARE-band
   `fepois` fit exactly as published; confirm the recovered aggregate coefficient matches; call
   `.fixef()` (not `.resid()`) and save the paddock-level fixed effect keyed by
   `ENCRYPTED_PADDOCK_ID` (naturally keyed by the FE's own levels — no row-order alignment risk).
3. Read the current `deaths_per_paddock_*_SENSITIVE.csv` (2026-09-07 or later); compute
   `deaths_head_disagree / deaths_head` on the ≥1-death subset; retain `deaths_head` itself as the
   weighting variable for step 5.
4. Assemble `cover_pp10` (full cohort) and the two-tier remoteness proxy: terrain
   (`beta_paddock_terrain_2026-08-26.csv`, IDs lower-cased explicitly) for the full primary join;
   terrain+infra-distance (`infrastructure_distance.csv`) for the smaller secondary-tier join.
5. Join on `ENCRYPTED_PADDOCK_ID` (lower-cased); assert non-trivial row counts post-join; run the
   Claim C1 test order above (Spearman-primary, `deaths_head`-weighted, with Pearson/unweighted as
   stated robustness, plus the `deaths_head≥5` sensitivity restriction).

#### Failure Modes and Diagnostics

Unchanged from Round 0, plus:

- **Failure mode**: the archived `analysis_table.parquet`/`features.gpkg` copy silently drifts from
  what R019 was originally run on (e.g. if the archive itself were ever modified). **Detection**:
  the mandatory correctness check (recovered aggregate coefficient must match the published value)
  already catches this — no new mechanism needed, just explicit awareness that this check is now
  also guarding against archive-copy drift, not only against the extraction edit itself.
- **Failure mode**: a join silently returns far fewer rows than expected due to a case mismatch or
  similar key issue (as found for terrain). **Detection**: explicit post-join row-count assertion
  (Change 2), now a named, standing step rather than an implicit expectation.

### Claim-Driven Validation Sketch

#### Claim C1 (ANCHOR): [unchanged hypothesis, now with concrete N and statistical treatment]

- **Anti-claim to rule out**: unchanged — the three measures are mutually uncorrelated once cover
  is partialled out.
- **Dataset / split / task**: primary join N = **2,338** paddocks (Stage1 `in_analysis` ∩
  Biomass BARE panel ∩ Death≥1); secondary remoteness-composite tier N ≈ **1,883** (adds
  non-null infra-distance). Both now stated as facts, not deferred risks.
- **Baseline family + isolating ablations**: (i) raw Spearman (primary) + weighted-by-`deaths_head`
  Spearman (primary) + unweighted Pearson (robustness); (ii) partial controlling for `cover_pp10`;
  (iii) partial controlling for the terrain-only remoteness proxy (N=2,338); (iv) partial
  controlling for terrain+infra-distance (N≈1,883, secondary tier); (v) sensitivity restriction to
  `deaths_head≥5`.
- **Decisive metric**: the `deaths_head`-weighted Spearman partial correlation (controlling for
  cover) among the three axes, with bootstrap CIs; the same statistic controlling for the
  remoteness composite instead, at both coverage tiers.
- **Success criterion**: POSITIVE = the weighted, cover-partialled Spearman correlations remain
  significant (pre-registered α=0.05) for at least two of three pairwise comparisons, AND the
  remoteness proxy (either tier) explains materially more of the shared variance than cover alone.
  NEGATIVE = cover-partialled correlations are not significant, or are significant but no better
  explained by remoteness than by cover itself.
- **Failure interpretation**: unchanged — a clean null is a real answer; only a genuinely
  underpowered result (not expected now that N is confirmed adequate) would be inconclusive.
- **Seeds / variance protocol**: paddock-level bootstrap CIs, unchanged.
- **Compute envelope**: minutes; unchanged.

#### Simplicity / Deletion Check

Unchanged from Round 0, plus: the Biomass-axis aggregation robustness pair (mean-vs-most-extreme-
month), planned in Round 0, is now **deleted** as a direct result of the `.fixef()` switch — this
is the round's own biggest simplification, surfaced by the reviewer's Simplification Opportunities
note and adopted in full.

#### Frontier Necessity Check

Not applicable, confirmed correct by reviewer (Frontier Leverage 9/10).

### Experiment Design Handoff

- **Anchor claim ID**: C1 (unchanged).
- **Must-prove claims (ordered)**: C1 only (unchanged).
- **Must-run ablations**: (1) raw + weighted Spearman (primary), unweighted Pearson (robustness);
  (2) cover-partial; (3) terrain-remoteness-partial (N=2,338); (4) terrain+infra-remoteness-partial
  (N≈1,883, secondary tier); (5) `deaths_head≥5` sensitivity restriction; (6) B6 footnote
  (reported, not primary). The Biomass month-aggregation robustness pair from Round 0 is dropped
  (no longer applicable — `.fixef()` is single-valued per paddock).
- **Critical datasets / splits / metrics**: as Round 0, plus the corrected data-path note for
  `analysis_table.parquet`/`features.gpkg` (archive location), the case-normalization requirement
  for `beta_paddock_terrain_2026-08-26.csv`, and the two-tier remoteness-composite coverage split
  (terrain-only full-cohort vs. terrain+infra-distance restricted subset).
- **Strongest baseline family per claim**: unchanged (raw unconditioned correlation).
- **Central frontier primitive**: none (unchanged, confirmed).
- **Highest-risk assumptions**: N-adequacy is now **resolved** (2,338 / 1,883, both healthy) rather
  than an open risk. The remaining highest-risk assumption is that the `deaths_head`-weighted,
  Spearman-primary treatment is the right statistical choice for a severely zero/one-inflated rate
  variable — defensible and reviewer-endorsed in direction, but the specific weighting scheme
  should be treated as a stated design choice `experiment-design`/`deploy-experiment` should not
  silently vary without noting it.
- **Hard constraints**: unchanged (zero new Snowflake/Duo session; PBS batch; no GPU).
- **Nice-to-have vs. must-run boundary**: must-run = primary join, cover-partial, terrain-
  remoteness-partial, correctness checks, case-normalization + row-count assertion. Nice-to-have =
  the smaller-N infra-distance tier, the `deaths_head≥5` sensitivity cut, and the B6 footnote.
- **Known evaluation pitfalls to avoid**: unchanged, plus: reporting an unweighted/Pearson result
  as primary given the now-documented 70.5%-zero mass point; silently joining on mismatched-case
  IDs without the row-count assertion catching it; treating the archive-path copy as a permanent
  fixture of the live `output/experiment/data/` directory rather than a clearly-scoped read-only
  input for this analysis specifically (to avoid re-creating the exact directory-reuse confusion
  that caused Finding 1).

### Compute & Timeline Estimate

Unchanged from Round 0 (minutes of compute, zero new pull, same-session-scale implementation).
