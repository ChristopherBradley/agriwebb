# Research Idea Report — Tree Cover and Pasture Biomass

**Direction**: Does paddock-level tree cover affect pasture biomass (satellite-derived TSDM) on
AgriWebb beta farms — the top-ranked gap (8.75/10) from `output/LIT_REVIEW_REPORT.md`.
**Generated**: 2026-08-27
**Ideas evaluated**: 14 generated (Phase 2, independent brainstorm) → 12 survived filtering →
0 piloted (see note on Phase 5 below) → 6 recommended for near-term execution, 6 kept as
sequenced follow-ons.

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
  or ignoring wind direction will wash the effect out. Critically, this literature also confirms
  the mechanism operates at spatial scales (roughly 1H–20H, tens of metres) well below the CIBO
  product's 80 m pixel — a hard resolution constraint on any idea that tries to resolve the
  within-paddock profile directly (kills Idea 9 below as originally framed).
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
- **Hypothesis**: cover's effect on TSDM *crosses over* by climate period — negative or null in
  wet years (light competition binds), positive in drought (moisture conservation, reduced VPD).
  Now backed by an established global pattern (Hernández-Salmerón et al. 2022) rather than pure
  speculation, which lowers this idea's risk relative to the initial brainstorm assessment.
- **Minimum analysis**: `TSDM_it = a_i + b_t + γ·(cover_i × DroughtPeriod_t) + δ·(cover_i ×
  WetPeriod_t) + e_it` with **paddock** fixed effects (not just property) — cover is
  time-invariant so it drops out and the interaction is the entire estimand, absorbing every
  time-invariant confounder (soil, terrain, land quality, infrastructure distance) that the
  archived mortality investigation spent five stages ruling out one at a time. Continuous version
  using SILO rainfall anomalies as a robustness check (SILO preferred over BARRA for rainfall,
  per the archived investigation's own r=0.17 BARRA-rain finding).
- **Contribution**: empirical, with the strongest identification of any idea here, plus direct
  explanatory relevance (if cover is drought-protective for feed, that's hard to square with a
  starvation-mediated mortality story).
- **Risk**: LOW-MEDIUM — good power from a 10-year national panel and large real climate shocks;
  main risk is the narrow `cover_pp10` dose range (median ~3%) limiting resolution of the
  interaction.
- **Effort**: several days — the largest data pull of the near-term ideas (multi-year SILO +
  TSDM), and needs care defining climate periods per property since droughts aren't national.

### Tier 3 — leverages the `shelterbelts` sibling repo specifically (higher engineering cost, highest novelty/impact)

#### Idea E: Linear shelterbelt vs. non-linear remnant bush, at equal cover
- **Hypothesis**: a planted linear windbreak and a blocky remnant-bush patch are agronomically
  different objects that `cover_pp10` conflates. Predicted: linear cover ≈ null/positive on
  TSDM (narrow shading footprint, wide sheltered apron); blocky cover ≈ negative (occupies the
  paddock's worst land, confounded with intrinsic land quality). **This is the single best
  candidate for actually resolving the archived investigation's still-unexplained positive
  cover-mortality association**: re-fit the archived mortality model with the same linear/blocky
  split, and if the wrong-signed result is carried entirely by blocky remnant patches, eight
  refuted explanations become one confirmed one.
- **Minimum analysis**: run `shelterbelts`' `patch_metrics.py` (ellipse+skeleton length/width
  classifier) over the AgriWebb paddock footprints to produce `cover_linear` / `cover_blocky`;
  regress TSDM on both (property FE) and test coefficient equality; repeat on the archived
  mortality outcome.
- **Contribution**: explanatory (best shot at the central open puzzle) + empirical.
- **Risk**: MEDIUM — patch classification will be noisy for small patches and needs a threshold
  sensitivity sweep; "remnant vs. planted" is only inferable from shape, not ground truth.
- **Effort**: several days — the main cost is running the sibling repo's raster pipeline over a
  new region (AgriWebb paddocks), not the regression itself.

#### Idea F: Wind-direction-aware sheltered fraction vs. raw cover
- **Hypothesis**: light competition is direction-agnostic (depends only on canopy amount);
  microclimate shelter is direction-specific (depends on how much of the paddock sits leeward of
  a barrier relative to prevailing wind — from `shelterbelts`' BARRA-driven `shelter_categories.py`).
  If TSDM tracks sheltered fraction and not raw cover once the two are decorrelated, the mechanism
  is microclimatic; if only raw cover matters, it's competition. Barrier orientation relative to
  wind is close to arbitrary with respect to land quality, making this an unusually clean natural
  comparison.
- **Minimum analysis**: horse-race regression, `TSDM ~ cover + sheltered_frac + property FE`,
  reporting both coefficients and each term's partial R². Seasonal variant (prevailing wind shifts
  between seasons on fixed geometry) is the fallback if cover and sheltered fraction turn out too
  correlated to separate.
- **Contribution**: methodological (a reusable, mechanism-motivated shelter covariate that
  upgrades what the archived mortality study used) + explanatory.
- **Risk**: MEDIUM-HIGH — depends on cover/sheltered-fraction having enough independent variation;
  shares raster infrastructure with Idea E so is naturally run alongside it.
- **Effort**: several days.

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
| H-height-banded edge-exposure profile (distance-to-canopy-edge in multiples of tree height H) | The windbreak literature confirms the mechanism operates over roughly 1H–20H, i.e. tens of metres — well below the CIBO product's confirmed 80 m pixel resolution (Cleugh et al. 2002; Baker et al. 2021). Not resolvable with the biomass data this project actually has access to; revisit only if a finer-resolution biomass product surfaces. |
| Paddock-role assignment (do treed paddocks get assigned to lambing/breeding stock?) | Same crippled single-year species-stocking data problem as Idea L's mortality half. Kept the cheap, ungated destocked-paddock-months half as Idea C instead. |

## Suggested Execution Order

1. **Idea A** (contamination diagnostic, hours) — go/no-go gate for everything else.
2. **Idea B + C** (triptych + placebo + destocked-paddock robustness, ~1 day) — establishes an
   honest baseline effect size, or a defensible null.
3. **Idea D** (drought/wet-period paddock-FE interaction, several days) — the strongest causal
   design, now literature-supported rather than speculative.
4. **Ideas E + F in parallel** (linear-vs-blocky, wind-sheltered fraction — several days,
   shared raster infrastructure from the `shelterbelts` repo) — the highest-impact ideas, aimed
   squarely at resolving the archived mortality puzzle.
5. **Idea G** (spec-curve validity check), then **Idea K** (mediation) once B/D/E have produced a
   signed effect worth explaining or mediating.
6. H, I, J, L as bandwidth allows — none are blocking.

## Next Steps

- [ ] Pick a starting idea (or accept the suggested order) and hand off to `experiment-design` for
      a detailed block-by-block plan, then `deploy-experiment` to run it.
- [ ] Ideas E/F/G require running the `shelterbelts` repo's classification pipeline over the
      AgriWebb paddock footprints — this is new engineering, not a data pull, and should be scoped
      explicitly in `experiment-design` rather than assumed.
- [ ] Idea D's SILO pull is a new, large (national, ~21.8 GB already-seen-scale) Snowflake table
      read — chunked/filtered locally per this project's established pattern, one more Duo push
      when the user is next available.
