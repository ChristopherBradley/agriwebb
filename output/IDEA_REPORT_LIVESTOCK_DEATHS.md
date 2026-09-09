# Research Idea Report — Livestock Deaths as Outcome, Post-Biomass-Gate

> **CORRECTION (2026-09-04, after `idea-review`): Idea 1 is REVISE, not a safe top pick.**
> `output/IDEA_REVIEW_REPORT_LIVESTOCK_DEATHS.md` found Idea 1's central premise factually
> wrong: the exact test it proposes — pull `CREATION_DATE`, build a delay measure, test whether
> it correlates with cover and whether low-delay records attenuate `chill×cover` — was **already
> run** in the archive (`EXPERIMENT_RESULT_STAGE3.md`, R057–R060), using the same columns, and
> came back **negative on both counts** (R057: delay vs. cover p=0.83; R058: short-lag records
> make the interaction *stronger*, OR 1.163 p=9.7e-13, not weaker). Re-running it would spend a
> real Duo-gated Snowflake pull re-deriving an already-documented, already-closed result. Only
> Idea 1's third bullet (does the new cross-source disagreement rate correlate with cover?)
> survives, and it needs zero new pull — folded into **Idea 2** below, which is undamaged by
> this finding and is now the recommended next idea to refine. See the review for full detail
> and source verification.

**Direction**: livestock deaths/mortality as the outcome variable for the tree-cover shelter
effect on AgriWebb beta farms, now that pasture biomass (this project's Gap 1) is GATED for the
third time and EVI/DEA work is paused.
**Generated**: 2026-09-04.
**Ideas evaluated**: 7 generated and carried to feasibility/novelty review (a narrower brainstorm
than the biomass report's 14 — this direction is better-scoped by two prior investigations, so
quality took priority over hitting a fixed count) → 7 survived filtering → 0 piloted (no
real-data runs; that's `experiment-design`/`deploy-experiment`'s job) → 4 recommended for
near-term execution, 3 kept as sequenced follow-ons.

**Process note**: Codex MCP is not configured in this environment (confirmed via `ToolSearch`
this session). Brainstorming, feasibility filtering, and novelty checks below were done directly
against project source files (not summaries) plus `mcp__claude_ai_Consensus__search`, per this
skill's own documented fallback when no external LLM is available. No GPU/pilot phase applies —
this is observational Snowflake/remote-sensing statistics.

**Everything below was read directly from source, not re-derived from memory**:
`output/LIT_REVIEW_REPORT.md`, `output/IDEA_REVIEW_REPORT.md`, `output/refine-logs/FINAL_PROPOSAL.md`,
`output/AGRIWEBB_DATA_INVENTORY.md`, `output/archive/2026-08-27_shelterbelt-mortality-stage1-5/`
(`LIVESTOCK_DEATHS.md`, `experiment/EXPERIMENT_RESULT_STAGE2.md`, `EXPERIMENT_RESULT_STAGE5.md`),
`output/LIVESTOCK_DEATHS_ATTRIBUTION.md`, `src/agriwebb/run_coldstress_casecrossover.py`.

## Landscape Summary

This project has now run the shelter-vs-livestock question three separate ways and gotten three
separate, structurally-related failures — that history is the real landscape here, more than the
external literature (already well-covered by `LIT_REVIEW_REPORT.md`, not re-searched):

1. **Stage 1 cross-section**: cover positively (wrong-signed) predicts all-cause mortality;
   Stage 1's own negative control fired in confined settings where shelter is physically
   impossible (RR 1.236 vs. 1.190 main effect) — the *shelter* hypothesis is dead here.
2. **B6 case-crossover** (`run_coldstress_casecrossover.py`, still in `src/agriwebb/`, reusable
   as-is): a time-stratified design where every death record is its own stratum and controls are
   the same paddock's own occupied days — by construction this differences out paddock, season,
   year, terrain, distance-from-homestead, species and management, leaving only the `chill×cover`
   interaction identified. Result: robust, wrong-signed (`chill×cover` OR 1.130, p=3.5e-11,
   strongest specification), and it **got stronger**, not weaker, under every restriction tried
   (entry-lag: OR 1.163, p=9.7e-13; true at-risk panel: OR 1.096, p=9.4e-9).
3. **Stage 2's own falsification chase (R049-R050) found the leading explanation for #2, but never
   finished testing it.** `OBSERVATION_DATE` is a discovery date, not a death date: 83% of records
   have `OBSERVATION_DATE == DISPOSAL_DATE`, timestamps scatter through the day (app-entry
   signature), and deaths are recorded on a weekday 5.7x more than expected by chance
   (OR 0.442 for weekend, p=2.6e-120). The archive's own words: **"that delay plausibly grows with
   canopy cover and remoteness — which is the leading explanation for the wrong-signed
   interaction."** R050 tested only whether cover modifies the *weekday* recording pattern
   specifically (it doesn't, p=0.16) — but the archive is explicit that this "rules out only the
   crudest version of the mechanism, not delay generally." **No test using an actual delay
   measure was ever run**, because `CREATION_DATE`/`LATEST_EVENT_DATE` were never pulled
   (confirmed absent from the local `DEATH_RECORD_MOB`/`DEATH_RECORD_IAM` files, per
   `AGRIWEBB_DATA_INVENTORY.md`). This is the single most important unfinished thread in the
   entire project's livestock-death work, and it is the anchor of Idea 1 below.
4. **Stage 5's lambing-season finding (R069) was downgraded to unsupported** for a specific,
   diagnosed, fixable reason: its exposure denominator (`ANIMAL_LOAD_PER_PADDOCK_DAILY`) turns out
   to cover only an 8-month window in 2021, applied to a 2021-2026 death panel — not a bug in the
   finding's logic, a bug in which exposure table it used. `PADDOCK_LOAD_HISTORIES` (the trusted,
   already-local, 2009-2026 exposure table this whole project's death-attribution work already
   runs on) was never substituted in. This is Idea 4 below.
5. **What's genuinely new since all of this was written**: `output/LIVESTOCK_DEATHS_ATTRIBUTION.md`
   (this session) fixed a real dedup bug (true mob/iam attribution is ~94-98%, not the ~44%/9.8%
   the archive used) and — more relevant to ideation — now carries a **per-paddock cross-source
   agreement flag** (`death_source`, `deaths_head_agree`/`_disagree`/`_single_source`) built from
   comparing `PADDOCK_LOAD_HISTORIES` against `PADDOCK_DURATION` independently. This wasn't
   available to any of the five archived stages. Its most interesting property for ideation isn't
   "which death happened where" (already used for that) — it's that a paddock's *disagreement
   rate* is itself a data-quality signal: a paddock where two independent AgriWebb occupancy
   systems can't agree where the mob was is plausibly a poorly-monitored paddock, generally. That
   makes it a candidate **second, independent proxy for the same "monitoring quality" latent
   variable** that #3's detection-delay mechanism is chasing — a genuinely new cross-check no
   prior stage could run.

No idea below proposing a `something × cover` interaction on a within-unit-FE design is presented
as safe by default. Per `output/IDEA_REVIEW_REPORT.md`'s hard lesson, confirmed again by
`run_coldstress_casecrossover.py`'s own docstring ("cover's MAIN effect is not identified here at
all. Only the interaction is."): paddock/unit FE (case-crossover included) protects a *level*
term, not an *interaction* term. Any interaction-shaped idea below states explicitly how it
avoids reproducing B6's specific failure, or is flagged HIGH risk with that stated as the
predicted outcome.

## Recommended Ideas (ranked)

### Idea 1: Test the detection-delay artefact directly — the archive's own unfinished lead
- **Hypothesis**: the wrong-signed `chill×cover` interaction (and possibly the Stage 1
  cross-sectional association) is an artefact of discovery delay, not biology — treed and remote
  paddocks take longer to muster/inspect, so a death there is discovered (and its `OBSERVATION_DATE`
  logged) further after the true death, which both attenuates the true weather signal (already
  observed: the chill main effect is null/weak) and can manufacture a spurious interaction with
  anything correlated with delay, cover included.
- **Minimum experiment**: pull `CREATION_DATE`/`LATEST_EVENT_DATE` for `DEATH_RECORD_MOB`/
  `DEATH_RECORD_IAM` (same views already queried, just two more columns — cheap, single Duo
  session). Construct `delay = CREATION_DATE - OBSERVATION_DATE` as an explicit variable (not the
  crude weekday proxy R049/R050 used). Test: (a) does `delay` correlate with `cover_pp10`
  directly, controlling for farm? (b) does re-running B6's case-crossover on the
  short-delay-only subset (or with `delay` as a stratum-level covariate) attenuate or flip
  `chill×cover`? (c) as a novel cross-check unavailable to any prior stage, does
  `LIVESTOCK_DEATHS_ATTRIBUTION.md`'s per-paddock disagreement rate (`deaths_head_disagree /
  deaths_head`) independently correlate with both `cover_pp10` and `delay` — i.e. do two
  unrelated monitoring-quality proxies agree with each other?
- **Expected outcome**: POSITIVE signal (delay correlates with cover and disagreement rate, and
  attenuates `chill×cover` toward null) would be this project's first genuinely explanatory
  finding after three gated attempts — closes the archive's own "standing, unexplained result."
  NEGATIVE signal (delay doesn't correlate with cover, or the interaction survives delay
  adjustment) is also valuable: it would rule out the archive's own leading candidate explanation
  cleanly, narrowing the confound-identity search further than any of the eight already-refuted
  candidates.
- **Novelty**: 7/10 (full `novelty-check` pass, `output/NOVELTY_REPORT_LIVESTOCK_DEATHS.md`,
  2026-09-04 — raised from this pass's own provisional 6/10). **Verdict: PROCEED.**
  Detection/reporting-delay as a mortality-data-quality issue is a well-established problem class
  in livestock surveillance (Struchen et al. 2015/2017 on Swiss cattle mortality timeliness; Eze
  et al. 2024 comparing CTS vs. fallen-stock registries; Vial et al. 2014 on Swiss slaughterhouse
  reporting bias) — not novel on its own. But testing delay as the *specific* explanation for an
  already-observed wrong-signed shelter-cover interaction, cross-validated against a second,
  independent monitoring-quality proxy (cross-source occupancy disagreement), was not found
  anywhere — the closest conceptual analog (immortal-time bias from exposure-timing
  misalignment, Sheridan et al. 2023) is a different mechanism applied to a main effect, not an
  interaction. Closest prior work: this project's own Stage 2/3 (partial test, explicitly left
  unfinished).
- **Feasibility**: HIGH. One small, cheap Duo-gated pull (same table, two more columns);
  everything else (cover, B6 machinery, corrected death-attribution disagreement flags) already
  local. `output/data-scoping/` already has the schema-probe pattern to follow.
- **Risk**: MEDIUM. Devil's advocate: `CREATION_DATE` mixes true discovery delay with pure
  data-entry batching noise (46.7% of `CREATION_DATE`s fall on Mondays per Stage 3 — a
  once-a-week office-admin pattern, not necessarily "when the farmer found the animal"). A null
  result on `delay` could mean "delay isn't the mechanism" or could mean "this delay proxy is too
  noisy to detect it" — the report should be explicit about which, not claim a clean negative.
- **Contribution type**: diagnostic / explanatory finding.
- **Why we should do this**: it is the single most load-bearing unfinished thread in the
  project's own history, cheap to run, and either outcome (explains the puzzle, or closes off the
  leading candidate) is real forward progress — unlike a bare heat-stress rerun, which mostly
  just re-asks a question this project already has strong priors about.

### Idea 2: Triangulate across this project's three independently-gated "wrong-signed cover" findings
- **Hypothesis**: the Stage 1 mortality cross-section, the B6 `chill×cover` interaction, and the
  biomass work's `MEAN_BARE`-band contamination signature are not three unrelated artefacts — they
  are the same small set of paddocks (heavily-treed, remote, poorly-monitored, or all three)
  showing up as a "wrong-signed cover effect" in whichever outcome and pipeline happens to be
  tested, because cover in this dataset is a marker for that latent paddock type generally.
- **Minimum experiment**: at the paddock level, join (a) Stage 1's cover-mortality residual/
  leverage per paddock, (b) B6's per-paddock contribution to the `chill×cover` fit, and (c) the
  biomass work's per-paddock `MEAN_BARE` contamination residual (`output/EXPERIMENT_RESULT.md`'s
  B0.4 battery) — all three are already computed and local, no new pull. Test whether "artefact
  strength" correlates across the three, and whether it's better explained by cover, remoteness/
  distance-from-homestead (already in the archive's analysis table), or Idea 1's delay/
  disagreement-rate proxies than by any outcome-specific mechanism.
- **Expected outcome**: a genuinely new meta-finding either way — either this project's three
  "failures" are one failure wearing three faces (a strong, generalizable methods contribution
  about administrative-plus-satellite agricultural data), or they are three independent problems
  (also worth stating plainly, since it would mean each needs its own fix rather than one).
- **Novelty**: 8/10. General cautions about satellite-data pitfalls for causal inference are
  well-established (Jain 2020, "The Benefits and Pitfalls of Using Satellite Data for Causal
  Inference"; Wuepper et al. 2025, "Satellite Data in Agricultural and Environmental Economics" —
  both found via Consensus this session) but neither, nor anything else found, does the specific
  thing this idea proposes: testing whether independently-run pipelines on the *same* underlying
  paddock set, on a commercial farm-management platform, share a common confound signature. That
  specific triangulation looks unexplored.
- **Feasibility**: HIGH — zero new pull, all three inputs already exist as local parquet/CSV/JSON.
  Main cost is careful paddock-ID reconciliation across three pipelines built at different times
  with different paddock-ID conventions (a real but bounded engineering cost, not a data
  availability problem).
- **Risk**: MEDIUM-HIGH on delivering a *clean* answer — the three pipelines don't share the same
  paddock universe or sample size, so power for a cross-pipeline correlation may be low, and a
  null correlation wouldn't necessarily mean "no shared cause," just "not measurably shared with
  this much data." Report the null honestly if it lands there.
- **Contribution type**: diagnostic / methods finding.
- **Why we should do this**: cheapest idea on this list to attempt (no new pull, no new design),
  and the most likely to produce something genuinely new to say about *why* this project keeps
  finding wrong-signed cover effects, rather than just adding a fourth instance of the pattern.

### Idea 3: Heat-stress case-crossover, hardened against B6's specific failure mode (not a bare rerun)
- **Hypothesis**: same structure as the lit review's original Gap 2 (`chill×cover` → `heat×cover`,
  reusing `run_coldstress_casecrossover.py`), but run with the interaction-term defenses
  `IDEA_REVIEW_REPORT.md` specified for the *biomass* work's own interaction term — terrain×heat
  and pasture-type×heat controls, plus a mechanism-impossible negative-control stratum (non-
  grazing `PASTURE_STATE`, or a stocking-threshold cut) — and, pending Idea 1's result, Idea 1's
  detection-delay measure as an explicit covariate rather than an untested assumption.
- **Minimum experiment**: build a THI-style heat index from `AW_PADDOCKS_CLIMATE`'s already-local
  `MAX_TEMP`/`RH_TMAX` (North et al. 2023's threshold, 68.8, cited in `LIT_REVIEW_REPORT.md`),
  substitute for `chill` in the existing conditional-logit machinery, add `BETA_PADDOCK_TERRAIN`
  ×heat and pasture-class×heat terms (both already local), and run the same negative-control
  stratum test B0.4 used for biomass, adapted to this design.
- **Expected outcome**: if `heat×cover` also comes back robust and wrong-signed AND survives the
  hardened defenses AND doesn't attenuate under Idea 1's delay control, that's a genuinely
  stronger and more surprising finding than B6 alone (rules out the specific confounds already
  caught once). If it collapses under any of these, that itself confirms the B6 lesson
  generalizes across seasons — also a real, reportable result, not a wasted run.
- **Novelty**: 5/10 — heat-mortality case-crossover designs are established in dairy epidemiology
  (Vitali 2015, Crescio 2010, already in `LIT_REVIEW_REPORT.md`); the novelty here is entirely in
  the hardening, not the base design.
- **Feasibility**: HIGH — zero new pull. `AW_PADDOCKS_CLIMATE`, `BETA_PADDOCK_TERRAIN`,
  `PLANT_COMPOSITION_SPAN`/pasture-class are all already local.
- **Risk**: HIGH that the raw (undefended) interaction reproduces B6's failure — **explicitly
  predicted**, not hidden. The hardened version is the actual test being proposed; a team that
  only wants to run the raw version should expect a repeat of B6, not a new finding.
- **Contribution type**: empirical finding (validation/methodological, per the lit review's own
  framing of this gap).
- **Why we should do this**: highest feasibility on this list by a clear margin (identical to why
  the lit review originally ranked it #2), but should run *after* Idea 1 so its design can use
  Idea 1's delay finding rather than blindly repeat B6's exact vulnerability.

### Idea 4: Redo the lambing-season test on the correct exposure table
- **Hypothesis**: Stage 5's protective lambing-season finding (R069: RR 0.815, p=0.013) was
  downgraded not because it's false, but because its exposure denominator
  (`ANIMAL_LOAD_PER_PADDOCK_DAILY`) only actually covers 2021-01 to 2021-09 nationally — an
  8-month, single-year window silently applied to a 2021-2026 death panel, correlated with
  farm-onboarding date rather than random. Recomputing lambing-season exposure from
  `PADDOCK_LOAD_HISTORIES` (2009-2026, already the trusted exposure source this whole project's
  death-attribution pipeline runs on) removes that specific, diagnosed flaw.
- **Minimum experiment**: rebuild `animal_days_lambing`/`animal_days_other` from
  `PADDOCK_LOAD_HISTORIES` spans (already local) instead of the truncated table, re-run R069's
  rate-ratio comparison and the sheep-only restriction (R078) that erased it, on the full
  2021-2026 window this time.
- **Expected outcome**: if the effect reappears and *strengthens* under sheep-only restriction
  (the check that erased it last time, on the broken exposure table), that's the strongest
  positive shelter finding available anywhere in this project's history — directly matching the
  classic literature (Robertson et al. 2011, Section A). If it stays null, that's a clean,
  publishable null on the literature's own preferred outcome (perinatal/lambing survival),
  closing this specific sub-question properly instead of leaving it "not currently supportable"
  on a known-broken input.
- **Novelty**: 4/10 — the design itself (season-stratified rate ratio) isn't new, it's this
  project's own prior design, just fixed. The value is closing an open, mislabelled result, not a
  new method.
- **Feasibility**: HIGH — zero new pull, cheapest idea to execute on this list alongside Idea 2.
- **Risk**: LOW-MEDIUM. Main risk is that this design (unlike B6) is not a within-paddock-FE
  interaction, so it doesn't inherit B6's *specific* failure mode automatically — but it is still
  vulnerable to the general class of time-varying, cover-correlated confounds (management
  response to lambing season, e.g.) that `IDEA_REVIEW_REPORT.md` catalogued for the biomass work.
  Should carry the same terrain/pasture-type controls as a robustness check, not be trusted on a
  bare rate-ratio alone.
- **Contribution type**: empirical finding.
- **Why we should do this**: cheapest, most literature-aligned idea here, and it directly answers
  a question the project's own Stage 5 explicitly left open ("needs a fresh... pull... spanning
  the full 2021-2026 window") — except it turns out no new pull is even needed, since
  `PADDOCK_LOAD_HISTORIES` already has full coverage.

## Sequenced Follow-Ons (not eliminated, lower priority)

### Idea 5: Cause-specific negative control via `FATE_DETAILS` classification
- **Hypothesis**: if cover's association is a real shelter effect (even partially), it should
  concentrate in exposure-plausible causes (lambing/dystocia: 1,181 records; cold/exposure: only
  48) and be absent in exposure-implausible causes (disease: 487; predation: 22) — a cause-
  stratified version of the same negative-control logic Stage 1 and B0.4 already used
  paddock-type-wise, applied instead to cause-of-death.
- **Novelty**: 5/10. **Feasibility**: MEDIUM (data local, but only ~29% of records have non-blank
  `FATE_DETAILS`, and free-text keyword classification reliability is a real risk — the archive's
  own weather/exposure keyword count is only 48 records, too small for that specific cell, though
  lambing/dystocia and disease are large enough for a defensible test).
- **Risk**: MEDIUM — small-cell power for the causes that matter most to the shelter hypothesis
  specifically.
- **Reviewer's likely objection**: free-text keyword classification is noisy and was never
  designed for causal cause-of-death coding; a null in the "exposure" cell could just mean the
  n=48 is underpowered, not that shelter doesn't matter for cold deaths.
- Sequenced after 1-4 because it's a refinement that should attach to whichever primary finding
  (or non-finding) those produce, not stand alone first.

### Idea 6: Paddock-role allocation test using `paddock_species.csv` (not the truncated species table)
- **Hypothesis**: revives `IDEA_REPORT.md`'s previously-killed "Idea 13" (do treed paddocks get
  preferentially assigned to more vulnerable/breeding stock?) — killed because
  `ANIMAL_LOAD_PER_PADDOCK_DAILY` is truncated to 2021. `paddock_species_2026-08-26.csv`
  (`FARM_ID, PADDOCK_ID, SPECIES, DAY_RECORDS, FIRST_SEEN, LAST_SEEN, HEAD_DAYS, MEAN_HEAD,
  MAX_HEAD`, already local, 10,024 rows) doesn't share that specific truncation and hasn't been
  used in either investigation yet.
- **Novelty**: 6/10 (per `IDEA_REPORT.md`'s own assessment, this specific test remains unexplored
  in the literature). **Feasibility**: MEDIUM — table is local, but its own coverage/quality
  (date range, completeness) hasn't been probed at all yet; genuinely unknown until checked.
- **Risk**: MEDIUM — administrative allocation is multi-causal (paddock productivity, size,
  proximity all plausibly drive stock-class assignment too, not just tree cover); hard to
  interpret a positive result as causal even if found.
- **Reviewer's likely objection**: an association between cover and stock-class allocation is
  exactly as vulnerable to the same remoteness/management confounds already found everywhere else
  in this project — needs the same terrain/distance controls, not a novelty exemption.
- Sequenced last because its input table's basic quality is unverified — a cheap schema/coverage
  probe should precede any commitment to this idea.

### Idea 7: Species-stratified clean contrast on the main cross-sectional association
- **Hypothesis**: extends Stage 5's own R078 logic (sheep-only restriction erased the
  lambing-season effect) to the *main* Stage 1 cover-mortality association — using the 541
  sheep-only / 395 cattle-only clean paddocks already identified in
  `output/archive/.../LIVESTOCK_DEATHS.md`, does the wrong-signed association concentrate in
  sheep, cattle, or mixed paddocks specifically?
- **Novelty**: 3/10 — directly incremental on R078's already-established pattern, not a new
  mechanism. **Feasibility**: HIGH, zero new pull.
- **Risk**: LOW, but correspondingly low information value — likely just confirms the pattern
  already known (species restriction moves things toward null) without explaining *why*.
- **Reviewer's likely objection**: "so what" — this doesn't test a new mechanism, just re-slices
  data already sliced once with a similar result.
- Kept as a cheap sanity check to run alongside Idea 1, not a priority in its own right.

## Eliminated Ideas

| Idea | Reason eliminated |
|---|---|
| Naive heat-stress case-crossover (bare `chill×cover` → `heat×cover` swap, no hardening) | This is Idea 3 *without* its defenses — per B6's own demonstrated failure mode, predicted to just reproduce B6 a second time for a predictable structural reason. Superseded by Idea 3's hardened version. |
| Re-run Stage 1's cross-sectional cover-mortality regression as-is on the corrected death data | The dedup-bug fix changed attribution *counts* by <0.2% at the paddock level (per `LIVESTOCK_DEATHS_ATTRIBUTION.md`), not the underlying confound — Stage 1's negative control already fired on the old data and would fire identically on the corrected data. Re-running would not answer anything new. |
| Formal mediation analysis (cover → biomass → mortality, product-of-coefficients) | Requires a working, unconfounded biomass-mortality link; biomass is 3x GATED. Revisit only if Idea 1 or 2 reopens a path to a trustworthy biomass estimate, which neither currently does. |
| Pure spatial/geographic negative-control decomposition (soil type, elevation banding, distance-to-weather-station) as a standalone idea | Folded into Idea 1/2's remoteness-and-monitoring-quality framing rather than kept separate — the mechanism candidates overlap enough that splitting them would duplicate effort. |

## Suggested Execution Order

> **Superseded by the correction note above** — Idea 1's pull is dropped, so this order no
> longer applies as written. Revised order: **Idea 2 first** (now absorbing the disagreement-rate
> check, zero new pull), then Idea 4 (zero new pull), then Idea 3 (hardened heat-stress,
> zero new pull) — no new Duo-gated pull is needed for any of the three surviving top ideas.

1. ~~**Idea 1** (detection-delay artefact)~~ — cheapest new-pull idea, directly closes the project's
   own most important open thread, and its result should inform how Idea 3 is designed.
2. **Idea 4** (lambing-season redo) — zero new pull, can run in parallel with Idea 1's pull
   landing, closest match to the classic literature.
3. **Idea 2** (three-way triangulation) — zero new pull, cheap, run once Idea 1's per-paddock
   delay/disagreement measures exist so they can be added as a fourth candidate axis.
4. **Idea 3** (hardened heat-stress case-crossover) — run last among the top four, using Idea 1's
   delay finding as a built-in control rather than an untested assumption.
5. Ideas 5-7 as time permits, sequenced behind the top four per the reasoning above.

## Next Steps
- [ ] Scope and run Idea 1's small supplementary pull (`CREATION_DATE`/`LATEST_EVENT_DATE` on
      `DEATH_RECORD_MOB`/`DEATH_RECORD_IAM`) — check `agriwebb-duo-discipline` memory before
      opening a new Snowflake session.
- [ ] If Idea 1 or 4 produces a real signal, hand off to `refine-research`/`experiment-design` for
      a full claim-driven plan before running anything as a headline result — this report is
      ideation only, per this skill's own scope.
- [ ] Probe `paddock_species_2026-08-26.csv`'s coverage/quality before committing to Idea 6.
