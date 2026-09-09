# Novelty Check Report — Idea 1 (Detection-Delay Artefact)

Checked against `output/IDEA_REPORT_LIVESTOCK_DEATHS.md`'s Idea 1: "Test the detection-delay
artefact directly." No Codex MCP configured (confirmed via `ToolSearch`); Phase 2 used
`mcp__claude_ai_Consensus__search` (2 targeted queries, 20 papers) and `WebSearch` (2 queries),
Phase 3 evaluation done directly rather than via a separate reviewer subagent — this is a factual
literature-matching task on a narrow, already-well-specified claim, not one needing independent
critical judgment.

### Proposed Method

Test whether AgriWebb's `PADDOCK_LOAD_HISTORIES`-case-crossover-derived wrong-signed `chill×cover`
interaction (`run_coldstress_casecrossover.py`, this project's B6 finding) is an artefact of
death-discovery delay rather than biology: pull `CREATION_DATE`/`LATEST_EVENT_DATE` (not currently
local) to build an explicit `delay = CREATION_DATE − OBSERVATION_DATE` measure, test whether delay
correlates with cover and attenuates the interaction, and cross-validate against a second,
independent monitoring-quality proxy — this session's new `PADDOCK_LOAD_HISTORIES` vs.
`PADDOCK_DURATION` cross-source occupancy disagreement rate.

### Core Claims

1. **Discovery/reporting delay is a real data-quality issue in livestock mortality registries** —
   Novelty: LOW — well-established. Struchen et al. found reporting delay materially affects
   outbreak-detection performance in Swiss cattle mortality surveillance
   ([2015](https://consensus.app/papers/details/baccc865f81c5e0ab14c0a4a3fb4c739/?utm_source=claude_desktop),
   [2017a](https://consensus.app/papers/details/d6beca10d93259e69c18da3c4df3ae56/?utm_source=claude_desktop),
   [2017b](https://consensus.app/papers/details/792ee36770455961b30eb4d35df84f35/?utm_source=claude_desktop)),
   Eze et al. 2024 compared two UK cattle-mortality data sources and found timeliness a live
   limitation ([Eze et al. 2024](https://consensus.app/papers/details/4ec94a127aa055368b119c9cecae8937/?utm_source=claude_desktop)),
   and Vial et al. 2014 documented reporting bias in Swiss slaughterhouse condemnation data
   ([Vial et al. 2014](https://consensus.app/papers/details/073c352970945375bbc34db15eb09187/?utm_source=claude_desktop)).
   This piece of the idea is not new — it's citing an established problem class, not discovering one.
2. **Recording delay tested as the specific explanation for a wrong-signed environmental-exposure
   × mortality interaction** — Novelty: HIGH — nothing found does this specific test. The closest
   conceptual analog is immortal-time bias from misaligned treatment-assignment timing distorting
   an exposure-mortality hazard ratio
   ([Sheridan et al. 2023](https://consensus.app/papers/details/05ebee5aff1e5bddb11e4c3ae7721934/?utm_source=claude_desktop)),
   but that's a different timing mechanism (exposure-window assignment, not outcome-discovery lag)
   applied to a main effect, not an interaction term. No paper found tests whether *outcome*
   recording delay manufactures a spurious *interaction* between a weather exposure and a
   structural/land-cover variable.
3. **Cross-source administrative-record disagreement used as an independent monitoring-quality
   covariate, cross-validated against a delay measure, in a causal-inference setting** — Novelty:
   HIGH — general agricultural data-quality/reconciliation frameworks exist (FAO guidance on
   cross-source inconsistency; census-vs-survey reconciliation), but using disagreement between two
   independent occupancy-tracking systems as an explanatory covariate that's cross-checked against
   an unrelated delay proxy, specifically to explain away a causal artefact, was not found anywhere.
4. **Application to this exact dataset/mechanism** (AgriWebb beta-farm case-crossover, tree
   cover × cold stress) — Novelty: HIGH by construction; no external work touches this dataset.

### Closest Prior Work

| Paper | Year | Venue | Overlap | Key Difference |
|---|---|---|---|---|
| [Eze et al., Bovine mortality: two data sources](https://consensus.app/papers/details/4ec94a127aa055368b119c9cecae8937/?utm_source=claude_desktop) | 2024 | Frontiers in Vet. Science | Two-source livestock-mortality comparison, timeliness flagged as a limitation | Descriptive comparison of two registries' coverage/timeliness; does not test delay as a confound of any exposure effect, let alone an interaction |
| [Struchen et al., Value of evidence from syndromic surveillance](https://consensus.app/papers/details/792ee36770455961b30eb4d35df84f35/?utm_source=claude_desktop) | 2017 | Scientific Reports | Reporting delay explicitly modeled in cattle mortality data | Goal is outbreak-detection timeliness, not confound diagnosis for a causal exposure effect |
| [Sheridan et al., Immortal time bias with time-varying exposures](https://consensus.app/papers/details/05ebee5aff1e5bddb11e4c3ae7721934/?utm_source=claude_desktop) | 2023 | Am. J. Epidemiology | Timing-misalignment bias distorting an environmental-exposure mortality estimate | Different timing mechanism (exposure-window assignment vs. outcome-discovery lag); targets a main effect, not an interaction |
| This project's own Stage 2/3 (`EXPERIMENT_RESULT_STAGE2.md`, R049/R050) | 2026 (archived) | — | Same dataset, same delay hypothesis, partially tested | Only tested a crude weekday-pattern proxy for delay, not an actual delay measure; explicitly left unfinished |

### Overall Novelty Assessment

- **Score: 7/10** (up from the generate-idea pass's provisional 6/10 — the deeper search found no
  closer match on claim 2, the load-bearing one, than a structurally different bias mechanism).
- **Recommendation: PROCEED.**
- **Key differentiator**: the general problem (recording delay degrades livestock-mortality data)
  is well-known and not itself novel — the contribution is using an explicit delay measure plus an
  independent cross-source disagreement proxy *together* to diagnose a specific, already-observed
  wrong-signed interaction artefact, and doing so as a designed cross-validation (do two unrelated
  monitoring-quality signals agree with each other?) rather than a single ad hoc adjustment.
- **Risk**: a reviewer familiar with the surveillance-timeliness literature (Struchen, Eze, Vial)
  would correctly say "delay-affects-livestock-mortality-data is known" — the write-up must frame
  the contribution as the specific diagnostic triangulation applied to an interaction-term artefact
  this project already demonstrated, not as discovering that delay exists.

### Suggested Positioning

Frame as: "this project already has direct, demonstrated proof that a within-unit-FE interaction
term on this dataset can return a robust, wrong-signed result that survives every covariate
adjustment tried (B6). The surveillance literature independently establishes that livestock
mortality registries carry timeliness/reporting-delay problems severe enough to bias detection and
inference. No prior work connects these two facts — delay as the mechanism generating a specific,
already-observed wrong-signed shelter-cover interaction, cross-validated against a second,
structurally independent data-quality signal (cross-source occupancy disagreement) built this
session. That, not 'delay exists,' is the finding being tested."
