# Idea Review Report — Paddock-FE Drought×Cover Interaction on Pasture Biomass

**Run 2026-08-27, retroactively** — the user caught that `novelty-check` and `idea-review` were
accidentally skipped in the NORA restart and asked for both to be run after the fact, once
`experiment-design` and `refine-research` had already produced `output/refine-logs/FINAL_PROPOSAL.md`.
Nothing has been executed against real data yet, so this still meaningfully gates the work. No
Codex MCP configured; run via a subagent instructed to independently verify claims against source
files and data, not just critique the documents as written.

**Verdict: PROCEED WITH CHANGES.** The core idea is right — this is the best available outcome
variable in the project and a real improvement on the archived investigation's exhausted
cross-section — but the proposal as refined overstated what paddock fixed effects buy, had its
contamination gate on the wrong margin, and would have landed as an unremarkable confirmatory
replication. All fixes are cheap and use data already local or already probed.

## The single most important finding

**Paddock fixed effects do not protect an interaction term the way `FINAL_PROPOSAL.md` claimed.**
Cover drops out of the model (it's time-invariant), but the drought×cover *interaction* is
identified off anything that (a) is fixed within a paddock, (b) correlates with cover, and (c)
modulates drought response — and none of that is differenced out by paddock FE. This project has
**already run exactly this class of design and watched it fail**: the archived investigation's B6
case-crossover made "each paddock its own control" for precisely this reason
("differences out... whatever is driving the negative control"), and returned a robust,
wrong-signed `chill × cover` interaction that got *stronger*, not weaker, under every attempt to
explain it away (entry-lag restriction: OR 1.163, p=9.7×10⁻¹³; true at-risk panel: 1.096,
p=9.4×10⁻⁹). The refine-research pass's headline sentence — "absorbs every time-invariant
confounder in one estimating equation" — asserted a protection this exact dataset has already
disproved once. This needed to be in the proposal as a stated precedent and design constraint, not
left for a reviewer to notice.

Four concrete, time-varying threats to the interaction term, each with a cheap, already-local fix:

1. **Terrain × drought**: cover is +14.1 pp per log-unit slope in this project's own Stage 3
   result (p=8.6×10⁻⁵) — treed paddocks disproportionately contain gullies/drainage lines whose
   drought response has nothing to do with shelter. Fix: add slope/HLI/relief/aspect × drought
   controls from `BETA_PADDOCK_TERRAIN` (already probed, zero new pull).
2. **Pasture type × drought**: unimproved country is +3.4pp more treed (Stage 2, p=0.0008), and
   native vs. sown pasture have different drought physiology. Fix: `PLANT_COMPOSITION_SPAN`
   (already probed) / `pasture_class.csv` (already local) interacted with drought.
3. **Management response to drought**: Stage 2's own distance-moderator result (RR 1.50/1.35 far
   from the operational core vs. 0.91/1.02 near it) says remote treed paddocks are managed
   differently — plausibly a drought reserve (spelled or dumped on). The planned
   destocked-month check is weak here because it *selects on the very management response being
   tested*. Fix: run continuous stocking rate (`PADDOCK_LOAD_HISTORIES`, full 2009–2026 window,
   already trusted) as its own drought×cover **first-stage placebo**, not a covariate (grazing is
   plausibly a mediator — conditioning on it is a bad-control problem).
4. **The retrieval artefact that predicts the exact hypothesized sign**: eucalypt canopy stays
   green through drought while grass browns off; if any canopy signal leaks into the TSDM pixel
   average, drought will show an *artefactual* positive cover interaction — the same sign the
   literature predicts, driven by the same treed tail. The planned B0 gate (amplitude/level check)
   is the wrong shape for an interaction-shaped artefact. PPML specifically is vulnerable: a
   constant additive canopy offset is absorbed by paddock FE under an identity link but produces a
   **spurious multiplicative interaction under PPML** once the grass level falls. Fix: run the
   identical spec under an identity-link/levels model alongside PPML — if γ appears in PPML/log
   but not levels, that's contamination, not biology. Also run the same interaction on a
   mechanism-impossible stratum (non-grazing `PASTURE_STATE`, never-stocked paddocks) and on the
   fractional-cover bands (`MEAN_BARE`/`MEAN_GREEN`/`MEAN_NON_GREEN`, already in the V3 schema).

## Verification of the prior review's factual claims

Independently re-checked against source rather than trusted:
- **Negative control numbers**: confirmed exactly as stated (RR 1.236 vs. 1.190; Moran's *I* 0.325→0.182,
  p=0.001). **One nuance the refine pass overcorrected**: the archive's own Stage 5 language is
  "the standing, unexplained result," not "closed" — the *shelter hypothesis* is dead (negative
  control fired), but *what the confound actually is* remains genuinely, explicitly open after
  eight refuted candidates. `LIT_REVIEW_REPORT.md`'s corrected wording ("not an open puzzle with
  an unknown-but-findable mechanism") is stronger than the archive's own verdict and has been
  softened back (see Corrections below).
- **Dose range**: median cover 2.01% confirmed directly against `analysis_table.parquet`, but the
  framing of it as a "narrow dose range" risk was wrong — SD is 11.4 pp, 79% of variance is
  within-property. **The real, previously-unnamed risk**: 81% of identifying variance comes from
  the top decile of paddocks (~59 paddocks carry 37%), and at the median paddock (13.7 ha, 2%
  cover = 0.27 ha of trees) the entire "treatment" is sub-pixel at CIBO's 80 m grain. The signal
  and the leading contamination risk are carried by the same small set of heavily-treed paddocks.
  Fix: pre-specify a **binned** interaction (0 / >0–2 / 2–5 / 5–10 / 10–20 / >20%) instead of a
  linear term — this also matches the literature's own claim (dos Santos Neto 2023) that the
  response is threshold-shaped, so a linear term was mis-specified anyway.

## New blocking risk the prior rounds missed entirely

`CIBO_HISTORICAL_TSDM_80X80_V3` stores `ENCRYPTED_PADDOCK_ID` as **BINARY**; the older V1 table
stores it as **TEXT** (confirmed in `output/data-scoping/biomass_weight_schema_probe.json`). If
V3's digest doesn't match the archived 64-hex IDs used throughout this project, **there is no join
key and the pull is wasted.** Test with a 100-ID sample query before pulling anything.

## Pull scope was overestimated

373M rows is the *national* table size. Cover/analysis exists for exactly 6,792 beta paddocks; at
roughly one observation per ~5 days over 2017–2026, a server-side ID filter yields an estimated
**~4.7M rows**, not 373M. Scope the pull accordingly (same Duo session, much smaller download).

## The "already known" risk, and how to make this land as a contribution

The drought-buffering mechanism is globally established (Hernández-Salmerón et al. 2022) — a
confirmatory positive result on its own is weak, and (per the artefact risk above) is equally
consistent with biology, terrain, management, and a retrieval artefact. Five ways to convert this
from replication to contribution, highest-value first:
1. **Report the dose-response *shape*** (the binned interaction above) — nobody knows where the
   competition→facilitation crossover sits at the 0–5% cover that describes half of Australian
   grazing paddocks (plot trials use 10–40% cover); this project's data can answer that and no
   meta-analysis of heterogeneous plot trials can.
2. **Reframe as a positive-control/instrument-validity test**: "can a commercial farm-platform +
   commercial satellite biomass product recover a mechanism the literature says is real, at
   national scale?" — publishable whether γ is positive, negative, or null, and pairs naturally
   with the archived mortality investigation as the cautionary half (fired negative control,
   wrong-signed interaction, eight refuted candidates) into a genuine methods paper about the
   limits of platform-data agroecology.
3. **Aridity-gradient heterogeneity** — does the crossover cover fraction shift with mean annual
   rainfall, within one measurement system and one identification strategy (impossible for a
   meta-analysis of heterogeneous plot trials to test cleanly).
4. **Report magnitude in decision units** — kg DM/ha retained per drought-month per 10pp cover,
   netted against the pasture area the trees themselves occupy — a producer-relevant number no
   meta-analysis provides.
5. **Pre-register the direction and the artefact battery together**, so a result that survives is
   worth far more than an unprotected coefficient.

## The TSDM external-validation gap: FINAL_PROPOSAL called it unfixable — it isn't

Candidate validation anchors already sitting in the project's own schema probe
(`output/data-scoping/biomass_weight_schema_probe.json`), not yet checked:
- `PADDOCK_SOURCE.FEED_ON_OFFER_RECORD` — paddock-matched, date-matched, same units
  (`FEED_ON_OFFER_KGDM_HA`) as TSDM. Check the `SOURCE` column for non-satellite-derived values
  (e.g. manual/plate-meter) before assuming this is circular.
- `PADDOCK_SOURCE.PASTURE_GROWTH_RATE_RECORD` — a second comparator on the derivative.
- Public AussieGRASS/Long Paddock modelled pasture growth — independent, national, not ground
  truth but a real external comparator, and already flagged in `NOVELTY_REPORT.md` as an
  unsearched literature gap.
- A free construct-validity battery: does TSDM respond to rainfall with expected lag, is it drawn
  down by stocking rate, does it recover post-destocking, does `BETA_TSDM_80X80` agree with V3 on
  their 544 overlapping paddocks.

## Was cutting the mortality re-fit (previously "C2") the right call?

**Yes, unambiguously** — no covariate refinement on a frozen cross-section can undo a fired
negative control, and the bundling was rhetorical (different outcome/dataset/unit/identification).
**But something was lost and should be cheaply recovered**: the archive's genuinely open question
isn't "does shelter work" (dead) but "what does cover *mark*" — and a plain TSDM level model
(`MEAN_TSDM ~ cover_pp10`, property FE) speaks to that directly, at zero incremental data cost,
since it's already planned as descriptive context. **Promote it from unlabelled context to a
named, pre-registered secondary claim** connected explicitly to the archive's open question. Do
not reinstate the mortality panel, the richer-covariate raster, or any new pull.

## Claims Matrix

| Outcome of Block 0 (join-key + contamination battery) | Outcome of Block 1 (binned interaction) | Allowed claim |
|---|---|---|
| Join key fails | — | No analysis possible; report as a data-access dead end, re-scope |
| Join key OK, contamination signature present (PPML-only artefact, or artefact-stratum shows the same interaction) | — | Stop — report as a measurement-artefact finding, not a biomass finding |
| Join key OK, no contamination | Binned interaction shows a clean, literature-matching crossover, survives terrain/pasture-type/stocking-rate placebos | Full claim: paddock-scale evidence for drought-gated shelter benefit to pasture biomass, at commercial scale, first test of the crossover threshold on working farms |
| Join key OK, no contamination | Interaction present but concentrated only in the top-decile treed paddocks, doesn't survive leverage-trimming | Qualified claim: effect detectable only among heavily-treed paddocks; report the leverage dependence explicitly, don't generalise |
| Join key OK, no contamination | Null interaction, all placebos clean | Clean, publishable null — consistent with this project's established culture of honest null reporting |

## Prioritized TODO

**Blocking (before/during the pull):**
1. Join-key gate — verify `HEX(ENCRYPTED_PADDOCK_ID)` match on a 100-ID sample first.
2. Scope the pull to the 6,792 beta IDs (~4.7M rows), not the full national table. Add
   `FEED_ON_OFFER_RECORD`, `PASTURE_GROWTH_RATE_RECORD`, `PLANT_COMPOSITION_SPAN`, and a
   full-window `PADDOCK_LOAD_HISTORIES` extract to the same Duo session.
3. Replace the linear cover×drought interaction with a pre-specified binned one; pre-declare bins
   now, plus a leverage-trimmed robustness (drop cover >50%, n=86).
4. Rebuild the contamination gate as interaction-shaped (identity-link-vs-PPML comparison;
   mechanism-impossible stratum; fractional-cover bands; valid-pixel-fraction-vs-cover×drought
   check before applying the quality filter) and promote it to co-headline, not a preliminary gate.

**Strongly recommended:**
5. Add terrain × drought and pasture-type × drought as pre-specified controls.
6. Replace the destocked-month check with a stocking-rate first-stage placebo over the full
   `PADDOCK_LOAD_HISTORIES` panel; keep destocked-subsample as secondary.
7. Fix the placebo (permute drought *timing*, not just cover) and clustering (NRM region/state or
   spatially-blocked bootstrap — Australia has ~2-3 effective independent drought episodes in this
   window, not 154 independent property clusters).
8. Address canopy-height-map vintage: pin the acquisition epoch, flag/exclude 2019-20
   fire-affected paddocks.
9. Promote the TSDM level model to a named, pre-registered secondary claim.
10. Run the TSDM validation battery (FEED_ON_OFFER_RECORD, PASTURE_GROWTH_RATE_RECORD, AussieGRASS,
    construct-validity checks) before declaring external validation unfixable.

**Framing:**
11. Delete/qualify "absorbs every time-invariant confounder in one line"; state the actual
    identifying assumption (parallel proportional drought trajectories, conditional on paddock and
    time effects) and cite B6 as this project's own precedent that within-unit designs do not
    automatically protect interaction terms.
12. Align the archive's characterization across all documents: shelter hypothesis closed
    (negative control fired), confounder identity still explicitly open (per the archive's own
    Stage 5 language) — not "closed" outright.
13. Adopt the positive-control/instrument-validity framing and pick a venue that doesn't require
    product-level TSDM validation as a precondition (Agricultural and Forest Meteorology,
    Agricultural Systems, The Rangeland Journal, IJGIS/TGIS for the methods framing — not RSE).

**Net budget impact**: items 1-2 save time (smaller pull than assumed); items 3-10 add roughly
1.5-2 analyst-days on top of the prior 2-3 day estimate, all on data already local or already
probed.
