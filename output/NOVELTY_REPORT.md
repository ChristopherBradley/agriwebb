# Novelty Check Report

**Run 2026-08-27, retroactively** (after `experiment-design` and `refine-research` — the user
flagged skipping `novelty-check`/`idea-review` as an accident and asked to run them now; nothing
has been executed against real data yet, so this still protects what it's meant to protect).
Checked against `output/refine-logs/FINAL_PROPOSAL.md`'s corrected, narrowed idea (the sole
surviving claim, C1), not the original two-claim `IDEA_REPORT.md` framing.

Sources: `output/paper-cache/*.json` (49 papers already gathered by `lit-review`), 1 fresh
Consensus API search, 1 fresh WebSearch — both targeted specifically at the exact combination
below rather than the broader thematic queries `lit-review` ran. No Codex MCP configured; this
report's Phase 3 synthesis was done directly rather than via a separate reviewer subagent, since
it is a factual literature-matching task, not a task needing independent critical judgment (that
role is `idea-review`, run separately next).

### Proposed Method
Within paddocks (paddock fixed effects, not property or plot), does tree cover's association
with satellite-derived pasture biomass (TSDM) cross over by climate period — negative/null in wet
periods, positive in drought — tested nationally on a multi-year (2017–2026) Australian satellite
panel (`CIBO_HISTORICAL_TSDM_80X80_V3`).

### Core Claims
1. **Tree cover changes pasture biomass, direction depends on climate/season** — Novelty: **LOW**
   at the level of the general claim. Closest: Hernández-Salmerón et al. 2022 (global
   meta-analysis, the exact drought-buffering direction already established); Addo-Danso et al.
   2025 (NSW field trial, same direction, under-canopy vs. open).
2. **Testing this via satellite-derived TSDM (not field-measured biomass)** — Novelty: **MEDIUM**.
   Closest: Chen et al. 2021, Edirisinghe et al. 2011, Ogungbuyi et al. 2023 — all establish
   satellite TSDM estimation is mature and validated in Australia, but none test a tree-cover
   effect on the resulting biomass signal.
3. **A paddock-level (not property, not small-plot) fixed-effects design** — Novelty: **HIGH**.
   No paper found tests tree-cover-vs-biomass with paddock-level fixed effects at any scale; the
   entire silvopasture/agroforestry literature (per `LIT_REVIEW_REPORT.md`) is small-plot
   experimental, and the closest Australian satellite-monitoring work (Bastin et al. 2024,
   Kilpatrick et al. 2015, Donald et al. 2013) uses cross-fence or before/after comparisons, not
   a fixed-effects panel design, and is not about tree cover specifically.
4. **A drought×cover interaction as the identification strategy** (not a level effect) — Novelty:
   **HIGH**. The drought-gating *mechanism* is established (claim 1); using it as a **paddock-FE
   interaction term specifically to identify the effect** — rather than as a described pattern in
   a meta-analysis — was not found anywhere in the literature search.
5. **National, multi-year (373M-row, 2017–2026) scale** — Novelty: **HIGH** for this
   combination specifically. Individual pieces exist at national scale (AussieGRASS/Long Paddock's
   operational pasture-growth modelling for drought monitoring; the CIBO TSDM product itself is
   already used operationally) but not combined with a tree-cover fixed-effects test.

### Closest Prior Work

| Paper | Year | Venue | Overlap | Key Difference |
|---|---|---|---|---|
| [Hernández-Salmerón et al. — Global meta-analysis: Sparse tree cover increases grass biomass in dry pastures](https://consensus.app/papers/details/9b44076c11575649ac122ec42013677c/) | 2022 | (meta-analysis) | Same directional mechanism (drought-buffering) | Meta-analysis of small-plot studies; no paddock-FE design, no satellite TSDM, not Australia-specific |
| [Addo-Danso et al. — Paddock trees promote pasture biomass accumulation](https://consensus.app/papers/details/685e448c77c45a33b032415218d85c2f/) | 2025 | Plant and Soil | Same country (NSW), same direction (trees help biomass) | Small field trial (under-canopy/edge/open transects), not a fixed-effects panel, not satellite-scale, no drought interaction |
| [Bastin et al. — Applying two remotely-sensed methods for monitoring grazing impacts in the Australian arid zone](https://consensus.app/papers/details/d03e855099e4560e98945cf8352eb0c4/) | 2024 | The Rangeland Journal | Australian satellite monitoring, drought-period comparison | About grazing pressure, not tree cover; no fixed-effects design |
| [Chen et al. — Estimating Pasture Biomass Using Sentinel-2 Imagery and Machine Learning](https://consensus.app/papers/details/45b6145f4630515da5c3a81568705afc/) | 2021 | Remote Sensing | Same country, same TSDM-estimation task | Methodology paper (biomass estimation accuracy), not a tree-cover hypothesis test |
| AussieGRASS / Long Paddock (Queensland Government operational system) | ongoing | — | National-scale, drought-focused, Australia | Process-based pasture-growth model for drought monitoring, not an empirical tree-cover fixed-effects test |

### Overall Novelty Assessment
- **Score**: 8/10
- **Recommendation**: **PROCEED**
- **Key differentiator**: not the underlying mechanism (drought-buffering is known globally) or
  the biomass-estimation methodology (mature, validated in Australia) — the differentiator is the
  **combination**: a paddock-level (not plot, not property) fixed-effects design used specifically
  to identify a drought×cover interaction, at a national, multi-year, commercial-farm scale.
  Nobody has tested whether the small-plot mechanism replicates when the identification strategy
  is this strong and the sample this large.
- **Risk**: a reviewer could reasonably say "the direction was already known from
  Hernández-Salmerón et al. 2022" — true, and the proposal should cite it as confirmatory rather
  than claim to discover the mechanism. The genuine contribution is scale + identification
  strategy, not mechanism discovery. This should be stated explicitly in any write-up, not left
  for a reviewer to point out.
- **Not fully resolved**: whether AussieGRASS/Long Paddock's own internal validation work (an
  operational government system, not necessarily publishing in the searched literature) has ever
  informally tested a tree-cover effect — Long Paddock's own technical reports were not directly
  searchable via the sources used here. Worth a targeted check of `longpaddock.qld.gov.au`
  publications before a paper-grade write-up, though this does not block running the analysis.

### Suggested Positioning
Frame as: "the drought-buffering effect of tree cover on pasture biomass is established at
small-plot scale globally (Hernández-Salmerón et al. 2022) and in one NSW field trial
(Addo-Danso et al. 2025); this is the first test of whether it holds under the strongest available
identification (paddock fixed effects) at commercial, national, multi-year scale" — not "we
discover that trees buffer drought," which the literature already shows.
