# Round 1 Review — "One Shared Confound or Three?" Triangulation Proposal

**Reviewed**: `output/refine-logs-livestock-deaths/ROUND_0_INITIAL_PROPOSAL.md`
**Method**: every load-bearing claim re-derived directly from source files (scripts, raw/derived
CSVs, parquet, conda env), not accepted from the proposal's or the idea-review's own framing —
matching the standard set by `output/IDEA_REVIEW_REPORT_LIVESTOCK_DEATHS_IDEA2.md`.

## Scores

| Dimension | Weight | Score | Rationale |
|---|---|---|---|
| Problem Fidelity | 15% | 9/10 | Faithfully preserves the original hypothesis (`IDEA_REPORT_LIVESTOCK_DEATHS.md` lines 146-173: one shared confound vs. three independent artefacts) and correctly operationalizes every correction from `IDEA_REVIEW_REPORT_LIVESTOCK_DEATHS_IDEA2.md`: drops the false "already computed" claim for Stage 1/Biomass (proposal §Complexity Budget "New" bullet), demotes B6 to a footnote per Recommendation #2, removes the (refuted) ID-reconciliation risk per Finding 2/Recommendation #3, and cites R035-R037/R053-R055 before proposing remoteness as a fresh axis per Recommendation #4. No drift found. |
| Method Specificity | 25% | 6/10 | Join keys, files, and test order are mostly concrete, but two silent-failure landmines are unaddressed (see Feasibility evidence below): (1) the terrain covariate's ID column is uppercase hex and needs explicit `.lower()` normalization before any join — verified a naive join returns **zero** rows; (2) the death-disagreement axis is not just "bounded [0,1]" as the task worried, it is severely zero-inflated (70.5% of paddocks exactly 0.00) and denominator-heteroskedastic (33.6% of paddocks have only 1-2 total deaths), and the proposal never commits to a precision-weighting scheme (e.g., weight by `deaths_head`, which is already on the same file) or a primary correlation type (Pearson and Spearman are both mentioned, neither is chosen as primary given this distribution). |
| Contribution Quality | 25% | 8/10 | Single-claim (C1 only), three clean axes, B6 correctly relegated to a caveated footnote — this is the narrow, defensible version the idea-review explicitly recommended (Recommendation #5), not scope creep. |
| Frontier Leverage | 15% | 9/10 | Correct call, correctly justified: this is a small tabular join/correlation problem on already-fitted classical models; no ML-era primitive would add leverage. Matches the biomass work's own precedent. |
| Feasibility | 10% | 4/10 | See detailed findings below — one of the two "frozen, already-working" scripts will not run as described, the remoteness composite is materially less complete than claimed, and the proposal's own stated N-risk ("genuinely unknown until measured") is directly computable from files already on disk and was not computed. |
| Validation Focus | 5% | 6/10 | Claim C1 has a real, falsifiable anti-claim (three-independent-artefacts collapsing to a cover-only explanation). But given the Method Specificity gaps (zero-inflated disagreement rate, unweighted correlation), the stated α=0.05 pairwise-significance success criterion risks being driven by how ties/zeros are handled rather than by the hypothesis — this needs resolving before the criterion is trustworthy. |
| Venue Readiness | 5% | 5/10 | An independent statistician executing this literally would hit a `FileNotFoundError` on step 1 (see Feasibility) and a silently-empty terrain join on step 4, neither flagged in Failure Modes. Not yet "pick up and run without further clarification." |

**Overall weighted score: 7.0/10** (0.15×9 + 0.25×6 + 0.25×8 + 0.15×9 + 0.10×4 + 0.05×6 + 0.05×5 = 1.35+1.50+2.00+1.35+0.40+0.30+0.25 = 7.15, rounded to 7.0 given the Feasibility findings are concrete blockers, not stylistic nitpicks)

## Verdict: REVISE

The hypothesis, scope, and non-goals are sound and faithfully carry forward the idea-review's
corrections — this is not a RETHINK. But three concrete, independently-verified implementation
gaps (data path, join-key case, disagreement-rate weighting) must be fixed before this is
handoff-ready; none of them changes the design, all are additive fixes.

## Drift Warning: NONE

Checked the proposal against both `IDEA_REPORT_LIVESTOCK_DEATHS.md` (original Idea 2, lines
146-173) and `IDEA_REVIEW_REPORT_LIVESTOCK_DEATHS_IDEA2.md` (the fact-check it claims to
operationalize). It does not quietly reintroduce any debunked claim (B6-as-primary-axis stays
dropped; the refuted remoteness-mediates-Stage-1 finding is cited, not contradicted) and does not
invent a new unverified "already computed" claim of its own for the death-attribution axis (which
genuinely is already computed and local, confirmed against `output/LIVESTOCK_DEATHS_ATTRIBUTION.md`
and the live `deaths_per_paddock_2026-09-07_SENSITIVE.csv`). It does, however, make one new
"already-local, no new pull" claim about the remoteness composite that does not fully survive
verification — see Feasibility Finding 2 below. This is a scope/completeness gap, not
reintroduced drift.

## Feasibility — Detailed Findings (verified against files, not the proposal's word)

**Finding 1 — `run_mortality_models.py` will not "re-run... exactly as published" as literally
described.** The script hardcodes `DATA = Path("output/experiment/data")` (`src/agriwebb/run_mortality_models.py:35`)
and reads `DATA / "analysis_table.parquet"` (`run_mortality_models.py:116`). That file — and
`features.gpkg`, which the R035-R037 infrastructure-distance script also needs — no longer live in
`output/experiment/data/`; they exist only under
`output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/`, because the live
`output/experiment/data/` directory was repurposed for the Biomass investigation (it now holds
`cibo_tsdm_v3_beta.parquet`, `paddock_load_histories_beta.parquet`, etc. — confirmed by `ls -la`
on both directories). Running the script today, from the path it hardcodes, throws
`FileNotFoundError`. The proposal's Complexity Budget states this script is "Frozen/reused as-is"
with only an extraction addition and "No re-specification" — that is false as the repo currently
stands; a path fix (restore the archived files, or repoint `DATA`) is a required, currently
unbudgeted third code change. **By contrast, `run_b04_contamination_battery.py`'s inputs
(`cibo_tsdm_v3_beta.parquet`, `farm_monthly_spei.parquet`, `paddock_load_histories_beta.parquet`,
all live; `cover_canopy_height_v2_interior.csv`, already hardcoded to the archive path at line 35;
`beta_records_2026-08-26.csv` on `/g/data`) are all present and this script is genuinely
runnable as-is** — the feasibility problem is asymmetric across the two "frozen" scripts, and the
proposal treats them identically.

**Finding 2 — the remoteness/monitoring composite is less complete, and less safely joinable, than
"already-local... not a new pull" implies.**
- Terrain (`/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_paddock_terrain_2026-08-26.csv`,
  `ENCRYPTED_PADDOCK_ID_HEX` column): covers 9,279/9,283 paddocks, genuinely near-complete — but
  its ID column is **uppercase** hex (`CED648...`) while every other pipeline's ID space is
  lowercase (`0010dc...`, confirmed in `features.gpkg`, `cibo_tsdm_v3_beta.parquet`,
  `deaths_per_paddock_*.csv`). Verified directly: joining without `.str.lower()` normalization
  returns **0** matching rows; with it, 6,790. This is a silent-failure landmine — a naive merge
  does not error, it just produces an all-null terrain block — and the proposal's Method section
  does not mention case normalization anywhere.
- Infrastructure distance
  (`output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/infrastructure_distance.csv`,
  produced by `src/agriwebb/test_infrastructure_confound.py`): covers only **3,115 of 9,283**
  paddocks (33.5%), because the script that built it (`test_infrastructure_confound.py` lines
  56-65) restricted output to `g["in_analysis"] & g["dist_infra_m"].notna()` — i.e., it inherits
  Stage 1's `in_analysis` filter *and* requires the paddock's property to have at least one
  same-property non-grazing/yard paddock to measure distance to (only 80/166 properties qualify).
  This is not a full-cohort covariate the way `cover_pp10` or `BETA_PADDOCK_TERRAIN` are; the
  proposal's phrasing ("infrastructure-distance measures the archive already computed... not a new
  pull") is technically true but omits that this specific input will shrink the secondary
  (remoteness-composite) test's usable N well below the primary test's, which the next finding
  quantifies.

**Finding 3 — the proposal's stated "biggest open risk" (usable N) is directly computable from
files already on disk, and was not computed.** I built the exact ID sets the primary 3-axis test
needs and intersected them directly (conda env `/g/data/xe2/cb8590/miniconda/envs/shelterbelts`,
pandas 3.0.5 / geopandas 1.1.4):

| Axis | Source file | N paddocks |
|---|---|---|
| Stage 1 `in_analysis` | `output/archive/.../experiment/data/features.gpkg` | 3,985 |
| Biomass BARE-band panel (`mean_bare` non-null, `valid_frac`≥0.8) | `output/experiment/data/cibo_tsdm_v3_beta.parquet`, rebuilt via `run_b04_contamination_battery.py`'s own `build_panel()` logic | 8,856 |
| Death attribution, ≥1 death | `deaths_per_paddock_2026-09-07_SENSITIVE.csv` (freshest) | 2,921 |
| Terrain coverage | `beta_paddock_terrain_2026-08-26.csv` | 9,279 |
| Infra-distance, non-null | `infrastructure_distance.csv` | 3,115 |

**3-way primary join (Stage1 ∩ Biomass-BARE ∩ Death≥1) = 2,338 paddocks.** Adding terrain barely
changes this (2,337). Restricting further to non-null infra-distance (needed for the
remoteness-composite secondary test) drops it to **1,883**. Both numbers are healthy, workable
sample sizes for a correlation/partial-correlation design — this triangulation is *not*
underpowered. The proposal should report these two numbers explicitly rather than deferring N as
"genuinely unknown until measured" (Failure Modes, Highest-risk assumptions) — the risk is real in
principle but was resolvable with the files already in hand, and resolving it in the proposal
itself would have been better evidence for Feasibility than deferring it.

**Finding 4 — pyfixest's extraction API is real and works.** Verified in the `shelterbelts` conda
env (pyfixest 0.60.0): `.resid()` and `.fixef()` are both implemented and run correctly on a
`fepois` fit. The "cheap extraction, no re-fit needed beyond a correctness check" framing is
technically sound for Biomass. One implementation note the proposal should add: `.resid()`'s
returned array must be aligned back to `ENCRYPTED_PADDOCK_ID` via the fitted model's retained row
index (pyfixest can drop rows for singleton fixed effects/collinearity), not assumed to match the
input dataframe's row order unconditionally.

## Statistical Soundness of the Three-Axis Correlation (Validation Focus detail)

Directly measured the disagreement-rate axis's distribution on the ≥1-death subset (N=2,921,
`deaths_per_paddock_2026-09-07_SENSITIVE.csv`):
- **70.5%** of paddocks have `deaths_head_disagree / deaths_head` exactly **0.00**; **4.4%** are
  exactly **1.00** — a severe zero/one mass-point, not a smoothly distributed [0,1] rate.
- **33.6%** of paddocks have `deaths_head` ≤ 2 (median = 6), so for a third of the sample the
  "rate" can only take a few coarse values (0, 0.5, 1) and is a highly noisy estimate of whatever
  latent "artefact strength" it's meant to proxy — a paddock with 1 death is not comparably
  informative to one with 500.

The proposal's Claim C1 baseline lists "pairwise Pearson/Spearman correlations" without choosing
one as primary or addressing this distribution. A plain Pearson correlation will be distorted by
the mass points; a plain Spearman correlation on a variable that is 70% tied at one value degrades
toward comparing "any disagreement vs. none" rather than a genuine rank correlation, and neither
approach accounts for the fact that `deaths_head` (already on the same file) is a natural inverse-
variance weight the design does not use. This is a concrete, fixable gap, not a fatal flaw — but
it needs a stated resolution (e.g., weighted correlation using `deaths_head` as weights, and/or a
stated sensitivity restriction to paddocks with `deaths_head` ≥ some minimum, reported alongside
the full-sample result) before the α=0.05 significance criterion in Claim C1 can be trusted.

## Simplification Opportunities

- `pyfixest.fixef()` yields exactly one scalar per paddock (the paddock fixed effect from the
  paddock+period two-way FE model) with **no aggregation choice** — unlike `.resid()`, which is
  paddock-month grain and forces the "mean vs. most-extreme month" robustness pair the proposal
  already flags as a researcher-degree-of-freedom. Worth a sentence considering whether the
  fixed-effect level itself (paddock's estimated baseline BARE level, net of period effects) is a
  cleaner "artefact strength" proxy than the residual — though note it measures something
  conceptually different (baseline level vs. within-paddock fit quality), so this is a
  "worth stating why residual over FE was chosen," not a mandatory change.

## Modernization Opportunities: NONE

Confirmed no frontier ML primitive is being overlooked — this is genuinely a small tabular
join-and-correlate problem on classical model outputs; nothing in scope benefits from an LLM/VLM/
diffusion/RL-era primitive, and the proposal's own Modern Primitive Usage section correctly says so.

## Ranked, Actionable Fixes

**CRITICAL**
1. Fix `run_mortality_models.py`'s broken data dependency before treating it as "frozen, re-run
   as-is": restore `analysis_table.parquet` (and `features.gpkg`, needed for the R035-R037
   infra-distance covariate) from `output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/`
   into `output/experiment/data/`, or explicitly repoint the script's `DATA` constant for this run
   — and add this as a stated (small, one-line) code change in the Complexity Budget rather than
   leaving the script listed as needing zero changes beyond the extraction edit.
2. Add explicit `ENCRYPTED_PADDOCK_ID` case normalization (`.str.lower()`) as a named join step
   before merging `beta_paddock_terrain_2026-08-26.csv` against any other pipeline's IDs — verified
   a naive join silently returns 0 rows, not an error.
3. Specify the disagreement-rate axis's statistical treatment: commit to either a `deaths_head`-
   weighted correlation or an explicit minimum-death-count sensitivity restriction, and state
   Pearson vs. Spearman as primary (not both, unresolved) given the measured 70.5%-at-zero mass
   point.

**IMPORTANT**
4. Replace "N determined empirically... genuinely unknown until measured" with the actual numbers:
   primary 3-axis join N = 2,338 paddocks; remoteness-composite secondary-test N ≈ 1,883 (bounded
   by infra-distance coverage). Both are workable; state this instead of treating N as an unresolved
   risk.
5. Disclose that the infrastructure-distance component of the remoteness composite covers only
   3,115/9,283 paddocks (33.5%), restricted to Stage 1's `in_analysis` subset on properties with a
   mapped non-grazing/yard paddock — it is not a full-cohort covariate the way `cover_pp10` or
   terrain are. State whether the remoteness composite will (a) use terrain alone where
   infra-distance is missing, or (b) restrict the secondary test to the smaller joint-coverage set.
6. Note in the Method that `.resid()`'s output must be realigned to `ENCRYPTED_PADDOCK_ID` via the
   fitted pyfixest model's retained index, not assumed to match input row order (pyfixest can drop
   rows for singleton FE/collinearity).

**MINOR**
7. Consider stating explicitly why the Biomass axis uses the FE *residual* (needing an aggregation
   choice) rather than the FE *level* (`fixef()`, one value per paddock, no aggregation needed) —
   both are defensible, but the choice should be a stated design decision, not left implicit.
