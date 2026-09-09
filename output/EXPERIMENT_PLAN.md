# Experiment Plan — Tree Cover and Pasture Biomass (Revision 2)

> **Revision 2 (2026-08-27)**: incorporates `output/IDEA_REVIEW_REPORT.md`'s findings after the
> user caught that `novelty-check`/`idea-review` were skipped and asked for both to be run
> retroactively. Revision 1's single-claim scope (paddock-FE drought×cover interaction) stands,
> but the design itself needed hardening — the review found the "paddock FE absorbs every
> confounder" claim was overstated (this project's own B6 case-crossover already disproved that
> exact logic for an interaction term) and identified a blocking technical risk plus several cheap,
> high-value additions. Read `output/IDEA_REVIEW_REPORT.md` and
> `output/refine-logs/FINAL_PROPOSAL.md` in full; this file operationalizes both without repeating
> their reasoning.

**Problem**: Does paddock-level tree cover change satellite-derived pasture biomass (TSDM) on
AgriWebb beta farms, tested via a paddock-fixed-effects drought×cover interaction, built to survive
the specific failure mode (interaction-term confounding, not just level confounding) that this
project's own B6 analysis already demonstrated on a different outcome?
**Method Thesis**: Paddock FE removes cover's *level* from the model but not its role as an
interaction moderator — genuine identification requires ruling out terrain, pasture-type,
management-response, and retrieval-artefact channels that vary *within* a paddock over time and
correlate with both cover and drought timing, not just asserting FE handles it.
**Date**: 2026-08-27 (Revision 2), extended 2026-09-02 (Revision 3)
**Upstream**: `output/LIT_REVIEW_REPORT.md`, `output/IDEA_REPORT.md`,
`output/NOVELTY_REPORT.md` (8/10, PROCEED), `output/IDEA_REVIEW_REPORT.md` (PROCEED WITH CHANGES —
read in full), `output/refine-logs/FINAL_PROPOSAL.md`.

> **Revision 3 (2026-09-02)**: Block 0 stopped at its own contamination battery (2/3 checks fired:
> R005 mechanism-impossible stratum, R006 BARE-band artefact); Block 1 (below) was never run —
> GATED, not FAIL. A separate 30-paddock shadow-distance pilot (`agriwebb-shadow-distance-pilot`
> memory) then found, three independent ways, that a real cast-shadow artefact explains a
> substantial share of the near-canopy signal that R006 likely picked up — but also surfaced an
> unexplained far-field (160m+) anomaly that doesn't fit shadow either. Rather than re-testing the
> **same** isotropic `cover_pp10` exposure again, Revision 3 changes the exposure itself: the
> now-confirmed-national `indices_multi_layer` directional shelter-distance rasters (8 compass
> bands, `/scratch/xe2/cb8590/gch_v2_ag_indices/indices_multi_layer`, 148/148 regions, full
> lat_10-lat_42 Australia coverage as of 2026-09-02) let shelter be measured **only from the compass
> direction that is structurally shadow-free** at these paddocks' latitudes (all at or south of the
> Tropic of Capricorn — the sun sits in the northern sky essentially year-round, so a tree's shadow
> falls south of it, not north). This builds the shadow control into C1's exposure definition
> itself, pre-registered, instead of testing for contamination after the full design is already
> built out — which is exactly the sequencing that let Block 0 get as far as it did before its own
> battery caught the problem (see `agriwebb-biomass-block0-gated` memory: this is the *second*
> project in this history where a post-hoc negative control fired rather than staying clean; the
> goal here is to not need one). New blocks: **B0.5** (far-field anomaly diagnosis + directional
> exposure construction, including a mandatory direction-sign cross-validation against the pilot's
> own already-validated bearing data before trusting `indices_multi_layer` nationally) and **Block 1
> (Revised)** (the directional anchor claim, run alongside — not instead of — a shadow-prone-sector
> comparison arm, so the shadow-free-sector effect size can be judged relative to it rather than in
> isolation). Original Block 0/1 sections below are kept as the historical record; nothing in them
> is retracted. Also incorporates tree-source typing (`indices_default_windmethod`'s linear/
> non-linear/core/edge classification) as a new supporting claim C2, addressing a literature gap
> (Vieira Junior 2022, Benavides 2009) the archived work's blunt cover fraction collapsed away.

## What changed from Revision 1

1. **Corrected characterization of the archived investigation** (again, more precisely this time):
   the shelter hypothesis is closed (Stage 1's negative control fired), but the confound's
   *identity* remains genuinely open per the archive's own Stage 5 language ("the standing,
   unexplained result") — not fully "closed" as Revision 1 stated. This plan does not attempt to
   resolve it, but no longer overclaims the archive already gave up trying.
2. **A blocking pre-flight check added**: `CIBO_HISTORICAL_TSDM_80X80_V3` stores
   `ENCRYPTED_PADDOCK_ID` as BINARY vs. the older V1 table's TEXT — unverified whether this joins
   to the archived 64-hex IDs at all. Must check before pulling anything.
2b. **Pull scope corrected**: ~4.7M rows (6,792 beta paddocks, ID-filtered), not 373M national.
3. **Linear cover×drought interaction replaced with a pre-specified binned one** (0 / >0-2 / 2-5 /
   5-10 / 10-20 / >20% cover) — matches the literature's own threshold-shaped claim and avoids the
   top-decile-leverage fragility a linear term hides.
4. **Contamination gate rebuilt as interaction-shaped** (was level/amplitude-shaped) and promoted
   from a preliminary gate to co-headline content, given the leading artefact predicts the exact
   hypothesized sign.
5. **Terrain × drought and pasture-type × drought added as pre-specified controls** — both
   correlate with cover in this project's own archived results (Stage 3: cover +14.1pp per
   log-unit slope; Stage 2: unimproved country +3.4pp more treed) and were previously omitted.
6. **Destocked-month check demoted to secondary; a stocking-rate first-stage placebo added** as
   the primary test of the management-response confound.
7. **Placebo and clustering corrected**: permute drought *timing*, not just cover; cluster at
   NRM-region/state, not property (Australia has ~2-3 effective independent drought episodes in
   this panel window, not 154 independent clusters).
8. **CHM vintage / fire-confound check added.**
9. **TSDM level model promoted from unlabelled context to a named secondary claim (C1b)**,
   connected explicitly to the archive's open "what does cover mark" question.
10. **TSDM external-validation gap re-opened**: `FINAL_PROPOSAL.md` called this unfixable; the
    review found untried candidate anchors already in the project's own schema probe
    (`FEED_ON_OFFER_RECORD`, `PASTURE_GROWTH_RATE_RECORD`) plus public AussieGRASS/Long Paddock
    data. Added as a validation block.

## Claim Map

| Claim | Why It Matters | Minimum Convincing Evidence | Linked Blocks |
|---|---|---|---|
| **C1 (anchor)** — Within paddocks, tree cover's association with pasture biomass crosses over by drought period, and survives interaction-shaped artefact and confound checks | The genuine test of the shelter-productivity mechanism at commercial scale, built to survive the failure mode this project's own B6 analysis already demonstrated | Binned interaction matching the literature's direction; survives identity-link-vs-PPML check, mechanism-impossible-stratum check, terrain/pasture-type/stocking-rate controls, drought-timing placebo | B0, B1, B2 |
| **C1b (secondary, named)** — Cover's association with mean pasture biomass (level, not interaction) | Speaks directly to the archive's still-open "what does cover mark" question, at zero incremental data cost | Reported honestly regardless of sign, connected explicitly to the archive's open confound question | B1 |
| **C1' (Revision 3, supersedes C1 as the primary test)** — Within paddocks, drought×shelter interaction survives when shelter is measured ONLY from the compass sector that is structurally shadow-free at this project's latitudes | Directly rules out the cast-shadow anti-claim by construction (not by a post-hoc battery), and gives a within-paddock comparison arm (shadow-prone sector) to bound how much of any isotropic effect is shadow vs. real | Shadow-free-sector interaction matches literature-predicted sign/significance AND its effect size is not meaningfully smaller than the shadow-prone-sector arm; survives the re-run contamination battery (corrected stratum, BARE-band) on the new exposure | B0.5, B1' |
| **C2 (new supporting)** — Tree source type (deliberate linear shelterbelt vs. remnant/core bush) moderates the shelter-drought interaction | Literature-documented gap (Vieira Junior 2022 row spacing, Benavides 2009 tree type) the archived work's blunt cover fraction can't see, and plausibly relevant to why that archive's cover association came out wrong-signed | Interaction coefficient differs meaningfully (and in the literature-predicted direction, linear > non-linear) between source types; reported regardless of significance | B1' |

**Not claimed**: resolution of the archived mortality puzzle (unchanged from Revision 1); that
paddock FE alone identifies C1 without the additional controls in B1/B2; that the far-field anomaly
found in the shadow pilot is fully explained (B0.5a only aims to diagnose it enough to be sure it
can't contaminate C1').

## Paper Storyline
- **Main paper must prove**: C1 survives the full artefact/confound battery (B0-B2), reported as a
  binned dose-response with the leverage structure made explicit.
- **Secondary**: C1b, framed against the archive's open confound question.
- **Reframing to consider** (per `IDEA_REVIEW_REPORT.md`): position as an instrument/platform
  validity test ("can commercial farm + satellite data recover a known mechanism at scale?"),
  publishable regardless of C1's sign — pick the venue accordingly (Agricultural and Forest
  Meteorology / Agricultural Systems / The Rangeland Journal / IJGIS — not RSE, which will demand
  TSDM validation this project may not fully achieve).
- **Cut, unchanged from Revision 1**: the archived-mortality re-fit, richer-covariate horse-race,
  height-scaled exposure, Sentinel-2 downscaling — none needed for C1/C1b.

## Experiment Blocks

### Block 0: Join-Key Gate, Scoped Pull, and Contamination Battery — `MUST-RUN`
- **Claim tested**: gates everything; protects C1's anti-claim that any effect is a retrieval
  artefact.
- **B0.1 Join-key gate (blocking, do first, cheap)**: `SELECT COUNT(*) FROM CIBO_HISTORICAL_TSDM_80X80_V3
  WHERE HEX(ENCRYPTED_PADDOCK_ID) IN (<100 known archived IDs>)`. Zero or near-zero matches means
  no join key exists — stop and re-scope before pulling anything.
- **B0.2 Scoped pull**: filter to the ~6,792 beta paddock IDs (~4.7M rows estimated, not the 373M
  national table). Same Duo session, also pull `FEED_ON_OFFER_RECORD`, `PASTURE_GROWTH_RATE_RECORD`,
  `PLANT_COMPOSITION_SPAN`, and a full 2009-2026 `PADDOCK_LOAD_HISTORIES` extract (all small).
- **B0.3 Quality filter**: ≥80% valid-pixel-count paddock-months — but first check whether
  valid-pixel fraction itself responds to cover×drought (if masking is greenness-dependent, the
  filter is an endogenous selection on the interaction margin, not a neutral quality cut).
- **B0.4 Interaction-shaped contamination battery** (replaces Revision 1's amplitude-only check):
  (a) identity-link/levels model vs. PPML on the same spec — γ present in PPML/log but absent in
  levels signals a multiplicative-artefact from a roughly-constant additive canopy offset; (b) same
  interaction on a mechanism-impossible stratum (non-grazing `PASTURE_STATE`, never-stocked
  paddocks); (c) same interaction on `MEAN_BARE`/`MEAN_GREEN`/`MEAN_NON_GREEN` fractional-cover
  bands.
- **Success criterion**: join key resolves; no contamination signature across (a)-(c).
- **Failure interpretation**: join-key failure → stop, re-scope entirely. Contamination signature
  → stop, report as a measurement-artefact finding (still a valid, useful result).
- **Priority**: MUST-RUN, and B0.1 specifically blocks everything else.

### Block 1: Anchor — Binned Drought×Cover Interaction with Pre-Specified Controls — `MUST-RUN`
- **Claim tested**: C1 (anchor) and C1b (secondary).
- **Dataset / task**: paddock-month TSDM panel (post-B0); SILO SPEI-3/6 defining drought/wet
  periods per property — **correction 2026-08-30**: this was NOT already local as originally
  assumed here (the local SILO CSV has only rain/temp, no PET/radiation, confirmed by reading its
  header — see [[verify-load-bearing-facts]]). Computed instead via `compute_climate_balance_block0.py`
  (Hargreaves temperature-only PET from paddock latitude) +  `compute_spei_block0.py`
  (`climate_indices` package, Pearson III), output at
  `output/experiment/data/farm_monthly_spei.parquet`, 94/110 properties, 2021-01 to 2026-03.
  **Caveat that must travel with every downstream use**: calibrated against each property's own
  ~2-5 year observed window, not a multi-decade climatology — `climate_indices` itself raised
  `ShortCalibrationWarning` (6-year vs. recommended 30-year minimum). This is a within-sample
  water-balance anomaly relative to each property's own history, not a true climatological drought
  index; report it as such, not as a standard SPEI. `BETA_PADDOCK_TERRAIN` (slope, HLI, relief,
  aspect, already probed) and `PLANT_COMPOSITION_SPAN`/`pasture_class.csv` (already local) as
  pre-specified terrain/pasture-type × drought controls; full-window `PADDOCK_LOAD_HISTORIES`
  stocking rate (now pulled, `paddock_load_histories_beta.parquet`) as a first-stage placebo.
- **Estimator**: PPML, paddock FE (C1) / property FE (C1b), month-of-sample FE, cluster-robust SEs
  **at NRM region/state** (corrected from property — ~2-3 effective independent drought episodes
  in this panel, not 154 independent clusters), or a spatially-blocked wild bootstrap. `log(1+TSDM)`
  OLS as the named robustness (also serves as B0.4(a)'s levels comparison). No Tobit.
- **C1 specification**: `TSDM_it = a_i + t_t + Σ γ_b (CoverBin_b,i × DroughtPeriod_t) + ... `, bins
  pre-declared (0 / >0-2 / 2-5 / 5-10 / 10-20 / >20%), plus a leverage-trimmed robustness (drop
  cover >50%, n≈86).
- **First-stage placebo**: `StockingRate_it = a_i + t_t + γ_s (cover_i × DroughtPeriod_t) + ...` —
  report as a placebo, not a covariate (grazing is a plausible mediator; conditioning on it risks a
  bad-control problem). If γ_s ≠ 0, bound C1's estimate accordingly.
- **Randomization inference**: permute drought *timing* (time-shifted SPEI series per property),
  not just cover, as the primary placebo — this reflects the actual dependence structure (large,
  spatially-correlated climate episodes), unlike a cover-only permutation.
- **CHM vintage check**: pin the canopy-height product's acquisition epoch; flag/exclude
  2019-20 fire-affected paddocks (public burnt-area mapping) as a robustness variant.
- **C1b**: `TSDM_it ~ cover_pp10`, property FE — named, pre-registered, reported regardless of
  sign, explicitly connected to the archive's open "what does cover mark" question.
- **Success criterion (C1)**: binned interaction shows a literature-matching crossover direction,
  survives B0's artefact battery, the terrain/pasture-type controls, the stocking-rate placebo, and
  the drought-timing randomization test.
- **Failure interpretation**: effect concentrated only in the top-decile treed paddocks and not
  surviving leverage-trimming → report as a qualified, leverage-dependent finding, don't
  generalise. A clean null surviving all checks is a complete, publishable result.
- **Table / figure target**: Table 1 (binned dose-response), Table 2 (artefact battery), Table 3
  (stocking-rate placebo + randomization inference), Table 4 (C1b).
- **Priority**: MUST-RUN.

### Block 2: TSDM External Validation — `NICE-TO-HAVE, worth attempting before declaring unfixable`
- **Claim tested**: none directly — addresses `FINAL_PROPOSAL.md`'s Open Weakness (no external
  validation anchor for the proprietary TSDM product), which the idea review found was declared
  unfixable without checking the project's own scoping output.
- **Dataset / task**: `FEED_ON_OFFER_RECORD` (`FEED_ON_OFFER_KGDM_HA`, paddock- and date-matched to
  TSDM — check the `SOURCE` column first for non-satellite-derived values before assuming this
  isn't circular); `PASTURE_GROWTH_RATE_RECORD` as a second comparator on the derivative; public
  AussieGRASS/Long Paddock modelled pasture growth as an independent (not ground-truth) comparator;
  a construct-validity battery (TSDM vs. rainfall lag, stocking drawdown, post-destocking recovery,
  `BETA_TSDM_80X80`-vs-V3 agreement on their 544 overlapping paddocks).
- **Success criterion**: any non-circular external comparator shows TSDM tracking a plausible
  ground signal — converts "unresolved, near-disqualifying" into "imperfect but genuinely
  checked."
- **Failure interpretation**: if `FEED_ON_OFFER_RECORD`'s `SOURCE` is entirely satellite-derived
  (circular) and AussieGRASS shows no correlation, report the validation gap as a stated, actively-
  investigated limitation rather than an unexamined one.
- **Priority**: NICE-TO-HAVE, but cheap (small local/already-probed tables) and worth doing before
  Block 1's results are written up, not after.

### Block 0.5: Far-Field Diagnosis and Directional Exposure Construction (Revision 3) — `MUST-RUN`
- **Claim tested**: none directly — protects C1' the same way Block 0 protected C1, but pre-emptively
  rather than after the fact.
- **B0.5a Far-field anomaly diagnosis (blocking, do first)**: the shadow pilot's Phase B3 found the
  north-of-tree/south-of-tree EVI gap re-opens to +0.03-0.045 beyond 160m — too far for physically
  plausible shadow. Reuse the already-computed pilot outputs
  (`output/experiment/data/shadow_pixel_scene_long.parquet`, `canopy_distance/*.nc`, no new pull) to
  check whether this is (i) driven by a handful of paddocks/regions (leave-one-paddock-out on the
  250m+ bin), or (ii) correlated with `BETA_PADDOCK_TERRAIN` (slope/aspect/HLI/relief, already
  local) — same terrain fields Revision 2 already flagged as correlating with cover. Cheap,
  interactive-scale (mirrors the 3-paddock smoke-test pattern already used in this pilot).
- **B0.5b Direction-sign cross-validation (blocking, do before B0.5c)**: `indices_multi_layer`'s
  `shelter_N`/`shelter_S` bands have never been checked against ground truth in this project — the
  shadow pilot's own `bearing_to_canopy_deg` field *has* been validated (its B3 result matched the
  physically-predicted direction). On the 30 pilot paddocks, compare each pixel's
  `indices_multi_layer` compass classification against the pilot's own bearing-based classification;
  require high agreement (pre-declared: ≥90% pixel-level agreement on which compass half a pixel
  falls in) before trusting `indices_multi_layer` at national scale. This is the same class of bug
  (direction/bearing sign reversal) already caught once in this exact pipeline (Phase B2, see
  `agriwebb-shadow-distance-pilot` memory) — treat a repeat as a live risk, not a formality.
- **B0.5c National directional exposure extraction — UPDATED 2026-09-02 per B0.5b's actual result
  (see below)**: R021 resolved the compass-direction convention with high confidence (shelter_N =
  shadow-free/pixel-north-of-tree) but the absolute pixel-agreement rate was 63.6%, short of the
  pre-declared 90% bar (symmetric north/south shortfall — read as a tree-definition/reach-length
  mismatch between `indices_multi_layer`'s classification and the pilot's GCH-height-threshold
  classification, not a direction error). Per this block's own pre-registered fallback, national
  exposure extraction now uses **GCH v2-direct distance + bearing** — extending
  `compute_pixel_canopy_distance.py`'s already-proven per-pixel method (fine-resolution EPSG:3577
  distance transform + compass bearing, currently run for 30 pilot paddocks) to all ~9,280 beta
  paddocks, then classifying shadow-free (bearing ~180) vs. shadow-prone (bearing ~0) sectors exactly
  as Phase B3 already did, capped at 160m. `indices_multi_layer` is NOT used for the exposure value
  itself, per the gate's own decision rule.
- **B0.5d Tree-source typing extraction**: zonal-extract `indices_default_windmethod`'s
  `shelter_categories` source digit (patch edge / other trees / gully / ridge / roadside / linear /
  non-linear, per `shelter_categories.py`'s `_tree_source_labels`) within the shelter radius, same
  paddock set — feeds C2.
- **Success criterion**: B0.5a's anomaly is attributable to a small, identifiable driver (not a
  broad landscape-scale gradient that would also touch the 0-160m range); B0.5b clears the ≥90%
  agreement bar.
- **Failure interpretation**: if B0.5a's anomaly can't be pinned down and can't be ruled out of the
  0-160m window either, narrow C1's distance cap further (e.g. to B1's original 120m plateau) rather
  than proceeding on an unexplained pattern. If B0.5b fails the agreement bar, do NOT proceed to
  national extraction from `indices_multi_layer` — fall back to computing bearing directly from
  Global Canopy Height v2 per paddock (the pilot's own proven method, just not yet run at national
  scale) instead of trusting the sibling repo's directional layer.
- **Priority**: MUST-RUN, B0.5a and B0.5b specifically block B0.5c/B0.5d and everything in Block 1'.

### Block 1 (Revised): Directional Shelter-Drought Interaction Anchor (Revision 3) — `MUST-RUN`
- **Claim tested**: C1' (primary) and C2 (supporting).
- **Dataset / task**: same paddock-month CIBO TSDM panel as original Block 1 (already pulled, R002 —
  no new Duo/Snowflake session needed), same SPEI-3/6 drought classification
  (`farm_monthly_spei.parquet`, same caveats about its short calibration window carry over
  unchanged), same terrain/pasture-type controls and stocking-rate placebo. Only the exposure
  variable changes: `CoverBin` (isotropic, cover_pp10-based) is replaced by
  `ShelterBin_shadowfree` (from B0.5c), run alongside a `ShelterBin_shadowprone` comparison arm on
  the identical spec/sample.
- **Estimator**: unchanged from original Block 1 — PPML, paddock FE (C1') / property FE, month FE,
  NRM-region/state clustering, `log(1+TSDM)` OLS as the named robustness. Reusing a proven estimator
  rather than changing two things (exposure AND estimator) at once.
- **C1' specification**: `TSDM_it = a_i + t_t + Σ γ_b (ShelterBin_shadowfree_b,i × DroughtPeriod_t)
  + [terrain × drought] + [pasture-type × drought] + ...`, same pre-declared bin structure as
  original Block 1 adapted to the new distance-based exposure. Run identically with
  `ShelterBin_shadowprone` substituted, on the same paddocks, for direct comparison.
- **C2 specification**: add a three-way `ShelterBin_shadowfree × DroughtPeriod × TreeSourceLinear`
  term (linear/deliberate shelterbelt vs. non-linear/core remnant bush, from B0.5d), reported
  regardless of significance per this project's stated practice.
- **Contamination battery, re-run on the NEW exposure** (do not assume Block 0's original result
  transfers to a different exposure definition): (a) identity-link vs. PPML; (b) mechanism-impossible
  stratum, **using the corrected stratum definition** from the 2026-08-31 finding (genuinely
  non-vegetated `PASTURE_STATE` only: Yard/Feedlot/Laneway/Pen/NonAgriculture/Badland/ErosionZone —
  not the broad "non-grazing" definition R005 used, which the memory found imported the wrong
  mechanism and still included vegetated land); (c) BARE-band re-test on `ShelterBin_shadowfree`
  specifically (R006 was never shown to be shadow-specific — a directional exposure does not
  automatically clear it).
- **Success criterion (C1')**: shadow-free-sector interaction shows the literature-matching
  crossover direction; its effect size is not meaningfully smaller than the shadow-prone-sector
  arm's; survives (a)-(c) above.
- **Failure interpretation**: shadow-free-sector null/opposite-signed while shadow-prone-sector shows
  the "effect" → the original isotropic signal (including Revision 2's) was itself predominantly
  shadow; report as a confirmed-artefact finding (a complete, publishable negative result, same
  framing Revision 2 already committed to for a clean null). Effect present in both arms but larger
  in shadow-prone → report both magnitudes explicitly; a smaller but still-significant shadow-free
  effect is evidence of a genuine (if smaller than naively measured) shelter effect layered under a
  larger shadow contribution — do not round this up to the full isotropic effect size. Contamination
  battery re-fires on the new exposure → gate, same as original Block 0/1, report as artefact.
- **Table / figure target**: Table 1' (shadow-free vs. shadow-prone dose-response, side by side),
  Table 2' (re-run artefact battery), Table 3' (C2 tree-source moderation).
- **Priority**: MUST-RUN.

## Run Order and Milestones

| Milestone | Goal | Runs | Decision Gate | Cost | Risk |
|---|---|---|---|---|---|
| M0a | Join-key gate | B0.1 | STOP if no match | Minutes, same Duo session | Blocking — do not proceed without this |
| M0b | Scoped pull + contamination battery | B0.2-B0.4 | STOP if contamination signature | 1 Duo push (small, ~4.7M rows) + hours of analysis | None beyond the artefact risk itself |
| M1 | Anchor + secondary claim, full control/placebo suite | B1 | Report regardless of sign | 3-4 analyst-days | Effect may be leverage-dependent (top-decile paddocks only) |
| M2 | TSDM validation | B2 | N/A — informational | Under a day, all local/probed data | `FEED_ON_OFFER_RECORD` may be circular (satellite-derived only) |
| M3 (Rev. 3) | Far-field diagnosis + direction-sign check | B0.5a, B0.5b | STOP national extraction if B0.5b agreement <90% | Minutes-hours, reuses existing pilot data, no new PBS pull | Blocking — same-class bug as the already-caught Phase B2 bearing reversal |
| M4 (Rev. 3) | National directional exposure + tree-source extraction | B0.5c, B0.5d | Proceed only after M3 clears | PBS, ~9,280 paddocks x national raster zonal stats — largest new compute item, budget a few PBS jobs | Raster/CRS mismatch between `indices_multi_layer`'s tree source and Block 0's GCH-v2-threshold tree source (different classification logic) |
| M5 (Rev. 3) | Revised anchor: C1' shadow-free vs. shadow-prone + re-run battery + C2 | B1' | Report regardless of sign, per this project's standing practice | Comparable to original M1 (3-4 analyst-days) since estimator is unchanged, only exposure/battery re-run | Effect could turn out to be entirely shadow, entirely real, or split — all three are informative, pre-registered outcomes, not failures of the design |

**Must-run**: M0a, M0b, M1 (historical, informs but does not block Revision 3), M3, M4, M5. M2
nice-to-have but cheap and recommended before write-up.

## Compute and Data Budget
- No GPU. CPU-bound PPML/econometric estimation on gadi.
- One Duo-gated pull, now scoped smaller than Revision 1 estimated (~4.7M rows, not 373M) —
  bundle `FEED_ON_OFFER_RECORD`/`PASTURE_GROWTH_RATE_RECORD`/`PLANT_COMPOSITION_SPAN`/full-window
  `PADDOCK_LOAD_HISTORIES` into the same session.
- Estimated total: ~4-5 analyst-days (up from Revision 1's 3-4, per the review's net budget
  assessment — the join-key/scope fixes save time, the added controls/battery cost more, net +1.5-2
  days).
- Biggest bottleneck: confirming the join key resolves at all (B0.1) — cheap to check, expensive
  to discover after a full pull.

**Revision 3 addendum**: no new Duo/Snowflake pull needed (reuses R002's panel). New cost is
CPU-bound raster zonal extraction over `indices_multi_layer`/`indices_default_windmethod` (43GB+
national tiles) for ~9,280 paddocks, PBS-batched following `extract_zonal_layer.py`'s proven
tile-lookup pattern — same order of magnitude as Block 0's earlier `cover_canopy_height_v2_*`
extraction (8,932/9,280 paddocks). Budget authorized: up to 2,000 SU for this revision's overnight
run (autonomous, ~12h). Smoke-test on a small paddock subset before any full-scale PBS submission,
per `agriwebb-pbs-smoketest-first`.

## Risks and Mitigations
- **Risk**: SPEI-3/6's calibration baseline is ~2-5 years per property (AgriWebb onboarding date
  to present), not the multi-decade climatology standard SPEI methodology assumes.
  **Mitigation**: none available without a longer-history climate pull outside this project's
  paddock-linked source; report explicitly as a within-sample water-balance anomaly rather than a
  standard climatological SPEI, and treat any drought/wet classification built on it as relative
  to each property's own short window.
- **Risk**: join key may not resolve (BINARY vs. TEXT encryption mismatch between V1/V3 tables).
  **Mitigation**: B0.1 checks this first, before any bulk pull.
- **Risk**: the effect may be identified almost entirely by ~59 heavily-treed paddocks (top 1% of
  cover carries 37% of identifying variance). **Mitigation**: binned interaction + leverage-trimmed
  robustness make this visible rather than hidden in a linear coefficient.
- **Risk**: the leading contamination artefact predicts the same sign as the hypothesis.
  **Mitigation**: B0.4's interaction-shaped battery is designed specifically to distinguish them,
  and is reported as co-headline content, not a preliminary footnote.
- **Risk**: property-level clustering understates uncertainty given ~2-3 effective independent
  drought episodes nationally in this window. **Mitigation**: cluster at NRM region/state or use a
  spatially-blocked bootstrap instead.
- **Risk**: numeric thresholds here (80% valid-pixel cutoff, SPEI ≤ −1.0, the specific cover bins)
  remain this plan's own proposed defaults. **Mitigation**: stated explicitly, pre-declared before
  any model is fit.
- **Risk (Revision 3)**: `indices_multi_layer`'s compass-direction convention has not yet been
  ground-truthed in this project, and this exact pipeline has already shipped one direction-sign bug
  (Phase B2's bearing reversal, caught and fixed 2026-09-01). **Mitigation**: B0.5b's ≥90%-agreement
  cross-validation against the pilot's own validated bearing field is a blocking gate, not a
  formality — do not extract national exposure from `indices_multi_layer` until it clears.
- **Risk (Revision 3)**: the far-field (160m+) anomaly found in the shadow pilot is not yet
  explained. **Mitigation**: B0.5a is a blocking diagnostic step specifically so C1' isn't built on
  top of an unexplained pattern; if it can't be resolved, the distance cap narrows rather than the
  plan proceeding on faith.
- **Risk (Revision 3)**: `indices_multi_layer`/`indices_default_windmethod` classify trees using the
  shelterbelts pipeline's own linear/patch-based logic, which differs from the GCH-height-threshold
  tree definition the shadow pilot and Block 0's distance-zone recheck used. **Mitigation**: not
  assumed equivalent — B0.5b's cross-validation checks agreement on the pilot's 30 paddocks before
  either extraction is trusted at scale; a systematic disagreement here should be reported as its own
  finding, not silently reconciled.
- **Risk (Revision 3, threshold set by this plan, not the literature)**: the 90% pixel-agreement bar
  in B0.5b and the 160m distance cap in B0.5c are this plan's own proposed defaults (the former a
  conservative round number given the direction-sign stakes; the latter taken from B1's observed
  low-sun EVI plateau in the pilot, not an independent calibration). **Mitigation**: stated explicitly
  here, pre-declared before B0.5 runs, same practice as the thresholds above.

## Final Checklist
- [x] Main paper table covered (B0-B1), secondary claim named (C1b)
- [x] Contribution reframed to survive an "already known mechanism" objection (dose-response shape,
      positive-control framing — see Paper Storyline)
- [x] Simplicity defended (still one anchor claim; controls added are pre-specified, not a menu)
- [x] The specific failure mode this project already demonstrated (interaction terms aren't
      automatically protected by FE) is named and designed against, not just asserted away
- [x] Nice-to-have (B2) clearly separated from must-run (B0-B1)
- [x] (Revision 3) Shadow control built into the exposure definition itself, not tested post-hoc
- [x] (Revision 3) Direction-sign correctness gated (B0.5b) before any national-scale extraction
- [x] (Revision 3) Far-field anomaly diagnosed (B0.5a) before it can contaminate C1'
- [x] (Revision 3) Original Block 0/1 findings preserved as historical record, not overwritten
