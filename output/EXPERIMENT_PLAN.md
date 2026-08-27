# Experiment Plan — Tree Cover and Pasture Biomass

**Problem**: Does paddock-level tree cover affect satellite-derived pasture biomass (TSDM) on
AgriWebb beta farms, and does a richer, mechanism-specific characterization of that cover (linear
shelterbelt vs. remnant bush; wind-direction sheltered fraction) help explain the archived
investigation's still-unexplained positive (wrong-signed) cover-mortality association?
**Method Thesis**: A within-property/paddock fixed-effects design against satellite TSDM isolates
the shelter-vs-competition question from the geography/management confounds that a pooled
comparison would introduce — the same design logic the archived mortality investigation used,
applied to a new, more directly agronomic outcome.
**Date**: 2026-08-27
**Upstream**: `output/LIT_REVIEW_REPORT.md` (gap analysis, score 8.75/10), `output/IDEA_REPORT.md`
(14+1 ideas, ranked and corrected after user review — read both in full; not re-derived here).
**Skipped stage, noted transparently**: this went `lit-review` → `generate-idea` → (user picks
biomass) → `experiment-design` directly, without a `refine-research`/`FINAL_PROPOSAL.md` pass —
consistent with the user's explicit restart-from-lit-review direction. No `FINAL_PROPOSAL.md`
exists to check thresholds against; every numeric threshold below is this plan's own proposed
default, flagged for the user's review rather than treated as settled (see Risks).
**Adaptation note**: no GPU/frontier-ML component is central to this design (classical
fixed-effects regression + remote-sensing zonal extraction) — the frontier-necessity check is
skipped by design, per the skill's own instruction to do so explicitly rather than force one.

---

## Correction to this plan's own brief

The handoff into this skill claimed no new Snowflake pull was needed for Ideas A–G/M. **That is
wrong for the one table everything depends on.** `PADDOCK_SOURCE.CIBO_HISTORICAL_TSDM_80X80_V3`
has only been **schema-probed and 5-row-sampled** (`output/data-scoping/`), never bulk-pulled.
SILO climate (`/g/data/xe2/datasets/Climate_SILO`) and the national shelter-category rasters
(`/scratch/xe2/cb8590/gch_v2_ag_indices/`) genuinely are already local — that part stands. But
**Block 0 below has to start with a real pull**, chunked and filtered locally exactly like
`PADDOCK_LOAD_HISTORIES` and `AW_PADDOCKS_CLIMATE` were (WHERE cannot push down for these views —
`output/archive/2026-08-27_shelterbelt-mortality-stage1-5/LIVESTOCK_DEATHS.md`), and it needs one
more Duo push. 373M rows nationally is the same order of magnitude as the successfully-handled
`PADDOCK_LOAD_HISTORIES` pull (17.8 GB, 2.5M beta-cohort rows after filtering), so this is a known,
tractable pattern, not a new risk class.

---

## Claim Map

| Claim | Why It Matters | Minimum Convincing Evidence | Linked Blocks |
|---|---|---|---|
| **C1 (primary)** — Within a property/paddock, tree cover has a real, signed, measurable association with satellite-derived pasture biomass | This is the first-stage mechanism the whole shelterbelt-mortality story needs; nobody has tested it at this scale (paddock-level, national, multi-year) | Signed effect that (a) is not a satellite-retrieval artefact, (b) is directionally consistent across ≥2 of {total, dry} TSDM with green allowed to diverge per the known measurement trap, (c) survives a grazing-pressure-free (destocked) subsample, (d) beats a permutation/placebo null, stated in kg DM/ha not just a p-value | B0, B1, B2 |
| **C2 (supporting)** — A mechanism-specific tree-cover characterization (linear shelterbelt vs. remnant bush; wind-sheltered fraction) explains the biomass (and archived mortality) signal better than the crude `cover_pp10` fraction | Directly tests whether the archived investigation's covariate was a sufficient statistic, and is the best remaining lead on its unexplained puzzle | Linear/sheltered covariates show nonzero incremental explanatory power (partial R²/AIC) over `cover_pp10` in a horse-race; re-fit of the archived mortality model shows the wrong-signed coefficient concentrating in one sub-covariate | B3, B4 |
| **A1 (anti-claim)** — Any cover→TSDM association is a satellite-retrieval artefact (canopy pixels misread as biomass or bare ground), not a real pasture effect | Tree canopy and pasture look different to an 80 m optical/radar-derived product in ways that could masquerade as an agronomic result | Cover effect must be absent from, or clearly distinguishable from, the BARE/valid-pixel-count/seasonal-amplitude diagnostic in B0 | B0 |
| **A2 (anti-claim)** — Any cover→TSDM association is a grazing-management artefact (treed paddocks stocked/used differently), not a physical growth effect | Cover could correlate with how a paddock is used, not what it grows | Effect must survive the destocked-paddock-only (zero grazing pressure) subsample in B1 | B1 |

**Not claimed.** No causal claim beyond the paddock-FE drought interaction's natural-experiment
logic (B2); everything else is "associated with," matching the archived investigation's own
discipline on this point.

---

## Paper Storyline

- **Main paper must prove**: C1 survives the contamination check and the grazing-pressure-free
  subsample (B0, B1); the effect is climate-gated in the direction the global meta-analytic
  literature predicts (B2); C2's richer covariates outperform the crude fraction and at least
  partially re-explain the archived mortality puzzle (B3, B4).
- **Appendix can support**: the height-scaled exposure elegance check (B5); phenology/timing,
  pasture-stability, within-year heat-gating follow-ons (Ideas H/I/J) if bandwidth allows.
- **Experiments intentionally cut**:
  - *Formal mediation (Idea K)* — deferred, not cut: only meaningful once B1–B4 produce a signed
    effect worth mediating, and the archived investigation's own recording-delay work already
    flagged mortality-event date alignment as uncertain. Revisit after B4.
  - *Apparent-area overstocking (Idea L)* — the mortality-linked half needs species-specific
    stocking data already confirmed (Stage 5) to be a crippled single-year (Jan–Sep 2021)
    snapshot. Cut for this round; the ungated descriptive half (`PADDOCK_LOAD_HISTORIES` head
    count vs. cover, no species split) can ride along cheaply in B1 if time allows.
  - *Sentinel-2 downscaling (Idea N)* — cut unless B5 shows the height-scaled exposure idea is
    worth extending to shorter shelterbelts; treated as an enabling sub-project, not a standalone
    deliverable.
  - *GWR/MGWR, alternative spatial weight matrices* — skipped per this skill's own spatial-gating
    guidance: the hypothesis is paddock-scale and mechanism-level, not about spatially varying
    coefficients, and property/paddock FE already absorbs regional variation. Revisit only if B0's
    residual diagnostics show strong spatial structure FE doesn't absorb.

---

## Experiment Blocks

### Block 0: Data Pull, Sanity, and Measurement-Validity Gate — `MUST-RUN`
- **Claim tested**: protects A1 and the entire claim map; nothing downstream is trustworthy
  without this.
- **Why this block exists**: `CIBO_HISTORICAL_TSDM_80X80_V3` has never been bulk-pulled, and the
  lit review's own green/total sign-reversal caution means the outcome variable's definition has
  to be nailed down before any regression is run.
- **Dataset / task**:
  - **B0.1 Pull**: chunked pull of `CIBO_HISTORICAL_TSDM_80X80_V3` (national, 533,552 paddocks,
    373M rows, 2017-01-05–2026-08-26), filtered locally to the beta cohort's `ENCRYPTED_PADDOCK_ID`
    set post-hoc (WHERE cannot push down, per established pattern). One Duo push. Save raw to
    `/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb/cibo_historical_tsdm_80x80_v3_<date>.csv`,
    mirroring the existing `pull_missing_tables.py` convention.
  - **B0.2 Quality filter**: drop paddock-months below a valid-pixel-count threshold (propose
    ≥80% of the paddock's 80 m cells valid — flagged for user confirmation, see Risks).
  - **B0.3 Contamination diagnostic (Idea A)**: regress `BARE`, valid-pixel-count, and `TSDM` on
    `cover_pp10` (property FE); decompose each paddock's monthly series into mean level and
    seasonal amplitude, regress both on cover separately.
  - **B0.4 Green/dry/total triptych + placebo (Idea B)**: three property-FE spline models
    (TOTAL/GREEN/DRY TSDM ~ cover_pp10 + log_area + terrain), each run once for real and once
    against a within-property-permuted placebo cover covariate.
- **Compared systems**: real cover vs. permuted-placebo cover (the null-effect benchmark); TOTAL
  vs. GREEN vs. DRY as three parallel outcome definitions.
- **Metrics**: kg DM/ha per 10 pp cover (not just p-value, given N≈low millions of paddock-months
  will make almost anything "significant"); partial R² of cover vs. property FE alone.
- **Setup details**: reuse `run_mortality_models.py`'s two-step estimation pattern
  (`COV = cover_pp10`, property FE, cluster-robust SEs) adapted to a continuous/Gaussian or
  Tobit-style outcome (TSDM is continuous ≥0, not a count — do **not** reuse the NB/Poisson
  offset-count machinery as-is).
- **Success criterion**: A1 is rejected (cover effect ≠ contamination signature) AND at least one
  of TOTAL/DRY shows a real effect (beats placebo) in *some* direction — even a clean, placebo-beating
  null is a valid, publishable Block-0 outcome (matches the Castillo et al. 2020 precedent already
  in the lit review).
- **Failure interpretation**: if B0.3 shows the contamination signature (effect confined to
  intercept, zero on amplitude, tracks BARE/valid-pixel-count), **stop** — the whole direction
  needs the CIBO product's retrieval methodology re-examined before any biomass claim is made.
- **Table / figure target**: Table 1 (three-panel dose-response figure, TOTAL/GREEN/DRY), Table 2
  (contamination diagnostic).
- **Priority**: MUST-RUN.

### Block 1: Main Anchor — Grazing-Pressure-Free Estimate — `MUST-RUN`
- **Claim tested**: C1, specifically ruling out A2.
- **Why this block exists**: removes grazing pressure as a channel entirely by restricting to
  paddock-months with zero recorded stock, using `PADDOCK_LOAD_HISTORIES` (confirmed reliable,
  2009–2026 — unlike `ANIMAL_LOAD_PER_PADDOCK_DAILY`'s crippled 2021-only window).
- **Dataset / split / task**: destocked paddock-months (occupancy-history-derived, reusing Stage
  4/5's `real_atrisk_days.pkl`-style logic) vs. the full grazed+ungrazed panel from Block 0.
- **Compared systems**: destocked-only estimate vs. full-panel estimate — the comparison itself is
  the result, not either estimate alone.
- **Metrics**: same kg DM/ha effect size as B0, reported side by side for the two subsamples.
- **Setup details**: identical model spec to B0.4, subset by destocked-month flag.
- **Success criterion**: destocked-only effect is directionally consistent with the full-panel
  effect (grazing pressure isn't manufacturing or masking the result); a mismatch is itself the
  finding (grazing pressure is a real confound requiring the animal side to interpret cover's
  biomass effect).
- **Failure interpretation**: if destocked paddock-months are too sparse to estimate (possible —
  working farms rest paddocks briefly, not for a full satellite revisit cycle), report as a data
  limitation and fall back to a grazing-intensity covariate instead of a clean subsample.
- **Table / figure target**: Table 3.
- **Priority**: MUST-RUN.

### Block 2: Climate-Gating — Drought/Wet-Period × Cover, Paddock FE — `MUST-RUN`
- **Claim tested**: C1, strongest identification available (paddock FE absorbs every
  time-invariant confounder the archived investigation spent five stages ruling out one at a
  time).
- **Why this block exists**: the drought-buffering mechanism is literature-established at global
  scale (Hernández-Salmerón et al. 2022) but untested at this project's scale; a crossover
  interaction is also a much harder result to explain away than a level effect.
- **Dataset / split / task**: paddock-month panel, `TSDM_it = a_i + b_t + γ·(cover_i ×
  DroughtPeriod_t) + δ·(cover_i × WetPeriod_t) + e_it`, paddock FE (cover drops out, interaction
  is the full estimand). `DroughtPeriod` from SILO's `spei01` (propose SPEI ≤ −1.0, the standard
  McKee et al. moderate-drought threshold — flagged for confirmation, see Risks), continuous
  robustness version using rolling 3-/6-month rainfall anomalies.
- **Data**: `/g/data/xe2/datasets/Climate_SILO/` (`daily_rain`, `max_temp`, `min_temp`, `spei01`,
  1889–2025, already local — extract at paddock centroids via `xarray`, no new pull). **Robustness
  axis, not a settled choice**: also run with BARRA-C2 rainfall (already pulled,
  `/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb/aw_paddocks_climate_2026-08-26.csv` is
  SILO-sourced already — BARRA-C2 daily is `barra_paddock_daily.parquet` from the archived
  investigation) and report whether the interaction sign/magnitude is sensitive to the rainfall
  source, rather than asserting SILO is more accurate a priori.
- **Compared systems**: SILO-defined vs. BARRA-defined drought period, as a robustness pair, not
  a baseline/treatment pair.
- **Metrics**: γ, δ (interaction coefficients) with CI; sign and magnitude compared across the two
  rainfall sources.
- **Success criterion**: γ and δ have opposite signs (the crossover pattern) and the direction
  matches the literature (positive cover×drought, negative-or-null cover×wet).
- **Failure interpretation**: a null interaction is informative too — it would mean the global
  meta-analytic pattern doesn't transfer to this climate/dataset, worth reporting given how
  strong the global evidence is.
- **Table / figure target**: Table 4, Figure 1 (interaction plot).
- **Priority**: MUST-RUN.

### Block 3: Novelty Isolation — Richer Cover Covariates — `MUST-RUN`
- **Claim tested**: C2.
- **Why this block exists**: tests whether `cover_pp10` is a sufficient statistic, and is the best
  remaining lead on the archived investigation's unexplained mortality puzzle.
- **Dataset / split / task**:
  - **B3.1 Linear vs. blocky (Idea E)**: zonal-extract `cover_linear`/`cover_blocky` per paddock
    from the national `linear_categories` product. **Path needs confirmation before this can
    run** — the only located artefact is a by-state/global summary at
    `/scratch/xe2/cb8590/linear_categories_stats/` (dated 2026-05-25); the underlying merged
    national raster's *current* location is unconfirmed and may have been regenerated since
    (the shelter-categories product was regenerated as recently as 2026-08-26). **Do not assume
    the May path is current — verify with the user or a fresh `find` before use.**
  - **B3.2 Wind-sheltered fraction (Idea F)**: zonal-extract `sheltered_frac` from
    `/scratch/xe2/cb8590/gch_v2_ag_indices/indices_default_windmethod/*_merged_shelter_categories.tif`
    (148 tiles, confirmed current 2026-08-26) — this path needs no further confirmation.
  - **B3.3 Horse-race**: `TSDM ~ cover_pp10 + cover_linear + cover_blocky + sheltered_frac +
    property FE` (or nested pairwise if collinear), partial R²/AIC comparison against B0's plain
    `cover_pp10` model.
  - **B3.4 Specification-curve check (Idea G)**: re-fit both the B0 TSDM model and the archived
    mortality model (`run_mortality_models.py`, read-only reuse of the frozen archived code) across
    ~20–40 specifications spanning these covariates and quality/threshold choices; plot the
    distribution of the cover coefficient, annotated by specification.
- **Compared systems**: `cover_pp10` alone vs. richer covariates, on both TSDM and (re-fit) the
  archived mortality outcome.
- **Metrics**: partial R²/AIC deltas; whether the archived mortality model's wrong-signed
  coefficient concentrates in `cover_blocky` and attenuates in `cover_linear`/`sheltered_frac`.
- **Setup details**: this block's mortality re-fit reads the archived investigation's frozen
  analysis table (`output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/`) —
  **read-only reuse**, do not modify archived files.
- **Success criterion**: richer covariates show nonzero incremental value (paper's differentiated
  contribution over a naive replication); bonus if the mortality re-fit shows the sign
  concentrating in one sub-covariate (would close the archived puzzle).
- **Failure interpretation**: if all covariates give statistically indistinguishable coefficients,
  that's a strong robustness result for the archived investigation (retires "your covariate was
  too crude" as an objection) even though it's a less exciting paper outcome — report it as such,
  don't torture the specification search to find a difference.
- **Table / figure target**: Table 5, Figure 2 (specification-curve plot).
- **Priority**: MUST-RUN.

### Block 4: Simplicity/Elegance Check — Height-Scaled Exposure vs. the Simpler Covariates — `NICE-TO-HAVE`
- **Claim tested**: whether Idea M's added complexity (per-paddock dominant shelterbelt height,
  H-banded area composition) buys anything over Block 3's simpler linear/blocky/sheltered-fraction
  covariates — the elegance check the skill's template calls for.
- **Why this block exists**: Idea M is mechanistically well-motivated (the 1H–20H windbreak
  yield-profile literature) but adds real complexity (per-belt height lookup, banding logic); a
  paper should show it's earning its keep, not just include it because it's available.
- **Dataset / split / task**: per-paddock H-banded area shares (0–1H, 1–3H, 3–20H, >20H) using
  `merged_shelter_distances.tif` (confirmed available, same national product as B3.2) and the
  1 m canopy-height data's per-belt dominant height; compare model fit against B3.3's flat
  `sheltered_frac` on the same paddock subset.
- **Compared systems**: H-banded model vs. flat sheltered-fraction model (Block 3).
- **Metrics**: AIC/partial R² delta; restricted to paddocks with tall-enough shelterbelts that the
  20H band isn't sub-pixel (a real subset restriction, not the whole panel — see Idea M's own
  caveat in `IDEA_REPORT.md`).
- **Success criterion**: H-banding beats flat sheltered-fraction on the tall-shelterbelt subset →
  keep the complexity, report it as the refined mechanism. If it doesn't beat the simpler model →
  cut it from the main paper, note in appendix as "tested, not worth the complexity."
- **Failure interpretation**: a null "no better than the simple version" result is itself the
  elegance-check's success condition, not a failure — it means the simpler Block 3 covariates are
  the right level of complexity for the paper.
- **Table / figure target**: Appendix table.
- **Priority**: NICE-TO-HAVE — run only if B3 shows a real effect worth refining and time allows.

---

## Run Order and Milestones

| Milestone | Goal | Runs | Decision Gate | Cost | Risk |
|---|---|---|---|---|---|
| M0 | Pull + sanity | B0.1 (pull), B0.2 (filter), B0.3 (contamination) | STOP if contamination signature found | 1 Duo push + chunked pull (hours) + analysis (hours) | Pull could be as large as `PADDOCK_LOAD_HISTORIES` (17.8 GB) — known-tractable, not a new risk |
| M1 | Baseline biomass effect | B0.4 (triptych+placebo), B1 (destocked) | Proceed only if ≥1 TSDM definition beats placebo | ~1 day | Destocked paddock-months may be too sparse (see B1 failure interpretation) |
| M2 | Causal robustness | B2 (drought interaction, both rainfall sources) | Report regardless of sign — both outcomes are informative | ~1–2 days (data already local) | Narrow `cover_pp10` dose range may limit interaction resolution |
| M3 | Novelty isolation | B3.1–B3.4 | Confirm `linear_categories` path FIRST — do not proceed on an assumed path | ~2–3 days once paths confirmed | `linear_categories` path unconfirmed — **blocking sub-task**, resolve before B3.1 |
| M4 (optional) | Elegance check | B4 | Only if B3 shows a real effect | ~1–2 days | Deprioritize under time pressure — explicitly NICE-TO-HAVE |

**Must-run**: M0, M1, M2, M3 (B3.2 at minimum; B3.1 pending path confirmation).
**Nice-to-have**: M4, and follow-on Ideas H/I/J/K/L/N per `IDEA_REPORT.md`'s sequencing.

---

## Compute and Data Budget

- No GPU-hours — this is CPU-bound statistics and raster zonal extraction on gadi.
- **Data preparation needs**: one new Snowflake pull (CIBO TSDM, one Duo push); SILO extraction
  from already-local NetCDF; zonal joins against already-local national category rasters (path
  confirmation needed for `linear_categories`).
- **Human evaluation needs**: none.
- **Biggest bottleneck**: the `linear_categories` path confirmation (M3) and the CIBO pull's
  actual size once beta-filtered (unknown until run — could be smaller or larger than
  `PADDOCK_LOAD_HISTORIES`'s 2.5M-row post-filter result).

## Risks and Mitigations

- **Risk**: this plan's numeric thresholds (80% valid-pixel-count cutoff, SPEI ≤ −1.0 drought
  definition, ~20–40 specification-curve count) are this plan's own proposed defaults, not drawn
  from a `FINAL_PROPOSAL.md` (none exists — `refine-research` was skipped by user direction).
  **Mitigation**: flagged explicitly here for the user's review before `deploy-experiment` locks
  them in; none are hard-coded as unchangeable.
- **Risk**: `linear_categories` national raster's current path is unconfirmed (last known artefact
  is a May 2026 summary; the shelter-categories product was regenerated as recently as one day
  before this plan was written, so an equivalent regeneration for linear categories is plausible
  and would need the newer path). **Mitigation**: resolve before B3.1, don't assume the May path.
- **Risk**: `cover_pp10`'s narrow dose range (median ~3%) limits resolution for interaction terms
  (B2) and covariate horse-races (B3). **Mitigation**: report effect sizes with CIs honestly rather
  than chasing significance; a wide CI that doesn't exclude a meaningful effect is a different,
  more honest finding than a false null.
- **Risk**: reusing `run_mortality_models.py`'s two-step NB/count machinery for a continuous TSDM
  outcome without adaptation would silently misspecify the model. **Mitigation**: B0's setup notes
  this explicitly — build a fresh continuous-outcome (OLS/Tobit) fitting function, don't repurpose
  the count-outcome one just because it's already written.

## Final Checklist
- [x] Main paper tables are covered (B0–B3)
- [x] Novelty is isolated (B3 vs. B0's plain-cover baseline)
- [x] Simplicity is defended (B4 elegance check, explicitly nice-to-have)
- [x] Frontier contribution explicitly not claimed (no GPU/ML primitive is central)
- [x] Nice-to-have runs (B4, Ideas H/I/J/K/L/N) separated from must-run (B0–B3)
