# Idea Review Report — Livestock Deaths, Idea 2 (Three-Pipeline Triangulation)

**Run 2026-09-07**, as the independent fact-check requested for `output/IDEA_REPORT_LIVESTOCK_DEATHS.md`'s
Idea 2 ("Triangulate across this project's three independently-gated 'wrong-signed cover'
findings"). No Codex MCP configured in this environment; run the same way this project's
established fallback already worked once — by re-deriving every load-bearing claim directly from
source files (code, parquet/CSV headers, and actual row content), not from the idea report's or
any prior document's own framing — matching `output/IDEA_REVIEW_REPORT_LIVESTOCK_DEATHS.md`'s
process and rigor for Idea 1.

## Verdict: REVISE

Idea 2's central hypothesis (a shared latent "poorly-monitored / remote / heavily-treed paddock"
type explaining three independently-gated wrong-signed cover findings) is a legitimate, still-open
question, and one part of its stated risk assessment is actually *better* than claimed — the
paddock-ID reconciliation Idea 2 flags as its "main cost" turns out to be a non-issue. But the
idea's core feasibility claim — *"all three [per-paddock artefact/residual measures] are already
computed and local, no new pull"* (`IDEA_REPORT_LIVESTOCK_DEATHS.md` line 153) — is **false** for
three of the four inputs it needs. Only the death-attribution disagreement flag is genuinely
already computed and saved per-paddock. Stage 1, B6, and Biomass each have only *aggregate*
regression output on disk; no per-paddock residual, contribution, or leverage measure has ever
been written to a file for any of them. Worse, for B6 specifically, the thing Idea 2 asks for — "B6's
per-paddock contribution to the `chill×cover` fit" — is not just missing, it is close to a
category error as literally specified: see Finding 2 below. This idea should not go to
`refine-research`/`experiment-design` as currently written; it needs the scope changes in "What
should change."

## The single most important finding

**None of Stage 1, B6, or Biomass has ever saved a per-paddock artefact/residual/contribution
measure to any file. All three per-paddock quantities Idea 2 treats as "already computed" would
have to be newly written, and for B6 the natural way to write it produces a quantity that is
mechanically close to a rescaled function of the paddock's own cover value — which would make
"does it correlate with cover" close to tautological, not an independent triangulation signal.**

This mirrors the failure pattern `IDEA_REVIEW_REPORT_LIVESTOCK_DEATHS.md` found in Idea 1 (an
"already done/already local" claim that doesn't survive checking the actual files) — milder in one
respect (no wasted Snowflake pull is at stake; everything is local), but structurally similar: real
work described as already finished turns out not to exist, and in B6's case the proposed
replacement work has its own internal problem, not just an availability gap.

## 1. Do per-paddock artefact-strength values actually exist?

### 1a. Stage 1 — NOT saved. A per-paddock residual is computed transiently, then discarded.

`src/agriwebb/run_mortality_models.py` is Stage 1's regression script (R004–R031, confirmed via
`output/archive/.../experiment/EXPERIMENT_LOG.md` line 39: `Command: python
src/agriwebb/run_mortality_models.py`). Its R019 spatial-validity check computes exactly the kind
of quantity Idea 2 wants — a per-observation (per-paddock) GLM residual:

```python
# lines 224-234
for tag, mres, ddf in (("no_FE", fit(A, BASE, family="nb", fe=False, label="")[1], A),
                       ("with_FE", primary[1], primary[2])):
    pts = np.c_[ddf["LONGITUDE"].values, ddf["LATITUDE"].values]
    w = libpysal.weights.KNN(pts, k=8)
    w.transform = "r"
    mi = Moran(mres.resid_deviance, w, permutations=999)
    mor[tag] = {"I": float(mi.I), "EI": float(mi.EI), "p_sim": float(mi.p_sim), "n": int(len(pts))}
extra["R019_residual_moran"] = mor
```

`mres.resid_deviance` is a per-paddock residual array — but it is fed straight into Moran's *I*
and only the aggregate statistic (`I`, `EI`, `p_sim`, `n`) is kept; the array itself is never
written to disk. `regression_coefficients.csv` (one row per run, `R004`…`R031`) and `metrics.json`
(R019 Moran's I, R020's cross-property min/max/median leave-one-**property**-out RR, R022/R023's
MAUP sweep, R024's clustering-epsilon sweep) are exhaustively aggregate — confirmed by reading the
full script: every `extra[...]` and `results.append(...)` call in the file writes a scalar or a
short cross-run table, never a per-row array. `dose_response.csv` is per cover-**quintile** (5
rows), not per paddock. No `leverage`, `residual`, `influence`, `dfbeta`, or `cook` hit anywhere
in the archive's `.py`/`.md` files (`grep -rniE` returned nothing).

**Verdict**: a per-paddock residual is a coherent, cheaply-derivable quantity here (it is
*already computed in memory* by the existing script, just never saved) — but it does not exist as
a file today. Producing it needs a small, local, no-new-pull code change (save `mres.resid_deviance`
alongside `PADDOCK_ID` instead of discarding it), not a re-derivation from scratch. This is the
most "almost true" of the three "already computed" claims.

### 1b. B6 — NOT saved, and a coherent per-paddock version is a live design problem, not just a missing file.

`src/agriwebb/run_coldstress_casecrossover.py`'s `clogit()` (lines 78-95) returns only
term-level coefficients (`coef`, `se`, `OR`, `p`) for the whole panel; `coldstress_results.json`
(confirmed by reading it directly) contains nothing but these aggregate numbers for R042-R048.
`casecrossover_panel.parquet` carries the raw case/control rows (`PADDOCK_ID`, `cover`, `chill_3d`,
`case`) but no residual, score, or leverage column for any row.

More importantly, verify whether a "per-paddock contribution to the interaction" is even a
coherent quantity for this specific design, per the task's instruction to check for a category
error:

- Strata are per **death record** (`stratum": r.RECORD_ID`, line 70), not per paddock. A paddock
  can supply several strata (several death events over time).
- `cover` is a paddock-level constant. Inside a stratum, `chill_x_cover = chill_z(date) *
  cover_c(paddock)` (line 150) — i.e., for every row belonging to a given paddock's strata, the
  interaction term is that paddock's fixed `cover_c` value multiplying a day-varying `chill_z`.
  A paddock's aggregate contribution to this term's score (the same per-cluster score sum the
  script already computes internally to build the cluster-robust SE at line 84, then discards) is
  therefore mechanically scaled by that paddock's own `cover_c` — **a paddock with high |cover_c|
  will show a large "contribution" whether or not anything unusual is happening in its data,
  simply because the interaction term is defined as a multiple of its cover value.** Correlating
  that quantity against `cover_pp10` would be close to structurally guaranteed to find a
  correlation, which is not the independent triangulation signal Idea 2 wants — it would mostly be
  measuring the tautology "paddocks with more extreme cover have larger cover-scaled terms."
- The statistically honest way to build a per-paddock influence measure here is a leave-one-paddock-out
  refit of the `chill_x_cover` OR (a DFBETA-style diagnostic, the same idea Stage 1's own R020 already
  uses at the property level) — conceptually sound, but **not built anywhere**, and expensive: it
  would mean refitting the conditional logit (7,033 strata, `analysis_paddocks: 1791` per
  `coldstress_results.json`) once per held-out paddock.
- Even if built, reliability would be extremely uneven: I measured the strata-per-paddock
  distribution directly from `casecrossover_panel.parquet` — median 2 strata/paddock, and
  **684 of 1,791 paddocks (38%) have exactly one death stratum**. A LOO shift computed from a
  single-stratum paddock is essentially just that one death's chill exposure relative to its own
  matched controls — a very noisy, single-observation quantity, not a stable "artefact strength."

**Verdict**: this is the weakest of the three axes. It fails on availability (nothing saved) *and*
on design (the natural way to compute it is near-tautological with cover; the statistically
correct alternative is expensive and would be unreliable for over a third of the panel). This is
also the sharpest instance of this project's own "FE-interaction lesson" (paddock FE/case-crossover
protects a *level* term's confounders, not an *interaction* term's) extended one step further:
decomposing an already-fragile, non-level interaction estimate back down to individual paddocks
inherits that fragility, and in this design specifically inherits a mechanical confound with cover
itself.

### 1c. Biomass — NOT saved. Only aggregate PPML/OLS coefficients exist.

`src/agriwebb/run_b04_contamination_battery.py`'s `fit_pair()` (lines 98-118) fits
`pyfixest.fepois`/`feols` with `| ENCRYPTED_PADDOCK_ID + period` fixed effects, but only extracts
the `cover_pp10:drought` interaction coefficient (`mp.coef()["cover_pp10:drought"]`, etc.) — it
never calls a fixed-effects-extraction or residual method. I read `b0_4_contamination_battery.json`
directly: every block (`a_ppml_vs_levels`, `b_mechanism_impossible_stratum`,
`c_fractional_cover_bands.{BARE,GREEN,NON_GREEN}`) is a whole-panel or whole-stratum aggregate
(`n_obs`, `n_paddocks`, `n_properties`, `coef`, `se`, `p`) — e.g. the BARE-band check is one
coefficient (`coef: -0.017`, `p: 8.7e-05`) over 384,369 paddock-months / 6,451 paddocks, not a
per-paddock residual. `output/experiment/data/` and `output/experiment/scripts/` were searched
fully for any other candidate file; two per-paddock CSVs do exist
(`r020_farfield_loo.csv`, 24 rows; `r021_direction_validation_per_paddock.csv`, 30 rows), but both
are from the *unrelated* Revision 3 directional-shelter/far-field-shadow validation
(`src/agriwebb/run_c1prime_directional_battery.py` family), not from B0.4's BARE-band contamination
check, and their N (24-30) is far too small to serve Idea 2's purpose regardless.

**Verdict**: like Stage 1, this is a real, coherent, cheaply-derivable-with-no-new-pull quantity
(pyfixest's fixed-effect/residual extraction is a standard, supported operation on an already-fitted
model) — but, again, it does not exist as a file today, contrary to the idea report's claim.

### 1d. Death attribution — confirmed genuinely already computed and local.

Read `deaths_per_paddock_2026-08-26_SENSITIVE.csv` directly
(`/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb/`): 9,283 rows × 26 columns, including
`PADDOCK_ID`, `ENCRYPTED_PADDOCK_ID`, `deaths_head_agree`, `deaths_head_disagree`,
`deaths_head_single_source`, `deaths_head`, `status`. This matches
`output/LIVESTOCK_DEATHS_ATTRIBUTION.md`'s description exactly. This is the one axis of the four
that is genuinely, verifiably already computed, per-paddock, and local — no caveats.

**Summary of Finding 1**: 1 of 4 claimed "already computed" inputs actually exists as described;
the other 3 require new (if cheap, no-new-pull) code, and one of those three (B6) has a design
problem beyond mere absence.

## 2. Paddock-universe / ID-convention overlap — better than Idea 2 claims, not worse

Idea 2 lists this as its main *risk*: *"the main cost is careful paddock-ID reconciliation across
three pipelines built at different times with different paddock-ID conventions (a real but bounded
engineering cost, not a data availability problem)"* (`IDEA_REPORT_LIVESTOCK_DEATHS.md` lines
171-173). I checked this directly rather than accepting the framing, and it is **not** a real cost:
all four pipelines already key on the same ID space.

- `output/archive/.../experiment/data/features.gpkg` (Stage 1 and B6's shared paddock-attribute
  table): queried the `paddocks` table directly via `sqlite3` — its `PADDOCK_ID` column is a
  64-character lowercase hex string (e.g. `0010dc865928e1ebfca18b2cd706b539adb740b19b2206e25cdb...`),
  i.e. it **is** `ENCRYPTED_PADDOCK_ID`, not a raw/UUID paddock ID.
- `output/experiment/data/cibo_tsdm_v3_beta.parquet` (Biomass): `ENCRYPTED_PADDOCK_ID`, same
  format, lower-cased in `run_b04_contamination_battery.py` line 47.
- `deaths_per_paddock_2026-08-26_SENSITIVE.csv` (death attribution): carries both the raw
  `PADDOCK_ID` (a UUID, e.g. `<paddock-id>`) **and**
  `ENCRYPTED_PADDOCK_ID` (64-hex-char, matching the other two pipelines' ID space directly).

Measured overlaps by loading all four files and intersecting the ID sets:

| Pair | N₁ | N₂ | Overlap |
|---|---|---|---|
| Stage 1 (all paddocks, `features.gpkg`) ∩ Biomass panel | 6,792 | 8,944 | **6,767** (99.6% of Stage 1) |
| Stage 1 (`in_analysis` subset) ∩ Biomass panel | 3,985 | 8,944 | 3,965 |
| B6 case-crossover panel ∩ Biomass panel | 1,791 | 8,944 | **1,780** (99.4% of B6) |
| Stage 1 (`in_analysis`) ∩ Death attribution (≥1 death) | 3,985 | 2,921 | 2,359 |
| B6 panel ∩ Death attribution (≥1 death) | 1,791 | 2,921 | 1,790 (99.9% of B6, as expected — B6's own panel is built from death records) |
| Biomass panel ∩ Death attribution (≥1 death) | 8,944 | 2,921 | 2,886 |
| **4-way: Stage1(`in_analysis`) ∩ B6-panel ∩ Biomass ∩ Death(≥1)** | — | — | **1,544** |
| 3-way: Stage1(`in_analysis`) ∩ B6-panel ∩ Biomass (no death filter) | — | — | 1,545 |

**Verdict**: the join is essentially free — a plain hex-string merge with ~99% overlap wherever the
underlying populations should overlap at all. Idea 2's stated risk is inverted: ID reconciliation
is not the bottleneck, so this line item should be removed from its risk/feasibility section, and
the actual bottleneck (Finding 1 and Finding 4) should replace it.

## 3. Has this triangulation, or its ingredients, already been attempted or ruled out?

Not the three-pipeline correlation itself — that framing is new. But **the specific "remoteness"
axis Idea 2 proposes as an alternative explanation has already been tested twice, directly, against
the Stage 1 association it's meant to help explain, and refuted both times**:

- `EXPERIMENT_RESULT_STAGE2.md` R035-R037 (`output/archive/.../experiment/EXPERIMENT_RESULT_STAGE2.md`
  lines 64-67): distance from infrastructure/property-core tested as a mediator of the Stage 1
  cover-mortality coefficient — adding it barely moves the coefficient (1.211 → 1.222 → 1.207 →
  1.216 across specifications) and mortality itself doesn't fall with distance (R036: RR 0.991,
  p=0.86). Verdict table: *"Infrastructure proximity explains the Stage 1 association | ❌ Refuted"*.
- `EXPERIMENT_RESULT_STAGE3.md` R053-R055 (lines 78-80): terrain slope/relief similarly tested and
  refuted as a mediator (adding all six terrain covariates: 1.187 → 1.238, essentially unchanged).
  Verdict table (line 119): *"Within-paddock terrain (Stage 2's leading candidate) | ❌ refuted"*.
  The archive's own closing words (line 123): *"The association is real, robust, and unexplained.
  It concentrates in back paddocks and on steep ground, but neither of those measures mediates
  it."*

This is a real prior against "remoteness" as a full explanation, at least for the Stage 1 piece
specifically — it was tested directly, twice, and did not explain the effect away. It does not
kill Idea 2 (B6 and Biomass have never had a remoteness covariate tested against them the way
Stage 1 has, and B6's own docstring notes distance-from-homestead is differenced out by design
inside the case-crossover, so a cross-paddock remoteness test is genuinely new for B6/Biomass) —
but Idea 2 as written does not cite R035-R037/R053-R055 at all, and should, since it is proposing
to re-open a candidate explanation Stage 1 already spent two dedicated confound-hunt rounds
falsifying for exactly the outcome half of this triangulation.

No other document (`output/IDEA_REPORT.md`'s eliminated-ideas table, `output/EXPERIMENT_TRACKER.md`,
`output/EXPERIMENT_RESULT.md`'s interpretation sections) frames a "shared confound across
pipelines"/"three failures wearing one face" hypothesis — that part of Idea 2 is genuinely new.

## 4. Statistical/design sanity check

- **Sample size after doing this properly is smaller than the raw overlap suggests.** The 1,544-
  1,556 paddock ID-overlap (Finding 2) is an upper bound on usable N, not the real one. B6's
  per-paddock quantity (once built) would be unreliable for the 684/1,791 paddocks (38%) with only
  one death stratum; Stage 1's `in_analysis` sample (3,985) already excludes many low-information
  paddocks by construction; Biomass's B0.4 panel (6,451) is built at paddock-month grain, so its
  per-paddock residual would need explicit aggregation with its own weighting choice (mean
  residual? most-extreme month? — undecided, and the choice matters for what "artefact strength"
  even means for that axis).
- **The chill×cover axis has a structural circularity risk, not just a power problem** (Finding
  1b): a naive per-paddock "contribution to the interaction" is mechanically a function of that
  paddock's own cover value. Any positive correlation Idea 2 might report between this axis and
  cover would need to rule out that it is measuring the definition of the term rather than a
  behavioural signal — this needs to be solved by design (leave-one-paddock-out refits, not score
  decomposition) before the test means anything, not noted as a caveat after the fact.
- **This project's own "FE-interaction lesson"** (paddock FE/case-crossover protects a level term's
  confounders, not an interaction term's — already demonstrated on this exact model, B6) extends
  cleanly to Idea 2's ask: trying to further decompose that already-fragile interaction into
  per-paddock pieces does not get around the lesson, it compounds it — you are now asking for
  paddock-level identification from a design explicitly built to remove paddock-level
  identification for everything except the interaction as a whole.
- **Stage 1 and Biomass residuals are comparatively sound** as ordinary GLM/FE residuals (genuine
  outlier/leverage diagnostics, not interaction-term score contributions) — a 2-axis correlation
  (Stage 1 residual × Biomass BARE residual, both newly extracted, both structurally honest) plus
  the already-real death-attribution disagreement rate as a 3rd axis is a much better-posed test
  than folding in B6's axis in its currently-proposed form.

## What should change

1. **Drop the "already computed and local" framing.** State plainly that 3 of 4 inputs require new
   (small, local, zero-Snowflake-pull) code: (a) save `mres.resid_deviance` + `PADDOCK_ID` from
   `run_mortality_models.py`'s existing R019 fit instead of discarding it; (c) call pyfixest's
   fixed-effect/residual extraction on the already-fitted `run_b04_contamination_battery.py` BARE
   model and save it per `ENCRYPTED_PADDOCK_ID`. Both are genuinely cheap — the model fits already
   exist, only the "save this array instead of throwing it away" step is missing.
2. **Either fix or drop the B6 axis.** Do not correlate a naive per-paddock score/interaction
   "contribution" against cover — it is close to tautological by construction. If B6 is kept, it
   must be a leave-one-paddock-out DFBETA-style refit of the `chill×cover` OR (mirroring Stage 1's
   own R020 design), explicitly restricted to or down-weighted for paddocks with enough strata to
   be informative (e.g. ≥3, which drops well under half the 1,791-paddock panel per the measured
   distribution), and reported with that restriction stated up front, not discovered post hoc. If
   this is judged too expensive or still too noisy after restriction, drop B6 from the primary
   triangulation and keep it only as a qualitative discussion point.
3. **Remove "paddock-ID reconciliation" from the risk list** — replace it with the two real risks
   above (missing per-paddock files; B6's structural circularity/reliability problem).
4. **Cite and engage with R035-R037 and R053-R055** before proposing remoteness as a fresh
   candidate axis — Stage 1's own association already survived two direct remoteness-proxy
   controls unchanged. Idea 2 should state explicitly what a positive triangulation result would
   need to show that these two already-refuted mediation tests didn't.
5. **A narrower, defensible version of Idea 2** that survives all of the above: correlate (i)
   Stage 1's per-paddock GLM residual (newly saved from the existing R019 fit), (ii) Biomass's
   per-paddock BARE-band FE/residual (newly saved from the existing B0.4(c) fit), and (iii) the
   death-attribution disagreement rate (already local) — three genuinely comparable, per-paddock
   outlier/data-quality-style measures, joined on the shared `ENCRYPTED_PADDOCK_ID` space (Finding
   2, no reconciliation cost) — and report B6 only as a separate, clearly-caveated LOO/DFBETA
   robustness note rather than a fourth co-equal input to the main correlation.

## Recommendation

Do not send Idea 2 to `refine-research`/`experiment-design` as currently scoped. The question is
real and worth pursuing, the zero-new-pull framing is directionally right (no Duo/Snowflake session
needed), and the ID-join risk it worried about isn't real — but "already computed" needs to become
"needs ~2 small script additions plus one redesigned diagnostic for B6, or B6 dropped to a
robustness note," and the remoteness framing needs to engage with R035-R037/R053-R055 rather than
treat that ground as unexplored.
