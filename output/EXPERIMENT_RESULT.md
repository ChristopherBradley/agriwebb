# Experiment Result — Tree Cover and Pasture Biomass (Block 0)

> Plan: `output/EXPERIMENT_PLAN.md` · Tracker: `output/EXPERIMENT_TRACKER.md`
> Track: **B (Spatial / GIScience)** · Date: 2026-08-30
> Runs executed: **R001–R006** (M0a, M0b complete). **Block 1 (R007+, the C1 anchor claim) NOT
> run — gated by design.**
>
> **See Section 7 for Revision 3 (2026-09-02)**: the C1' anchor (a redesigned, shadow-controlled
> version of the claim gated here) WAS run — and reached the same GATED conclusion, independently
> reviewed. Sections 1-6 below are the original Block 0 record, unchanged.

## 1. Summary

Block 0's pre-registered contamination battery (B0.4) fired before the C1 anchor claim (tree
cover × drought interaction on satellite-derived pasture biomass, TSDM) was ever tested. Per
`EXPERIMENT_PLAN.md`'s own stop condition — *"contamination signature → stop, report as a
measurement-artefact finding"* — this investigation halts at Block 0. C1 was never estimated with
its full pre-registered spec, and should not be treated as tested, passed, or failed; it is
**gated out before being run**.

Two of three independent contamination checks flagged a likely retrieval/classification artefact,
not a real shelter-productivity effect:

- **(a) PPML vs identity-link — clean.** The interaction is significant under both link functions
  (PPML coef −0.039, p=0.0001; levels/OLS coef −29.1, p=0.0075), same sign. This rules out the
  specific *multiplicative additive-canopy-offset* artefact the check was designed to catch, but
  does not clear the interaction generally — see (b)/(c).
- **(b) Mechanism-impossible stratum — FLAGGED.** Restricting to 874 paddocks that are either
  non-grazing (`PASTURE_STATE`) or never appear in `PADDOCK_LOAD_HISTORIES` with any stocking
  (52,055 paddock-months, 69 properties), the same interaction is still significant (coef −0.026,
  p=0.013), same sign as the full panel. No grazing occurs on this stratum, so no shelter-
  productivity mechanism can be operating — the effect should have vanished and did not.
- **(c) Fractional-cover bands — FLAGGED for BARE only.** The same interaction significantly
  predicts the satellite's `MEAN_BARE` classification (coef −0.017, p<0.001, both PPML and
  levels), but not `MEAN_GREEN` (p=0.89) or `MEAN_NON_GREEN` (p=0.18). The interaction is bleeding
  into the retrieval product's bare-ground classification specifically, not into biomass
  generally — consistent with a canopy/shadow pixel misclassification that scales with drought
  (e.g. shadow or edge pixels near trees are read as less "bare" when the surrounding paddock is
  drying out and true bare ground is expanding everywhere else).

## 2. Per-Check Outcomes

| Check | Purpose | Result | Verdict |
|---|---|---|---|
| R001 (B0.1) — join-key gate | Confirm `HEX_ENCODE(ENCRYPTED_PADDOCK_ID)` resolves against CIBO V3 | 92/100 sample IDs matched, 64,860 rows | ✅ PASS |
| R002 (B0.2) — scoped pull | Land CIBO TSDM + FEED_ON_OFFER + PASTURE_GROWTH_RATE + PLANT_COMPOSITION + PADDOCK_LOAD_HISTORIES | All 5 tables landed, ~10.1M rows total | ✅ DONE |
| R003 (B0.3) — valid-pixel filter neutrality | Test whether ≥80% valid-pixel filter responds to cover×drought before applying it | No signature (p=0.41); 96.5% retained at ≥80% | ✅ PASS — filter is neutral |
| R004 (B0.4a) — PPML vs identity-link | γ present in PPML but absent in levels would flag a multiplicative canopy-offset artefact | Both significant, same sign | ✅ PASS — not this specific artefact |
| R005 (B0.4b) — mechanism-impossible stratum | γ should vanish where no grazing/shelter mechanism can operate | γ survives (p=0.013) | ❌ **FLAGGED** |
| R006 (B0.4c) — fractional-cover bands | γ should not predict the retrieval product's own cover classification | BARE flagged (p<0.001); GREEN, NON_GREEN clean | ❌ **FLAGGED (partial)** |

**Gate outcome**: per `EXPERIMENT_PLAN.md`, any single B0.4 sub-check firing is sufficient to stop
before Block 1. Two independent sub-checks fired here.

## 3. Key Numbers

### Analysis panel (post R003 filter)
384,369 paddock-months · 6,451 paddocks · 92 properties · SPEI-3/6 coverage 2021-01 to 2026-03
(94/110 properties; see calibration-baseline caveat in `EXPERIMENT_PLAN.md`'s Block 1 correction).
Paddock + month-of-sample fixed effects, property-clustered SEs throughout Block 0.

### Contamination battery detail
| Check | Sample | n obs | n paddocks | γ (PPML) | SE | p |
|---|---|---|---|---|---|---|
| (a) full panel | all | 384,369 | 6,451 | −0.0390 | 0.0102 | 0.0001 |
| (b) mechanism-impossible | non-grazing/never-stocked | 52,055 | 874 | −0.0260 | 0.0104 | 0.0127 |
| (c) BARE | all | 384,369 | 6,451 | −0.0171 | 0.0043 | <0.001 |
| (c) GREEN | all | 384,369 | 6,451 | 0.0009 | 0.0062 | 0.888 |
| (c) NON_GREEN | all | 384,369 | 6,451 | −0.0083 | 0.0062 | 0.177 |

Full detail: `output/experiment/data/b0_4_contamination_battery.json`.

## 4. Interpretation

The pattern is specific rather than diffuse: it is not that the cover×drought interaction is
noisy or weakly identified everywhere — it is significant, stable in sign, and survives a link-
function change. What it fails is a test of *where the effect can mechanistically come from*: it
persists on land with no grazing, and it shows up in the satellite product's own bare-ground
classification but not its green/non-green classification. That combination points at the
retrieval/classification layer (CIBO's fractional-cover algorithm near tree canopy edges), not at
pasture ecology.

This is the **second** independent investigation in this project where a pre-registered negative
control fired rather than staying clean — the archived mortality investigation's shelter-effect
claim was sunk the same way (see [[agriwebb-mortality-negative-control]]:
`output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/EXPERIMENT_RESULT.md`). Two
different outcome variables (mortality, satellite biomass), two different data pipelines, same
structural failure mode: an association between tree cover and an outcome that survives every
adjustment except a test of whether the proposed mechanism could physically be operating on the
subsample where it fired anyway.

## 5. Follow-Up: Is the Contamination Distance-Dependent? (2026-08-30, user-directed)

User question: is there a distance from canopy far enough to avoid the retrieval artefact but
close enough that a real shelter effect could still operate? Tested with a genuine spatial
exposure — per-paddock distance-from-canopy zone fractions built from Meta DINOv3 Global Canopy
Height v2 (national, 1.19m; `compute_canopy_distance_zones.py`, PBS job, 8,932/9,280 paddocks) —
replacing aggregate `cover_pp10` with `near_pct` (0-40m from canopy) and `shelter_pct` (40-160m)
in the same B0.4(b)/(c) checks (`run_b04_distance_zone_recheck.py`).

**CIBO has no pixel-level TSDM** (confirmed: it's a zonal statistic, see Section 1), so this
couldn't test distance against the outcome directly — only replace the paddock-level exposure with
a spatially-resolved one.

| Check | `cover_pp10` (original) | `near_pct` (0-40m) | `shelter_pct` (40-160m) |
|---|---|---|---|
| (b) mechanism-impossible stratum | p=0.013 **flagged** | p=0.16 clean | p=0.59 clean |
| (c) BARE band | p<0.001 **flagged**, coef -0.017 | p<0.001 **flagged**, coef -0.0009 | p<0.001 **flagged**, coef **+0.0006** (sign flips) |

**Mixed result — one gate clears, one doesn't.** The mechanism-impossible-stratum signature does
not reproduce with either distance-based exposure (and this version has more statistical power,
2,476 vs. 874 paddocks, so it's not just an underpowered null) — that specific piece of evidence
against C1 looks fragile to the exposure's functional form. But the BARE-band signature persists
in `shelter_pct` too, with the sign flipped rather than attenuating toward zero.

**Caveat that limits how much this second result can be trusted at face value**: `near_pct` and
`shelter_pct` are correlated at -0.54 (both are slices of the same paddock's canopy configuration,
not independent measurements). The sign-flipped-but-still-significant `shelter_pct` result is
consistent with two different explanations that haven't been distinguished: (i) shadow/mixed-pixel
contamination genuinely extends past 160m (plausible for tall trees at low sun angles), or (ii)
`shelter_pct`'s coefficient is mechanically picking up "not near_pct" rather than an independently
contaminated far zone. A joint regression (both exposures in one model) or pushing bands further
out (300m+) would distinguish these — not yet done.

**Bottom line**: distance from canopy alone does not cleanly rescue C1. There is a real signal
that contamination concentrates near canopy, matching intuition, but the proposed "far enough"
zone (40-160m) is not actually clean on the BARE check, so a real C1 test still cannot proceed on
this basis alone without further work isolating the far-zone effect.

Full detail: `output/experiment/data/b0_4_distance_zone_recheck.json`.

## 6. What Was Not Tested

C1's actual pre-registered spec (binned cover×drought interaction, terrain/pasture-type controls,
NRM-region clustering, leverage-trimmed robustness, drought-timing randomization inference) was
never run. Nothing here should be read as C1 "failing" in the sense the archived mortality
investigation's C1 failed (wrong sign, survived every check) — this is earlier and more basic:
the diagnostic scaffolding built specifically to catch measurement artefacts caught one before the
claim was tested at all.

## 7. Revision 3 (2026-09-02): Directional Shelter Exposure — Same Verdict, More Carefully Tested

> Track: **B (Spatial / GIScience)** · Autonomous overnight run, user-authorized up to 2000 SU.
> Runs executed: **R020–R029** plus an independent-review pass and a robustness follow-up.
> Full design: `EXPERIMENT_PLAN.md`'s Revision 3 addendum and Block 0.5 / Block 1' sections.
> Full run-by-run detail: `EXPERIMENT_TRACKER.md`'s Revision 3 section.

### 7.1 Summary

Section 5 above left an open question: is the near-canopy contamination signature (Section 5's
`shelter_pct` BARE-band result) actually a cast-shadow artefact, and could a shelter exposure be
built that rules that out by construction rather than testing for it after the fact? A separate
30-paddock Sentinel-2 pilot (`agriwebb-shadow-distance-pilot` memory) confirmed, three independent
ways, that cast shadow explains a real share of near-canopy vegetation-index depression. Revision 3
used that finding to redesign the exposure: shelter measured only from the compass sector that is
structurally shadow-free at these paddocks' latitudes (all at/south of the Tropic of Capricorn, so
the sun sits in the northern sky essentially year-round — a tree's shadow falls south of it, not
north), built and validated at national scale, then tested against the same CIBO TSDM panel Block 0
already pulled.

**Result: C1' does not survive.** No significant TSDM effect under PPML in either compass sector,
and the re-run contamination battery fires strongly on two of three fractional-cover bands — now the
**third** time in this project's history a pre-registered negative control has caught a tree-cover×
outcome claim rather than staying clean (see [[agriwebb-mortality-negative-control]],
Section 4 above). An independent review (fresh agent, no shared context) confirmed this is the
correct reading of the plan's own pre-registered rules, and a follow-up robustness check confirmed
the contamination finding is not an artefact of an unused control or a questionable clustering
choice. This is reported as a **gated/artefact finding**, not a partial or ambiguous result.

### 7.2 Method: what changed from Section 5's exposure

| | Section 5 (`shelter_pct`) | Revision 3 (`pct_shadow_free_sheltered`) |
|---|---|---|
| Direction-aware? | No — isotropic distance band | Yes — split by compass sector |
| Distance cap | 160m (arbitrary band edge) | 160m (matches the shadow pilot's own low-sun EVI plateau) |
| Shadow control | None (tested for contamination after the fact) | Built into the exposure definition itself |
| Scale | 8,932/9,280 paddocks | 8,932/9,280 paddocks (shelter distance) + 8,739/9,280 (tree-source typing) |
| Source | Global Canopy Height v2 | Global Canopy Height v2 (direct), after a compass-direction cross-validation against the sibling `shelterbelts` repo's national rasters failed its pre-declared bar (see 7.3) |

### 7.3 Direction-sign validation (R021) — a real, decisive, partially negative result

Before trusting the sibling `shelterbelts` repo's national directional-shelter rasters
(`indices_multi_layer`, confirmed continent-wide for the first time this session), its compass
convention was cross-validated against this project's own already-validated per-pixel bearing field
(from the shadow pilot). Result: the direction was resolved with high confidence (a ~3x hit-rate gap
between the two possible conventions), but absolute pixel-agreement was only 63.6%, short of the
pre-declared 90% bar — read as a tree-definition/reach-length mismatch between the two pipelines'
tree classifications, not a repeat of an earlier direction-sign bug this project had already caught
once (Phase B2, shadow pilot). **This correctly triggered the plan's own pre-registered fallback**:
national exposure extraction used Global Canopy Height v2 directly instead of `indices_multi_layer`.
Full detail: `output/experiment/data/r021_direction_validation.json`.

### 7.4 Far-field anomaly (R020) — resolved enough to proceed safely

The shadow pilot had also found an unexplained EVI anomaly beyond 160m that didn't fit a shadow
explanation. A leave-one-paddock-out diagnostic found this anomaly is ~89% driven by a single
outlier paddock (10.7ha, notably one of the pilot's most northerly/low-latitude paddocks — plausibly
where the "sun always north" assumption is weakest) — not a broad landscape-scale gradient, which
de-risked proceeding with the 160m distance cap. A fuller terrain-correlation check remains blocked
on a Snowflake/Duo pull that needs the user present. Full detail:
`output/experiment/data/r020_farfield_summary.json`.

### 7.5 Key numbers: the anchor and its re-run contamination battery

Panel: 480,902 paddock-months, 8,069 paddocks, 94 properties (same CIBO TSDM source and valid-pixel
filter as Block 0; **linear exposure**, not yet the full pre-declared binned/controlled spec — see
7.7). Paddock + period fixed effects, PPML primary / OLS-levels secondary.

| Run | Exposure | Estimator | Coef | p | Verdict |
|---|---|---|---|---|---|
| R024 (C1' anchor) | shadow-free sector | PPML, property-clustered | −0.000487 | 0.110 | Not significant |
| R024, robustness | shadow-free sector | PPML, state-approx clustered (6 clusters) | −0.000487 | 0.013 | **See 7.6 — likely a too-few-clusters artefact, not treated as evidence** |
| R025 (comparison arm) | shadow-prone sector | PPML, property-clustered | −0.000567 | 0.099 | Not significant |
| R027 (corrected stratum) | shadow-free sector | PPML, non-vegetated `PASTURE_STATE` only | +0.000376 | 0.283 | Clean null — gate clears, as it should |
| R028 (BARE) | shadow-free sector | PPML | −0.000373 | 0.071 | Borderline |
| R028 (GREEN) | shadow-free sector | PPML | −0.001085 | 0.0015 | **Fires** |
| R028 (NON_GREEN) | shadow-free sector | PPML | +0.001481 | 1.4e-5 | **Fires strongly** |
| R029 (C2 moderator) | shadow-free × tree-source-linear | PPML | 1.2e-5 | 0.413 | Not significant (moot — anchor already null) |

Both R024 and R025 are similar in magnitude and wrong-signed relative to the literature-predicted
"shelter buffers drought" direction — neither shows the "shadow-prone much bigger than shadow-free"
pattern pure cast-shadow contamination would predict, but neither clears significance either.

Full raw output: `output/experiment/data/block1_prime_directional_battery.json`.

### 7.6 Robustness follow-up (`run_c1prime_robustness_v2.py`)

Two gaps the independent review found between what was pre-registered and what was actually run:

1. **Clustering**: the original run clustered at property (`ENCRYPTED_FARM_ID`, 94 clusters),
   inherited unchanged from the preliminary battery script it was adapted from — not the
   NRM-region/state clustering `EXPERIMENT_PLAN.md` literally pre-registers for Block 1'. Re-run
   with an approximate-state variable derived from lat/lon (6 clusters, straight-line approximations
   of Australia's mostly-genuinely-straight inland state borders — used only for coarser SE
   clustering, not as a geographic claim). **Result: R024's p-value became "significant" (0.013),
   but this should not be trusted as new evidence** — its standard error *shrank* going from 94 to 6
   clusters (0.000305 → 0.000196), the textbook symptom of cluster-robust (CRV1) SEs becoming
   unreliable with too few clusters (rule of thumb: needs ~30-50+). Neither clustering choice used
   tonight is fully satisfactory; a proper fix (wild cluster bootstrap, or genuine NRM regions
   giving 15-20+ clusters) is a legitimate further step, not completed. **The anchor's significance
   should be read as unresolved by clustering choice, not flipped to positive.**
2. **Pasture-type control**: `PLANT_COMPOSITION_SPAN` was already local but unused, despite
   original Block 1's own design pre-declaring a pasture-type×drought control. Added a
   plant-diversity:drought term to the R028 refit. **Result: GREEN (p=0.0050) and NON_GREEN
   (p=0.0040) contamination signatures survive** both the added control and the alternative
   clustering — this is the more important result of the two, since it's the contamination finding
   (not the null anchor) that actually drives the GATE verdict, and it converts "unlikely to be
   rescued by fuller controls" from an assertion into a demonstrated fact.

Full raw output: `output/experiment/data/block1_prime_robustness_v2.json`.

### 7.7 Independent review

A fresh agent (isolated worktree, no shared conversation context, instructed to be skeptical in both
directions rather than assume the tracker's own verdict was correct) reviewed the plan, code, and raw
results directly. It confirmed GATE is the literal, correct application of the plan's own
unconditional pre-registered rule (*"contamination battery re-fires on the new exposure → gate,
report as artefact"*), and added two points not previously in this project's framing:

- **Scope limitation**: the shadow-free/shadow-prone split tests cast shadow specifically, not a
  general artefact-vs-real discriminator. A genuine wind-shelter (microclimate) mechanism would run
  along the *prevailing-wind* axis (often westerly in southern Australia), not the sun's north-south
  axis, and would not necessarily separate cleanly on this design. This doesn't change the null
  result found here, but the design should not be read as having ruled out all non-shadow artefacts.
- **New confound hypothesis**: canopy in these paddocks may be disproportionately located at paddock
  *boundaries* (shelterbelts, fencelines), so the shelter-distance exposure could be entangled with
  "near-paddock-edge generally" (fencelines, gates, stock camps, tracks) rather than trees
  specifically — mechanically consistent with GREEN(−)/NON_GREEN(+)'s near-mirror-swap pattern (a
  spectral-classification/edge effect, not a season- or shadow-specific one), and would explain why
  *both* compass sectors came back null regardless of direction. This reinforces GATE via an
  independent pathway; it does not rescue the claim.

### 7.8 What Revision 3 still did not test

Same category of gap as Section 6, now one level more specific: the full pre-declared BINNED
exposure with terrain controls (blocked — `BETA_PADDOCK_TERRAIN` needs a live Snowflake/Duo session),
stocking-rate placebo, drought-timing randomization inference, and leverage-trimmed robustness were
not run against the new directional exposure. Given a contamination signature this strong (GREEN
p=0.0015→0.0050, NON_GREEN p<0.0001→0.0040, surviving one added control and a materially different
clustering scheme already), these are very unlikely to reverse the GATE verdict — but "very unlikely"
is a judgment, not a demonstrated fact, and should be stated as such in any further use of this
result.

### 7.9 Follow-up diagnostics (2026-09-03, via `/spatial-analysis`)

Two peripheral uncertainties the independent review left open were checked the next morning, with
the user present and available:

- **Terrain correlation for the far-field anomaly (R020's originally-blocked part, unblocked once
  the full terrain field set was found already-local for all 30 pilot paddocks)**: none of six
  terrain fields (slope, steepness, relief, elevation, Heat Load Index, curvature) correlate
  significantly with the anomaly, with or without the one dominant outlier paddock included
  (all p > 0.09). Second independent line of evidence, alongside R020's own leave-one-out result,
  that the far-field anomaly is paddock-specific rather than a systematic pattern.
- **The independent reviewer's paddock-edge confound hypothesis — tested, NOT supported.** Canopy
  pixels are closer to the paddock boundary than the rest of the paddock's interior in 17/30
  paddocks, farther in 13/30 (paired Wilcoxon across paddocks, p=0.221) — essentially a coin flip,
  not a systematic pattern. This rules out one plausible alternative explanation for the GREEN/
  NON_GREEN contamination finding, without identifying what does explain it; the finding is most
  simply read as a near-canopy retrieval effect that doesn't depend on paddock-edge proximity
  specifically.

Full detail: `output/spatial-analysis/analysis_report.md`, `output/spatial-analysis/q1_terrain_correlation.json`,
`output/spatial-analysis/q2_boundary_proximity.json`. Neither check changes the GATE verdict — both
were diagnostic follow-ups on peripheral uncertainty, not the main C1' result.

### 7.10 Bottom line

Three independent design generations — the archived mortality investigation, Block 0's isotropic
`cover_pp10`, and now Revision 3's shadow-controlled directional exposure — have each hit a firing
negative control on a tree-cover×pasture-outcome claim in this project's data ecosystem. Revision 3
was, by design, the most careful of the three: it built the shadow explanation out of the exposure
itself rather than testing for it afterward, used a corrected mechanism-impossible stratum, and had
its conclusion independently reviewed before being written up. The result is not an inconclusive or
underpowered null — it is a specific, well-evidenced artefact finding (GREEN/NON_GREEN retrieval
sensitivity to the shelter exposure, independent of TSDM), reported honestly rather than as a partial
success.
