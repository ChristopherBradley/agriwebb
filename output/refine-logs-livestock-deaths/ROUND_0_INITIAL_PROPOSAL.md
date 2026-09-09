# Research Proposal: One Shared Confound or Three? Triangulating This Project's Gated "Wrong-Signed Cover" Findings

> **Note on output location**: this refinement uses `output/refine-logs-livestock-deaths/` rather
> than the project-standard `output/refine-logs/`, because that directory already holds the
> pasture-biomass investigation's completed refinement history (`FINAL_PROPOSAL.md`, referenced as
> "Upstream" by `output/EXPERIMENT_PLAN.md`). `refine-research`'s own checkpoint-recovery rule
> would treat a `status: "completed"` state file as "fresh start" and overwrite those files for an
> unrelated topic — avoided here by using a topic-scoped directory instead.
>
> **Input source**: `output/IDEA_REPORT_LIVESTOCK_DEATHS.md` (Idea 2) + `output/IDEA_REVIEW_REPORT_LIVESTOCK_DEATHS_IDEA2.md`
> (independent fact-check, verdict REVISE, narrowed method). Steps 1.1/1.2 (grounding scan,
> gap identification) are skipped per the skill's own rule — both are already fully worked out in
> these two documents, which this proposal operationalizes rather than re-derives.
>
> **Track**: B (Spatial / GIScience / observational statistics) — same track as the biomass work.
> No deep-learning/foundation-model primitive is invoked anywhere in this design; that is a
> deliberate choice (see Modern Primitive Usage), not an oversight.

## Problem Anchor

- **Bottom-line problem**: This project has independently tested "does tree cover shelter
  livestock / boost pasture productivity" three separate ways, on three separate outcomes, using
  three separate model classes — and gotten three separate but suspiciously similar failures: a
  wrong-signed (or contamination-flagged) cover effect that survives its own pipeline's negative
  control. No prior work in this project has tested whether these three failures share one root
  cause (a latent "poorly-monitored / remote / heavily-treed paddock" type that cover proxies for)
  or are three unrelated problems that happen to look alike.
- **Must-solve bottleneck**: Every prior diagnosis (Stage 1, B6, Biomass B0.4) was done
  *within* its own pipeline, in isolation. Without a cross-pipeline test, a fourth attempt on a
  new outcome risks re-discovering the same unexplained confound a fourth time, at fresh cost,
  with no cumulative progress on *why* this keeps happening.
- **Non-goals**:
  - Not identifying the exact causal mechanism behind the confound (e.g. proving it is
    specifically "poor monitoring" vs. specifically "remoteness") — this is a diagnostic
    triangulation step, not a full causal-mechanism study.
  - Not re-litigating or re-running any of the three pipelines' own already-completed gate
    decisions (Stage 1's cross-section, B6's case-crossover, Biomass's B0.4 battery all stand as
    already decided).
  - Not treating B6's case-crossover as a primary quantitative input. Per
    `IDEA_REVIEW_REPORT_LIVESTOCK_DEATHS_IDEA2.md` Finding 1b, a naive per-paddock "contribution to
    `chill×cover`" is mechanically a rescaling of that paddock's own cover value (cover is
    paddock-constant; the interaction term is literally `chill(t) × cover`), so correlating it
    against cover would be close to tautological, not an independent signal. It is retained only as
    a qualitative discussion point / optional caveated robustness footnote.
- **Constraints**: Zero new Snowflake/Duo session (this is the framing's whole point — every input
  is either already local or a cheap extraction from an already-fitted model). Two small,
  additive code changes to already-run, already-working scripts (`run_mortality_models.py`,
  `run_b04_contamination_battery.py`) — extract-and-save, not re-fit or re-specify. Runs on a
  laptop/login-node scale (pandas + scipy correlation/regression on ≤9,283 rows); PBS batch only
  out of this project's general login-node discipline, not because the compute is heavy.
- **Success condition**: a defensible per-paddock join of three genuinely comparable measures —
  (1) Stage 1's GLM deviance residual, (2) Biomass B0.4(c)'s BARE-band fixed-effect residual, (3)
  the death-attribution cross-source disagreement rate — tested for (a) pairwise/joint correlation
  beyond what cover alone predicts, and (b) whether a remoteness/monitoring-quality proxy explains
  more of that shared variance than cover does. Either a positive result (the three share
  structure not reducible to cover) or a clean negative (they don't correlate beyond noise) is a
  real, reportable answer — the failure mode this proposal must avoid is an ambiguous or
  underpowered result that answers neither.

## Method Thesis

- **One-sentence thesis**: A single per-paddock correlation/partial-correlation analysis, joining
  three already-computable "artefact strength" residuals on the shared `ENCRYPTED_PADDOCK_ID`
  space, is sufficient to distinguish "one shared confound" from "three independent artefacts" —
  no new model class, no new data collection, no new outcome variable is needed.
- **Why this is the smallest adequate intervention**: the three pipelines already exist, already
  fit models that produce (but discard) exactly the per-paddock quantities this test needs. The
  only new work is (a) two one-line-scale "save this array instead of throwing it away" edits and
  (b) the join-and-correlate analysis itself. Building any new model to answer this question would
  be strictly more machinery than the question requires.
- **Why this route is timely**: this is the first point in the project's history where all three
  gated findings, plus a clean per-paddock monitoring-quality proxy, exist locally at the same
  time — Biomass's gate (2026-08-30/2026-09-02) and this session's corrected death attribution
  (2026-09-07) are both prerequisites that did not exist when Stage 1 or B6 were run.

## Contribution Focus

- **Dominant contribution**: a cross-pipeline triangulation test — the first attempt in this
  project to ask whether independently-diagnosed data-quality artefacts, found by three different
  statistical designs on three different outcomes, share a common latent cause.
- **Optional supporting contribution**: none. Per the idea-review's correction, this proposal
  intentionally does not add a fourth (B6) axis to the primary test; keeping the design to three
  clean axes is itself a contribution-focus decision, not an omission.
- **Explicit non-contributions**: not a new causal-identification strategy; not a new remote-
  sensing artefact-detection method; not a resolution of *which* specific confound (monitoring
  quality vs. remoteness vs. something else) is responsible, only whether one shared confound is
  more consistent with the data than three independent ones.

## Proposed Method

### Complexity Budget

- **Frozen/reused as-is**: `run_mortality_models.py`'s existing R019 GLM fit; `run_b04_contamination_battery.py`'s
  existing BARE-band pyfixest fit; `build_paddock_deaths.py`'s existing per-paddock disagreement
  output. No re-specification of any of the three underlying models.
- **New**: two small extraction-and-save additions (below); one new join-and-correlate analysis
  script; one new remoteness/monitoring-quality covariate assembly step (reusing already-local
  `BETA_PADDOCK_TERRAIN` fields and infrastructure-distance measures the archive already computed
  for R035-R037/R053-R055, not a new pull).
- **Intentionally excluded**: any new model class (no new regression design beyond the join-level
  correlation/partial-correlation test itself); B6 as a primary quantitative axis; any new
  Snowflake pull; any attempt to adjudicate the confound's exact identity.

### System Overview

```
[run_mortality_models.py R019 fit]      [run_b04_contamination_battery.py BARE fit]     [build_paddock_deaths.py output]
   |  (existing, unmodified model)          |  (existing, unmodified model)                    |  (existing, unmodified)
   v                                        v                                                   v
 save mres.resid_deviance              save per-paddock FE/residual                  read deaths_head_disagree /
 + PADDOCK_ID/ENCRYPTED_PADDOCK_ID     keyed by ENCRYPTED_PADDOCK_ID                  deaths_head from
 -> stage1_paddock_residual.csv        -> biomass_bare_paddock_residual.csv          deaths_per_paddock_*_SENSITIVE.csv
   |                                        |                                                   |
   +----------------------+-----------------+-----------------+---------------------------------+
                           v
              JOIN on ENCRYPTED_PADDOCK_ID (99% overlap, verified)
                           v
        [assemble covariates: cover_pp10, BETA_PADDOCK_TERRAIN fields,
         infrastructure-distance measure (from R035-R037's own source table)]
                           v
        [primary test: pairwise correlations (3 axes) + partial correlation
         controlling for cover; secondary: does a remoteness/monitoring composite
         explain more shared variance than cover alone?]
                           v
              paddock_artefact_triangulation.csv / .json + write-up
```

### Core Mechanism

- **Input**: three per-paddock scalar "artefact strength" measures (Stage 1 residual, Biomass
  BARE residual, death-disagreement rate) plus `cover_pp10` and remoteness/terrain covariates,
  joined on `ENCRYPTED_PADDOCK_ID`.
- **"Architecture"**: no model architecture in the ML sense — this is a statistical join +
  correlation/partial-correlation design. The "policy" is a pre-registered analysis order (see
  Claim below), not a trained system.
- **Why this is the main novelty**: the individual residuals and the disagreement rate are not
  novel in themselves (they are ordinary GLM/FE diagnostics and an already-documented data-quality
  flag); the novelty is asking, for the first time in this project, whether they co-vary across
  pipelines in a way plain cover does not already explain.

### Optional Supporting Component

- None (see Contribution Focus). B6 is discussed qualitatively in the write-up only: report its
  own already-known pattern (robust, wrong-signed, strengthens under restriction) as context, and
  explicitly flag why it is not used as a quantitative axis here, rather than silently omitting it.

### Modern Primitive Usage

- **Which LLM / VLM / Diffusion / RL-era primitive is used**: none.
- **Exact role**: n/a.
- **Why this is more natural than an old-school alternative**: the bottleneck here is a small
  (≤9,283-row) tabular join-and-correlate problem on already-fitted classical statistical models
  (GLM, PPML/OLS with fixed effects). No part of the bottleneck — extracting a residual, joining
  on a shared ID, computing a correlation — benefits from a foundation-model-era primitive; adding
  one would be decoration, not leverage. This mirrors the biomass work's own `EXPERIMENT_PLAN.md`,
  which also correctly used none.

### Integration into Base Generator / Downstream Pipeline

- **Where the new method attaches**: as a standalone cross-pipeline analysis step consuming three
  existing pipelines' outputs; it does not modify or re-run any of them beyond the two small
  extraction additions.
- **What is frozen**: all three underlying models' specifications (link function, fixed effects,
  clustering, stratification) are unchanged.
- **What is new/trainable**: nothing is "trained" — the two extraction edits and the join/correlate
  script are the only new code.
- **Inference order**: (1) run the two extraction edits (or re-use already-cached fit objects if
  still in memory/available — otherwise a cheap re-fit of the *exact already-published* spec,
  producing the *same* aggregate coefficients as a correctness check); (2) join; (3) correlate.

### Training Plan

Not applicable in the ML sense — no model is trained. The "recipe" is:

1. Re-run (or resume from cache) `run_mortality_models.py`'s R019 primary-FE fit exactly as
   published (same spec, same data) and save `mres.resid_deviance` + `PADDOCK_ID` this time.
2. Re-run (or resume from cache) `run_b04_contamination_battery.py`'s BARE-band `fepois` fit
   exactly as published, and call pyfixest's residual/fixed-effect accessor, saving the result
   keyed by `ENCRYPTED_PADDOCK_ID`.
3. Read `deaths_per_paddock_2026-08-26_SENSITIVE.csv` (or the freshly rebuilt 2026-09-07 version
   from this session — use whichever is the current canonical output of
   `build_paddock_deaths.py` at run time) and compute `deaths_head_disagree / deaths_head` per
   paddock (paddocks with `deaths_head == 0` are out of scope for this specific axis, consistent
   with the project's own established practice of restricting to the ≥1-death subset).
4. Assemble `cover_pp10` (already local to all three pipelines) and a remoteness/monitoring
   composite from `BETA_PADDOCK_TERRAIN` (slope/relief/HLI, already used in R053-R055) and the
   infrastructure-distance measure `EXPERIMENT_RESULT_STAGE2.md` R035-R037 already computed.
5. Join, then run the pre-registered test order in Claim C1 below.

**Correctness check (mandatory before trusting any new number)**: after step 1 and step 2's
re-fits, confirm the recovered aggregate coefficients match the already-published R019/B0.4(c)
values exactly (or within floating-point tolerance) before using the newly-saved per-paddock
arrays for anything — this catches any accidental spec drift introduced by the extraction edit
itself, mirroring this project's own `agriwebb-pbs-smoketest-first` discipline of validating the
literal production code path before trusting its output at scale.

### Failure Modes and Diagnostics

- **Failure mode**: the re-fit in steps 1/2 doesn't reproduce the published aggregate coefficient.
  **Detection**: the mandatory correctness check above. **Fallback**: do not proceed to the join;
  debug the extraction edit against the original script's exact call sequence first.
- **Failure mode**: overlap between the three axes' paddock universes, once restricted to
  paddocks with a *meaningful* (non-degenerate) value on all three measures, is much smaller than
  the raw ~99% ID-overlap the idea-review measured (that overlap was on the ID space generally,
  not on "has a usable value for all three residuals simultaneously"). **Detection**: report the
  actual joined-and-usable N explicitly before interpreting any correlation. **Fallback**: if N is
  too small for the primary test to be informative, report that as the finding (data too sparse
  for this triangulation to be decisive) rather than force an interpretation on an underpowered
  sample.
- **Failure mode**: Biomass's B0.4 panel is paddock-*month* grain, so a single per-paddock residual
  requires an aggregation choice (mean residual across months vs. most-extreme month), and the
  choice could change the answer. **Detection/mitigation**: report both aggregations as a
  robustness pair rather than picking one silently (an explicit second sub-check, not a hidden
  researcher-degree-of-freedom).

### Novelty and Elegance Argument

- **Closest prior work**: general cautions about satellite-data pitfalls for causal inference
  (Jain 2020; Wuepper et al. 2025, both cited in `IDEA_REPORT_LIVESTOCK_DEATHS.md`'s Idea 2) — both
  establish that this *class* of problem (retrieval/classification artefacts contaminating causal
  estimates) is known, but neither tests whether independently-run pipelines on the *same*
  underlying spatial unit share a common confound signature.
- **Exact difference**: this proposal is a within-project, within-cohort cross-pipeline
  triangulation, not a general methods critique — its evidence base is three already-completed,
  already-gated analyses on the identical 9,283-paddock cohort, which is a much sharper test than
  a general "satellite data can be biased" citation.
- **Why this stays a focused contribution**: three axes, one join, one pre-registered test order,
  no new model — this is deliberately the smallest design that can distinguish "shared confound"
  from "three unrelated artefacts," per the idea-review's own correction away from a four-axis,
  partially-fictional-availability version.

## Claim-Driven Validation Sketch

### Claim C1 (ANCHOR): The three per-paddock artefact-strength measures (Stage 1 residual, Biomass BARE residual, death-disagreement rate) share variance beyond what `cover_pp10` alone predicts, and that shared variance is better explained by a remoteness/monitoring-quality composite than by cover.

- **Anti-claim to rule out**: the three measures are mutually uncorrelated once cover is
  partialled out (i.e., any raw correlation between them is fully explained by all three
  independently depending on cover, not by a shared confound distinct from cover) — this is the
  "three unrelated artefacts that all happen to depend on cover in their own pipeline" explanation,
  which would falsify the shared-confound hypothesis even if each measure individually correlates
  with cover.
- **Dataset / split / task**: the joined per-paddock table restricted to the paddocks with a
  usable, non-degenerate value on all three axes (N determined empirically — see Failure Modes);
  task is a correlation/partial-correlation and a variance-decomposition regression, not a
  predictive model with a train/test split (this is a diagnostic analysis of already-collected
  data, not a model to be validated out-of-sample).
- **Baseline family (1 strongest) + isolating ablation**: baseline = pairwise Pearson/Spearman
  correlations among the three raw measures (does any cross-pipeline correlation exist at all?);
  isolating ablation = the same three correlations after partialling out `cover_pp10` (does the
  correlation survive controlling for the one variable already known, individually, to relate to
  at least two of the three pipelines?), and a second ablation partialling out the
  remoteness/monitoring composite instead of cover (does *that* explain more of the shared
  variance than cover does?).
- **Decisive metric**: the partial correlation (controlling for cover) among the three axes,
  and its statistical significance; secondarily, the R² each covariate (cover vs. remoteness
  composite) explains of the shared/common-factor variance (e.g. via a simple first-principal-
  component-of-the-three-residuals summary, reported alongside the pairwise partials for
  robustness rather than relied on alone).
- **Success criterion (direction + magnitude)**: POSITIVE (shared-confound) result = partial
  correlations (controlling for cover) remain significant at a pre-registered α=0.05 for at least
  two of the three pairwise comparisons, AND the remoteness/monitoring composite explains
  materially more (a difference judged qualitatively meaningful given this is an observational
  diagnostic, not aiming for a specific effect-size threshold that hasn't been piloted) of the
  shared variance than cover alone. NEGATIVE (three independent artefacts) result = partial
  correlations controlling for cover are not significant, or are significant but the
  remoteness/monitoring composite explains no more shared variance than cover does (i.e., cover
  itself, not some third latent factor, is the common thread — a different, but still useful,
  conclusion than either "one shared unknown confound" or "three unrelated problems").
- **Failure interpretation**: a null on the partial correlations is a real, reportable answer
  (rules out a shared confound *beyond* cover itself as the explanation) — not a failed
  experiment. An inconclusive result (too few usable paddocks, per the Failure Modes section) means
  the triangulation is data-limited, not that the hypothesis is false; this distinction must be
  stated explicitly in the write-up, not collapsed into "null."
- **Seeds / variance protocol**: not applicable in the stochastic-training sense; report
  bootstrap confidence intervals (paddock-level resampling, matching this project's own clustering
  conventions) around each correlation rather than a single point estimate, given the observational
  (non-experimental) nature of the test.
- **Compute envelope**: minutes, not GPU-hours — two model re-fits already known to run in seconds
  to low minutes (per the original scripts' own logs) plus a pandas join/correlation on ≤9,283
  rows. No PBS walltime concern; still run via PBS batch per this project's own login-node
  discipline for anything beyond a trivial one-off.

### Simplicity / Deletion Check

- **Overbuilt variant being ruled out**: the original Idea 2 as stated in `IDEA_REPORT_LIVESTOCK_DEATHS.md`
  — a four-axis version including B6's per-paddock "contribution to `chill×cover`" as a co-equal
  input.
- **Comparison setup**: report the 3-axis primary result as the main finding; report B6's
  raw pairwise correlation with the other two axes and with cover as a clearly-labelled,
  separately-caveated footnote (explicitly noting the near-tautological confound with cover that
  the idea-review identified), never folded into the primary partial-correlation test.
- **Decisive metric and success criterion**: no formal success criterion for the B6 footnote — it
  is reported for completeness and transparency about what was considered and excluded, not as a
  test with a pass/fail bar.

### Frontier Necessity Check

Not applicable — no frontier primitive is central to this design (see Modern Primitive Usage).

## Experiment Design Handoff

- **Anchor claim ID**: C1
- **Must-prove claims (ordered)**: C1 only (single-claim design, per this project's own
  established preference for cutting multi-claim plans down to one after idea-review, as
  `EXPERIMENT_PLAN.md` Revision 2 did for the biomass work).
- **Must-run ablations**: (1) raw pairwise correlations (no controls); (2) partial correlations
  controlling for `cover_pp10`; (3) partial correlations controlling for the remoteness/monitoring
  composite instead of cover; (4) Biomass-residual aggregation robustness pair (mean-across-months
  vs. most-extreme-month); (5) B6 footnote correlation (reported, not primary).
- **Critical datasets / splits / metrics**: `deaths_per_paddock_*_SENSITIVE.csv` (death-disagreement
  axis), a newly-saved Stage 1 per-paddock residual file (to be produced from
  `run_mortality_models.py`'s existing R019 fit), a newly-saved Biomass per-paddock BARE residual
  file (from `run_b04_contamination_battery.py`'s existing BARE fit), `BETA_PADDOCK_TERRAIN`
  and the R035-R037 infrastructure-distance table (remoteness composite inputs), `cover_pp10`.
  Metric: partial correlation coefficient + bootstrap CI per pair; no train/test split (diagnostic,
  not predictive).
- **Strongest baseline family per claim**: raw (unconditioned) pairwise correlation, as the
  natural "is there anything here at all" comparison before conditioning on cover/remoteness.
- **Central frontier primitive**: none.
- **Highest-risk assumptions**: (1) that a per-paddock residual re-extracted from a re-fit of the
  published spec is actually meaningful/stable (mitigated by the mandatory correctness check);
  (2) that the joined-and-usable N (after requiring non-degenerate values on all three axes) is
  large enough to say anything — this is genuinely unknown until measured and is this design's
  single biggest open risk, flagged explicitly rather than assumed away.
- **Hard constraints**: zero new Snowflake/Duo session; PBS batch (login-node discipline), not GPU;
  no deadline stated by the user.
- **Nice-to-have vs. must-run boundary**: must-run = the 3-axis primary test (raw + cover-partial +
  remoteness-partial) and the correctness check. Nice-to-have = the Biomass aggregation robustness
  pair and the B6 footnote (valuable for completeness, not load-bearing for the main claim).
- **Known evaluation pitfalls to avoid**: treating a significant raw correlation as evidence
  without the cover-partial control (would just re-confirm "all three depend on cover," already
  known); silently picking one Biomass aggregation choice without reporting the other; conflating
  an underpowered/small-N result with a genuine null.

## Compute & Timeline Estimate

- **Estimated compute**: two cheap model re-fits (seconds-minutes each, matching original script
  logs) + one small join/correlation script (<1 minute on ≤9,283 rows). No GPU. PBS batch job(s)
  well under the walltime this project already budgets for its smallest jobs.
- **Data / annotation cost**: zero — no new pull, no new labeling.
- **Timeline**: single-session implementation (two small script edits + one new analysis script);
  this is a same-day-scale task, not a multi-week one.
