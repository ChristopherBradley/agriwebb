# Research Idea Report — Tree Cover and Pasture Biomass

**Direction**: Does paddock-level tree cover affect pasture biomass (satellite-derived TSDM) on
AgriWebb beta farms — the top-ranked gap (8.75/10) from `output/LIT_REVIEW_REPORT.md`.
**Generated**: 2026-08-27
**Ideas evaluated**: 14 generated (Phase 2, independent brainstorm) + 1 added from user feedback
(Idea N) = 15 total → 14 survived filtering (1 eliminated) → 0 piloted (see note on Phase 5 below)
→ 9 recommended for near-term execution, 6 kept as sequenced follow-ons.

**Corrections (2026-08-27, after user review)** — four factual corrections that materially change
feasibility, folded into the sections below rather than left as a separate errata list:
1. The H-banded windbreak-exposure idea was wrongly eliminated. The 1H–20H benefit-zone literature
   scales with tree height H — for Australian shelterbelts 20 m or taller, that's up to ~400 m, well
   within reach of CIBO's 80 m pixels. Reinstated as **Idea M**.
2. A CIBO-calibrated, Sentinel-2-based 10 m downscaled biomass layer (added as **Idea N**) would
   extend Idea M to shorter shelterbelts too, where the benefit zone is sub-pixel at 80 m.
3. The SILO data Idea D needs is already local at `/g/data/xe2/datasets/Climate_SILO` (146 GB,
   national daily grids, 1889–2025, includes a ready-made SPEI drought index) — **no new Snowflake
   pull or Duo push needed**, contrary to what this report originally said.
4. "SILO is more accurate than BARRA for rainfall" was overstated — the archived investigation's
   r=0.17 finding shows *disagreement*, not that SILO is validated ground truth; SILO is simply
   what AgriWebb's own pipeline happens to use. Idea D now treats the rain-source choice as a
   robustness axis, not a settled preference.
5. Ideas E and F are far cheaper than assessed: national 10 m category rasters covering all
   Australian agricultural regions **already exist** on disk (confirmed:
   `/scratch/xe2/cb8590/gch_v2_ag_indices/`, 148 tiles, `merged_shelter_categories.tif` +
   `merged_shelter_distances.tif` + `merged_opportunities.tif`, generated 2026-08-26; a
   `linear_categories` national/by-state summary also exists, dated May 2026, implying the
   underlying rasters exist too though their current path needs confirming). This turns E/F from
   "new raster engineering" into "mostly a zonal join against AgriWebb paddock polygons" — the
   same pattern as the archived investigation's own `extract_zonal_layer.py`.

**Adaptation note.** This skill's template (Phases 5/6) assumes ML/GPU research with pilot
training runs. This project is observational statistics on Snowflake + remote-sensing data —
there is no GPU-bound step. Phase 2 (brainstorm) was run via a subagent (Codex MCP is not
configured in this environment) at `xhigh` reasoning effort with the full literature + data +
sibling-repo context assembled so far. Phase 5 (pilot experiments) is replaced with: (a) a
feasibility pass grounded in the actual, already-probed Snowflake schema rather than assumed
compute, and (b) three targeted Consensus novelty checks on the least-obvious mechanisms, rather
than a GPU pilot table. No idea below has been run against real data yet — that is
`experiment-design`/`deploy-experiment`'s job, not this one's.

## Landscape Summary

The lit review (`LIT_REVIEW_REPORT.md`) already established: silvopasture literature consistently
finds light competition suppresses herbage biomass, but every prior study is small-plot; nothing
crosses satellite TSDM against paddock-scale tree cover at this project's scale (thousands of
paddocks, national coverage). Three further searches run for this report add detail that changes
how several ideas should be read:

- **The drought-buffering / climate-gating mechanism is not speculative — it's an established
  global pattern.** [Hernández-Salmerón et al. 2022](https://consensus.app/papers/details/9b44076c11575649ac122ec42013677c/)
  (global meta-analysis) found trees *increase* grass biomass specifically in dry seasons and dry
  regions; [Karlson et al. 2023](https://consensus.app/papers/details/e8fa462c6bb255acabecd85d1e6a44f6/)
  found the same within-field-competition-vs-landscape-facilitation sign split using satellite data
  in Burkina Faso; an Australian NSW field trial
  ([Addo-Danso et al. 2025](https://consensus.app/papers/details/685e448c77c45a33b032415218d85c2f/))
  found paddock trees *increase* under-canopy biomass via soil fertility. This raises confidence
  that a real, direction-predictable effect exists to find (lower risk than the brainstorm assumed)
  — the open question is whether it holds at whole-paddock, satellite-pixel, national-Australian
  scale, not whether the mechanism is real at all.
- **The windbreak yield-profile mechanism (competition zone near the belt, benefit zone downwind)
  is a mature, decades-old Australian literature**, including a dedicated national program
  ([Cleugh et al. 2002, Australian National Windbreaks Program](https://consensus.app/papers/details/ee262fbbb37c5f50a2f73263890f0e38/))
  and a Tasmanian pasture-paddock microclimate study
  ([Baker et al. 2021](https://consensus.app/papers/details/f4c659db29015e7db56bc552b2796fd7/)).
  Both report **smaller-than-expected, wind-direction- and season-gated effects** — a useful
  calibration on expected effect size, and a warning that averaging over a whole growing season
  or ignoring wind direction will wash the effect out. This literature also gives the mechanism's
  spatial scale as roughly 1H–20H (H = shelterbelt height) — **note this scales with tree height,
  not a fixed distance**: for Australia's taller shelterbelts (20 m+ eucalypts), 20H reaches ~400 m,
  which CIBO's 80 m pixel can resolve into several bands. Only short shelterbelts (H below ~15–20 m,
  giving a 20H benefit zone under ~1 pixel) are sub-pixel at 80 m. See Idea M.
- **No prior work tests whether graziers preferentially allocate treed paddocks to
  vulnerable/breeding stock as an administrative-data pattern** — the closest literature
  (Alexander et al. 1979, Broster et al. 2016, Lynch et al. 1976/1977/1980) is all fine-scale GPS/
  behavioural shelter-seeking *within* a paddock, not farm-level paddock-role assignment *across*
  paddocks. That specific test (Idea 13) remains novel.

## Recommended Ideas (ranked, grouped by execution tier)

### Tier 1 — run first (cheap, foundational, should happen regardless of what follows)

#### Idea A: Canopy-contamination diagnostic on the TSDM product itself
- **Hypothesis**: the 80 m CIBO retrieval may simply be reading tree canopy as biomass (or as
  bare ground) rather than measuring an agronomic effect. A real effect should show seasonal
  amplitude; an optical artefact should look like a near-constant, evergreen-driven offset.
- **Minimum analysis**: regress `BARE`, valid-pixel-count, and `TSDM` on `cover_pp10` with
  property FE; separately decompose each paddock's monthly TSDM series into mean level and
  seasonal amplitude and regress both on cover. A cover effect confined to the intercept with
  zero effect on amplitude is the contamination signature.
- **Contribution**: diagnostic — potentially invalidates the naive version of every other idea
  here, which is worth knowing in hours rather than after a multi-day pull.
- **Risk**: LOW that it gives a clear verdict either way.
- **Effort**: hours, using data already sampled in `output/data-scoping/`.
- **Why first**: everything downstream assumes the product measures what it claims to.

#### Idea B: Green / dry / total TSDM triptych, with a built-in placebo and variance-ceiling check
- **Hypothesis**: total and dry TSDM show weak negative/null association with cover (light
  competition on accumulated bulk); green TSDM is flat or positive (shading slows senescence).
  A sign divergence across the three is the headline, not a nuisance — it directly operationalises
  the lit review's green-vs-total measurement trap.
- **Minimum analysis**: paddock-month panel, quality-filtered on valid-pixel count, three
  property-FE models (spline on cover) for TOTAL/GREEN/DRY TSDM. Bundled in: (i) a placebo test
  using a within-property-permuted or spatially-offset cover covariate as the null-effect
  benchmark, and (ii) an explicit effect size in kg DM/ha per 10 points of cover, stated as a
  percentage of a typical annual feed budget — not just a p-value, given 373M rows will make
  almost anything "significant."
- **Contribution**: empirical finding + a measurement guardrail every later idea should cite.
- **Risk**: LOW — informative regardless of outcome, and a genuine null is publishable given the
  Castillo et al. 2020 precedent (real microclimate effect, no forage effect) already in the lit
  review.
- **Effort**: about a day.

#### Idea C: Grazing-pressure-free biomass estimate using destocked paddock-months
- **Hypothesis**: restricting the cover→TSDM estimate to paddock-months with **zero recorded
  stock** (from `PADDOCK_LOAD_HISTORIES`, which — unlike `ANIMAL_LOAD_PER_PADDOCK_DAILY` — has
  confirmed reliable multi-year coverage, 2009–2026) removes grazing pressure as a channel
  entirely, giving the cleanest available agronomic (not animal-mediated) estimate of the cover
  effect on standing pasture.
- **Minimum analysis**: identify destocked paddock-months from occupancy history already used in
  the archived investigation's real-at-risk-pool work; re-run Idea B's models on that subset only,
  compare against the full (grazed + ungrazed) estimate.
- **Contribution**: a free identification improvement — no new data pull, reuses a table already
  fully characterised and trusted from Stage 4/5 of the archived investigation.
- **Risk**: LOW. A 10-year panel will certainly contain destocked months.
- **Effort**: hours on top of Idea B.

### Tier 2 — strongest causal design (several days)

#### Idea D: Drought/wet-period × cover interaction with paddock fixed effects
- **Novelty check (2026-08-27, run retroactively — see `output/NOVELTY_REPORT.md`)**: **8/10,
  PROCEED.** This is now the sole surviving anchor claim after `refine-research` (see
  `output/refine-logs/FINAL_PROPOSAL.md`). The drought-buffering *mechanism* is not novel
  (established globally by Hernández-Salmerón et al. 2022); the novel part is testing it with a
  **paddock-level fixed-effects design** at **national, multi-year, commercial-farm scale** —
  no prior work (small-plot agroforestry trials, Australian satellite-monitoring papers, or the
  operational AussieGRASS/Long Paddock system) combines those three elements. Position any
  write-up as confirming/extending the known mechanism under a much stronger identification
  strategy, not as discovering it.
- **Hypothesis**: cover's effect on TSDM *crosses over* by climate period — negative or null in
  wet years (light competition binds), positive in drought (moisture conservation, reduced VPD).
  Now backed by an established global pattern (Hernández-Salmerón et al. 2022) rather than pure
  speculation, which lowers this idea's risk relative to the initial brainstorm assessment.
- **Minimum analysis**: `TSDM_it = a_i + b_t + γ·(cover_i × DroughtPeriod_t) + δ·(cover_i ×
  WetPeriod_t) + e_it` with **paddock** fixed effects (not just property) — cover is
  time-invariant so it drops out and the interaction is the entire estimand, absorbing every
  time-invariant confounder (soil, terrain, land quality, infrastructure distance) that the
  archived mortality investigation spent five stages ruling out one at a time. `DroughtPeriod`
  can be defined directly from **SPEI** (already computed in the local SILO archive, see below)
  rather than hand-picking known drought years — a more principled, replicable period definition
  than the brainstorm's original "2018-19 drought vs. 2020-22 La Niña" framing.
- **Data note (corrected)**: the SILO variables this needs (`daily_rain`, `max_temp`, `min_temp`,
  `vp`, `spei01`, etc.) are **already local**: `/g/data/xe2/datasets/Climate_SILO/`, national daily
  grids, 1889–2025, 146 GB, no Snowflake pull or Duo push required. On the BARRA-vs-SILO choice:
  the archived investigation's r=0.17 rain-agreement finding shows the two *disagree*, not that
  SILO is validated ground truth — SILO is simply the source AgriWebb's own `AW_PADDOCKS_CLIMATE`
  happens to be built from. Treat rain-source choice as a **robustness axis** (run with both,
  report if the interaction sign/magnitude is sensitive to the choice) rather than picking one on
  the assumption it's more accurate.
- **Contribution**: empirical, with the strongest identification of any idea here, plus direct
  explanatory relevance (if cover is drought-protective for feed, that's hard to square with a
  starvation-mediated mortality story).
- **Risk**: LOW-MEDIUM — good power from a 10-year national panel and large real climate shocks;
  main risk is the narrow `cover_pp10` dose range (median ~3%) limiting resolution of the
  interaction.
- **Effort**: a day or two, not several — the climate data is already on disk (no new pull), so
  the remaining cost is paddock-level extraction from the SILO NetCDF grids, joining to the TSDM
  panel, and defining climate periods per property (since droughts aren't national).

### Tier 3 — leverages the `shelterbelts` sibling repo specifically (highest novelty/impact — and, per correction #5, cheaper than first assessed: national 10 m category rasters already exist)

#### Idea E: Linear shelterbelt vs. non-linear remnant bush, at equal cover
- **Hypothesis**: a planted linear windbreak and a blocky remnant-bush patch are agronomically
  different objects that `cover_pp10` conflates. Predicted: linear cover ≈ null/positive on
  TSDM (narrow shading footprint, wide sheltered apron); blocky cover ≈ negative (occupies the
  paddock's worst land, confounded with intrinsic land quality). **Correction (2026-08-27, after
  `refine-research`): this framing overstated what a mortality re-fit could establish.** The
  archived investigation's own Stage 1 negative control already fired (cover predicts mortality
  just as strongly where shelter is physically impossible) and its own anti-claim table records
  "ANTI-CLAIM SUPPORTED — the association is confounded" — a well-powered null on the shelter
  hypothesis, not an open puzzle a covariate split can "close." A linear/blocky re-fit of that
  frozen table is at best a robustness check on an already-refuted claim (does the confound
  concentrate in blocky/land-quality-proxying cover specifically?), not a route to resolving it.
  See `output/refine-logs/FINAL_PROPOSAL.md` for the full reasoning — the mortality re-fit was
  ultimately cut from the near-term plan entirely.
- **Minimum analysis**: zonal-extract `cover_linear` / `cover_blocky` per AgriWebb paddock from
  the already-computed national 10 m category rasters (a `linear_categories`-style product exists
  nationally — a by-state/global summary of it is at `/scratch/xe2/cb8590/linear_categories_stats/`,
  dated May 2026; confirm the current merged-tile path before use, it may have been regenerated
  since). Regress TSDM on both (property FE) and test coefficient equality; repeat on the archived
  mortality outcome.
- **Contribution**: explanatory (best shot at the central open puzzle) + empirical.
- **Risk (revised down)**: MEDIUM → **LOW-MEDIUM**. Patch classification will still be noisy for
  small patches and needs a threshold sensitivity sweep, and "remnant vs. planted" is only
  inferable from shape — but the classification itself doesn't need to be built or run fresh.
- **Effort (revised down)**: a day or two — the task is now a zonal join against existing national
  rasters (the same pattern as the archived investigation's `extract_zonal_layer.py`), not running
  the sibling repo's raster pipeline from scratch.

#### Idea F: Wind-direction-aware sheltered fraction vs. raw cover
- **Hypothesis**: light competition is direction-agnostic (depends only on canopy amount);
  microclimate shelter is direction-specific (depends on how much of the paddock sits leeward of
  a barrier relative to prevailing wind — from `shelterbelts`' BARRA-driven `shelter_categories.py`).
  If TSDM tracks sheltered fraction and not raw cover once the two are decorrelated, the mechanism
  is microclimatic; if only raw cover matters, it's competition. Barrier orientation relative to
  wind is close to arbitrary with respect to land quality, making this an unusually clean natural
  comparison.
- **Data confirmed to already exist**: `/scratch/xe2/cb8590/gch_v2_ag_indices/` contains
  `merged_shelter_categories.tif`, `merged_shelter_distances.tif` and `merged_opportunities.tif`
  as 148 tiles covering agricultural Australia at 10 m, generated 2026-08-26 (multiple wind-method
  variants available: `indices_default_windmethod`, `indices_less_windmethod`, etc.). No new
  classification run needed — this is a zonal extraction against AgriWebb paddock footprints.
- **Minimum analysis**: horse-race regression, `TSDM ~ cover + sheltered_frac + property FE`,
  reporting both coefficients and each term's partial R². Seasonal variant (prevailing wind shifts
  between seasons on fixed geometry) is the fallback if cover and sheltered fraction turn out too
  correlated to separate.
- **Contribution**: methodological (a reusable, mechanism-motivated shelter covariate that
  upgrades what the archived mortality study used) + explanatory.
- **Risk (revised down)**: MEDIUM-HIGH → **MEDIUM** — the remaining risk is purely statistical
  (does cover/sheltered-fraction have enough independent variation to separate), not
  data-availability risk.
- **Effort (revised down)**: a day or two — zonal extraction against an existing national raster,
  shares the same paddock-footprint join as Idea E.

#### Idea G: Is `cover_pp10` a sufficient statistic? A specification-curve check
- **Hypothesis**: the archived investigation's plain cover fraction may be a biased summary
  (remnant bush occupies more area per paddock than thin belts, so a scalar fraction over-weights
  it) — testable by re-running both the biomass and mortality models across ~20-40 specifications
  spanning the richer covariates from Ideas E/F, plotting the distribution of the cover
  coefficient. Symmetric result either way: if nothing flips, that's a strong robustness result
  retiring a whole class of "your covariate was too crude" objections to the archived work.
- **Minimum analysis**: specification-curve analysis, annotated by covariate choice/threshold.
- **Contribution**: methodological + diagnostic; natural companion to a measurement-validity
  write-up alongside the mortality work.
- **Risk**: MEDIUM — entirely dependent on E/F existing first.
- **Effort**: a day once Ideas E/F's layers exist.

#### Idea M: Height-scaled windbreak exposure profile (reinstated — see correction #1)
- **Hypothesis**: paddocks whose area composition sits mostly in the beneficial 3H–20H band (not
  the 0–1H competition band) will show higher TSDM, where H is the *local* shelterbelt height, not
  a fixed constant. For a 20 m+ eucalypt belt this beneficial band extends to ~400–600 m — resolvable
  across several of CIBO's 80 m pixels, unlike for a short (2–5 m) hedgerow where the whole profile
  is sub-pixel.
- **Minimum analysis**: per shelterbelt, get height from the existing 1 m canopy-height data (used
  throughout the archived investigation); use the already-computed `merged_shelter_distances.tif`
  (per correction #5) as the distance-to-shelter input rather than building a custom distance
  transform; bin each paddock's area into H-multiple bands (0–1H, 1–3H, 3–20H, >20H) using the
  paddock's own dominant shelterbelt height; regress TSDM on the banded area shares (property FE)
  and compare against the scalar-cover model on the same rows.
- **Contribution**: methodological (a physically motivated, height-aware shelter covariate) +
  empirical — tests an established small-plot mechanism at commercial scale, which the lit review
  found essentially no one has done.
- **Risk**: MEDIUM — only resolvable for paddocks with tall enough shelterbelts; short-hedgerow
  paddocks need Idea N's finer-resolution layer instead, or should be excluded/flagged.
- **Effort**: a few days — mostly the per-paddock dominant-height lookup and banding logic; the
  distance layer and TSDM data both already exist.

#### Idea N: CIBO-calibrated 10 m Sentinel-2 biomass downscaling (new — user suggestion)
- **Hypothesis**: a Sentinel-2 vegetation-index-based biomass proxy, calibrated against CIBO's 80 m
  TSDM within the relevant AgriWebb paddock polygons, can resolve biomass at 10 m — fine enough to
  make Idea M's H-banded exposure profile testable even for shorter shelterbelts where the 20H
  benefit zone is well under 80 m.
- **Minimum analysis**: for paddocks/times with valid CIBO TSDM, fit a calibration (e.g. NDVI/SAVI
  → TSDM, following the same approach as the lit review's remote-sensing-biomass papers, several of
  which report Australian R²≈0.6–0.86) at 10 m Sentinel-2 resolution within each paddock; validate
  against held-out CIBO pixels before trusting the downscaled product for anything else.
- **Contribution**: methodological — a reusable higher-resolution biomass layer, useful beyond this
  one question if it validates.
- **Risk**: MEDIUM-HIGH — calibration transfer (does an 80 m-fit relationship hold at 10 m?) is the
  open question the lit review's own "green vs. total can flip sign" caution applies to directly.
- **Effort**: several days, and best treated as an enabling sub-project for Idea M rather than a
  standalone deliverable — do only if Idea M's tall-shelterbelt-only version looks worth extending.

## Sequenced Follow-Ons (good ideas, deliberately not in the near-term list)

- **Idea H — Within-year heat/climate gating** (cover × monthly max temp, paddock FE): same
  climate-gating logic as Idea D at a finer time-scale. MEDIUM risk. Do after D, as a robustness
  companion rather than a duplicate.
- **Idea I — Phenology shift (delayed senescence, longer green window)**: extracts peak-greenness
  day-of-year and green→dry transition slope per paddock-year; tests whether cover shifts *timing*
  even where Idea B finds no shift in *amount*. MEDIUM risk (noisy per-paddock curve fits; northern
  tropical properties likely need separate treatment). Good idea if B comes back null on level but
  the question of timing is still live.
- **Idea J — Pasture stability outcomes** (coefficient of variation, feed-gap floor, rain-pulse
  recovery rate) rather than mean TSDM: the CV/quantile-regression parts are cheap add-ons to
  Idea B; the recovery-half-life part is fiddlier per-paddock curve-fitting — do only if B/D show
  a mean-level effect worth refining.
- **Idea K — Formal mediation** (cover → TSDM → mortality, product-of-coefficients with
  bootstrapped CIs): the most direct assault on the archived puzzle, but HIGH risk — strong
  no-unmeasured-confounding assumptions, and the acute-feed-gap version needs aligning mortality
  event dates against the TSDM panel, which the archived investigation's own recording-delay work
  already flagged as uncertain. Sequence this **after** Ideas B/D/E give a signed effect worth
  mediating, not before.
- **Idea L — Apparent-area overstocking** (DSE-per-nominal-hectare vs. DSE-per-tonne-of-TSDM,
  testing whether cover mechanically produces overstocking without any biological pasture effect):
  a genuinely novel candidate explanation for the archived puzzle, but the mortality-linked half is
  **gated on species-specific stocking data that Stage 5 already found is a crippled single-year
  (Jan–Sep 2021) snapshot**, not a real multi-year panel — see
  `output/archive/2026-08-27_shelterbelt-mortality-stage1-5/EXPERIMENT_RESULT_STAGE5.md`. The
  purely descriptive part (does DSE/ha correlate with cover at all) could still run on
  `PADDOCK_LOAD_HISTORIES`'s paddock-level (non-species-specific) `HEAD_COUNT` instead.

## Eliminated / Deprioritized Ideas

| Idea | Reason eliminated |
|---|---|
| Paddock-role assignment (do treed paddocks get assigned to lambing/breeding stock?) | Same crippled single-year species-stocking data problem as Idea L's mortality half. Kept the cheap, ungated destocked-paddock-months half as Idea C instead. |

*(The H-height-banded edge-exposure idea was previously listed here as eliminated on the
assumption that its 1H–20H mechanism was always sub-pixel at CIBO's 80 m resolution. That assumed
a fixed, short H — wrong for Australia's taller shelterbelts. Reinstated as Idea M above.)*

## Suggested Execution Order (revised — E/F/D all cheaper than first assessed)

1. **Idea A** (contamination diagnostic, hours) — go/no-go gate for everything else.
2. **Idea B + C** (triptych + placebo + destocked-paddock robustness, ~1 day) — establishes an
   honest baseline effect size, or a defensible null.
3. **Ideas D, E, F** — now roughly comparable effort (a day or two each, all using data already
   on disk, no new Duo push required) rather than D being cheap and E/F expensive. Worth running
   together rather than strictly sequentially: D is the strongest causal design (paddock FE
   drought interaction); E and F are the highest-impact for resolving the archived mortality
   puzzle and share the same paddock-footprint zonal-join step against the pre-computed national
   rasters.
4. **Idea G** (spec-curve validity check) once E/F exist, then **Idea K** (mediation) once
   B/D/E have produced a signed effect worth explaining or mediating.
5. **Idea M** (height-scaled exposure) as a natural extension once E/F's paddock-footprint
   zonal-join infrastructure exists — reuses the same join, adds the height-banding step. **Idea N**
   (Sentinel-2 downscaling) only if M's tall-shelterbelt-only version looks worth extending to
   shorter belts.
6. H, I, J, L as bandwidth allows — none are blocking.

## Next Steps

- [ ] Pick a starting idea (or accept the suggested order) and hand off to `experiment-design` for
      a detailed block-by-block plan, then `deploy-experiment` to run it.
- [ ] Ideas E/F (and M) need the **current, exact paths** to the national category rasters
      confirmed before use — `/scratch/xe2/cb8590/gch_v2_ag_indices/` is confirmed current
      (2026-08-26) for shelter categories/distances/opportunities; the `linear_categories`
      product's current location should be confirmed with the user (the stats summary found is
      from May 2026 and may predate a later regeneration, per the pattern seen with the shelter
      categories run). This is a path-confirmation task, not new engineering.
- [ ] Idea D needs no new pull — `/g/data/xe2/datasets/Climate_SILO` already has everything
      required. No Duo push needed for this idea at all.
