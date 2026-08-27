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
**Date**: 2026-08-27 (Revision 2)
**Upstream**: `output/LIT_REVIEW_REPORT.md`, `output/IDEA_REPORT.md`,
`output/NOVELTY_REPORT.md` (8/10, PROCEED), `output/IDEA_REVIEW_REPORT.md` (PROCEED WITH CHANGES —
read in full), `output/refine-logs/FINAL_PROPOSAL.md`.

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

**Not claimed**: resolution of the archived mortality puzzle (unchanged from Revision 1); that
paddock FE alone identifies C1 without the additional controls in B1/B2.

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
- **Dataset / task**: paddock-month TSDM panel (post-B0); SILO SPEI-3/6 (already local) defining
  drought/wet periods per property; `BETA_PADDOCK_TERRAIN` (slope, HLI, relief, aspect, already
  probed) and `PLANT_COMPOSITION_SPAN`/`pasture_class.csv` (already local) as pre-specified
  terrain/pasture-type × drought controls; full-window `PADDOCK_LOAD_HISTORIES` stocking rate as a
  first-stage placebo.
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

## Run Order and Milestones

| Milestone | Goal | Runs | Decision Gate | Cost | Risk |
|---|---|---|---|---|---|
| M0a | Join-key gate | B0.1 | STOP if no match | Minutes, same Duo session | Blocking — do not proceed without this |
| M0b | Scoped pull + contamination battery | B0.2-B0.4 | STOP if contamination signature | 1 Duo push (small, ~4.7M rows) + hours of analysis | None beyond the artefact risk itself |
| M1 | Anchor + secondary claim, full control/placebo suite | B1 | Report regardless of sign | 3-4 analyst-days | Effect may be leverage-dependent (top-decile paddocks only) |
| M2 | TSDM validation | B2 | N/A — informational | Under a day, all local/probed data | `FEED_ON_OFFER_RECORD` may be circular (satellite-derived only) |

**Must-run**: M0a, M0b, M1. M2 nice-to-have but cheap and recommended before write-up.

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

## Risks and Mitigations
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

## Final Checklist
- [x] Main paper table covered (B0-B1), secondary claim named (C1b)
- [x] Contribution reframed to survive an "already known mechanism" objection (dose-response shape,
      positive-control framing — see Paper Storyline)
- [x] Simplicity defended (still one anchor claim; controls added are pre-specified, not a menu)
- [x] The specific failure mode this project already demonstrated (interaction terms aren't
      automatically protected by FE) is named and designed against, not just asserted away
- [x] Nice-to-have (B2) clearly separated from must-run (B0-B1)
