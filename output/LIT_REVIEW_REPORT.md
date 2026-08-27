# Literature Review — Tree Cover, Livestock Production, and Pasture Biomass

Sources searched: Consensus API (Semantic Scholar/PubMed/Scopus/arXiv aggregator, 5 queries, 49
papers returned). No Zotero or Obsidian MCP configured. No local `papers/` library found. WebSearch
not additionally used — Consensus coverage of this domain was dense enough on its own. Raw paper
metadata: `output/paper-cache/*.json` (49 files).

Restarts the project from the top of the NORA pipeline after five stages of ad hoc
`deploy-experiment` work on tree cover vs. livestock mortality (archived at
`output/archive/2026-08-27_shelterbelt-mortality-stage1-5/`). That work found a **positive
(wrong-signed) association** between canopy cover and all-cause mortality, robust to property
fixed effects, terrain, land quality, infrastructure distance and recording-delay controls, plus a
wrong-signed cold-stress interaction in a case-crossover design — i.e. the classic protective
shelterbelt story did not show up. **Correction (added 2026-08-27, after a `refine-research` pass
caught this was dropped here): Stage 1's own negative control fired** — cover predicted mortality
just as strongly (RR 1.236 vs. the main-effect RR 1.190) in confined settings where shelter is
physically impossible, and residual spatial autocorrelation survived property FE (Moran's *I* =
0.182, p=0.001). The archived investigation's own verdict was **"ANTI-CLAIM SUPPORTED — the
association is confounded"** — a well-powered null on the *shelter* hypothesis specifically.
**Precision correction (2026-08-27, after `idea-review`): this is not the same as saying the
puzzle is fully closed** — the archive's own Stage 5 language is "the standing, unexplained
result," and Stages 2-5's eight refuted candidates narrowed what the confound *isn't*, not what it
*is*. The shelter explanation is dead; the confound's actual identity remains genuinely open. This
review was scoped accordingly: as much attention to
null/mixed/adverse shelter findings as to the classic protective story, plus the three follow-on
outcomes now under consideration (pasture biomass, weight gain, heat-stress deaths) — treated as
questions worth asking on their own merits, not as guaranteed routes to resolving the archived
puzzle.

---

## Findings (2026-08-27)

- Australian and NZ shelterbelt-lambing literature is **not uniformly protective**: effect sizes
  range from strongly positive to null to non-monotonic (partial shelter beating both no-shelter
  and complete shelter), and one of the few multi-year trials found the effect in only 1 of 3
  years [Robertson et al. 2011](https://consensus.app/papers/details/52a6ad02df845948a5b224fc2d78ed92/).
- The most-cited Australian review on the topic states plainly that windbreak impact on
  **livestock productivity is "not yet able to be meaningfully quantified"**
  [Baker et al. 2018](https://consensus.app/papers/details/4651fc7f8fb75db5b626fef177712f0a/) — a
  literature-level admission of the exact gap this project's five stages sat in.
- Shade's effect on heat stress is **climate-dependent**: clear physiological/production benefits
  in tropical/hot-climate trials [McManus et al. 2026](https://consensus.app/papers/details/53417b038c9e5008a779f636a58f8e6b/),
  but null production/physiology effects in mild Australian and NZ summers
  [Knight et al. 2023](https://consensus.app/papers/details/bd725c7b5e225db1953efd14cdb84ffb/),
  [Schütz et al. 2024](https://consensus.app/papers/details/d303b052e7e551919159df8373e6adcd/).
- Two studies provide a **direct methodological template for a heat-stress case-crossover**,
  mirroring this project's existing cold-stress (B6) design exactly, at comparable scale:
  [Vitali et al. 2015](https://consensus.app/papers/details/449010efa4d257e480804f55adaef519/)
  (46,610 dairy cow deaths, Italy) and
  [Crescio et al. 2010](https://consensus.app/papers/details/d6f5c8fda4d75264a334426e188541cc/)
  (6,697 deaths, Italy), both using THI and a case-crossover design near-identical in structure to
  `run_coldstress_casecrossover.py`.
- [North et al. 2023](https://consensus.app/papers/details/5dc1cdd062345a04bd70b76cd4649f57/)
  gives a literature-grounded THI threshold (68.8, 95% CI 67.3–70.7) for the onset of negative
  cattle heat impacts — a usable starting point for building a heat index from
  `AW_PADDOCKS_CLIMATE`'s `MAX_TEMP`/`RH_TMAX`, the way `extract_barra_daily.py` built the
  Nixon-Smith chill index from `tmin`/wind.
- Silvopasture literature is consistent that tree cover suppresses herbage biomass mainly via
  **light competition**, often non-linearly (a threshold around a critical cover fraction rather
  than a smooth decline)
  [dos Santos Neto et al. 2023](https://consensus.app/papers/details/eebbdad6915a5d70afac5d3362c99dc2/),
  and moderated by tree arrangement/spacing
  [Vieira Junior et al. 2022](https://consensus.app/papers/details/4fb2c298b9115615b071dbcbe953943b/)
  and species/deciduousness
  [Benavides et al. 2009](https://consensus.app/papers/details/8ebedf2129d955719325eccc60fa80cd/)
  — but one well-powered US trial found **no** significant forage effect from tree species despite
  measurable microclimate differences
  [Castillo et al. 2020](https://consensus.app/papers/details/9d010730797b574c910b6b8c6f7deb2c/),
  the same "expected-but-absent" pattern this project's mortality work already produced once.
- Satellite-based paddock-scale pasture biomass (TSDM) estimation is a mature methodology with
  Australian precedent at accuracy levels (RMSE 226–406 kg DM/ha) usable for this project
  [Gargiulo et al. 2023](https://consensus.app/papers/details/5da8fff370ce50758d0dfdfae5e1b0bf/),
  [Chen et al. 2021](https://consensus.app/papers/details/45b6145f4630515da5c3a81568705afc/) — and
  a 2023 systematic review of 214 articles found **fewer than 20 studies anywhere** have validated
  biomass estimation at paddock (≤50 ha) resolution
  [Ogungbuyi et al. 2023](https://consensus.app/papers/details/ed2b4aa012545e57b7ac25be58eaa8bf/),
  and none of the 49 papers found here cross a remotely-sensed tree-cover fraction against
  satellite TSDM at this scale.
- **Green vs. total (senescence-inclusive) biomass indices can carry opposite-signed correlations**
  with the same vegetation index
  [Ogungbuyi et al. 2025](https://consensus.app/papers/details/5510ec3340bc5b9a9b0f7f07c3a05b14/),
  [Guerini Filho et al. 2020](https://consensus.app/papers/details/a3a076533d4254d486b5a9cfe561e477/)
  — a concrete measurement trap for defining a "biomass" outcome from `CIBO_HISTORICAL_TSDM_80X80`.
- One paddock-level Australian trial is the closest direct precedent for a tree-cover-vs-liveweight-gain
  test: lambs in a paddock **with** trees gained +0.047 kg/day vs. **−0.028 kg/day** (net loss) for
  lambs in a paddock without trees, during a summer heatwave
  [Joy et al. 2021](https://consensus.app/papers/details/c00948c21e6156c59cf404126c7b4393/).

---

## Synthesis (2026-08-27)

### Themes

**A. Shelter and cold-stress lambing (10 papers).** The foundational literature (Gregory 1995,
Pollard 2006) establishes the mechanism — wind raises the lower critical temperature of wet,
newborn lambs — and is the basis for the "shelterbelt reduces cold-stress mortality" prior this
project's own B6 design tested and refuted. But even within this literature, replication is weak:
effect sizes vary 3× across studies, one multi-year trial found the effect in only 1 of 3 years,
and one trial found a non-monotonic response (partial shelter beating full shelter). This is the
literature most directly relevant to, and most in tension with, the archived Stage 1–5 result.

**B. Shade and heat stress (9 papers).** Consistent evidence that shade changes *behaviour and
short-term physiology* (respiration rate, panting, lying behaviour) almost everywhere it's tested.
Evidence for *production* (ADG, milk yield) and *mortality* effects is climate-gated: real in
tropical/subtropical/hot-summer settings (Brazil, US feedlots in hot climates), null in temperate
or mild-summer settings (southeast Australia, NZ). This matters directly for a heat-stress
extension of this project, since the beta-farm panel spans a wide range of Australian climates —
a null average effect across all farms could mask a real effect concentrated in the hottest
subset, mirroring how the cold-stress literature itself is heterogeneous.

**C. Heat-related mortality, epidemiological designs (10 papers).** A distinct sub-literature,
methodologically closer to epidemiology than to animal science: dairy-cow heat mortality studied
with case-crossover designs and THI at scales of thousands to tens of thousands of deaths
(Vitali 2015, Crescio 2010), plus an Australian-specific climatology of historical cattle heat-death
events (Cowan et al. 2024) emphasising that *compound* conditions (high humidity + low wind, or
high solar + high surface temp together) drive the worst events — a multi-variable-index lesson
directly parallel to the Nixon-Smith chill index's own construction (temperature + wind + wet
fleece, not temperature alone).

**D. Silvopasture and pasture biomass/competition (10 papers).** Well-established that tree cover
reduces herbage biomass mainly through light competition, moderated by density, arrangement,
species and age — but this entire sub-literature is built on small-plot or single-system
agroforestry trials (Brazil is heavily overrepresented), not large-sample, satellite-scale,
working-farm observational designs. One trial found no forage effect from tree species despite a
real microclimate effect, cautioning that "trees changed the environment" does not guarantee
"trees changed the pasture outcome."

**E. Remote-sensing biomass measurement methodology (10 papers).** A mature, largely separate
methods literature (machine learning + Sentinel-2/Landsat/UAV for TSDM), with real Australian
precedent (Tasmania, NSW, Queensland) at accuracy levels compatible with this project's existing
data access. Its central caution: green-only vs. total (senescence-inclusive) biomass indices are
not interchangeable and can correlate in opposite directions with the same predictor.

### Consensus vs. contradiction

**Where the field agrees:** shade/shelter reliably changes short-term behaviour and physiology
(shelter-seeking, respiration rate, panting) — this shows up in essentially every study that
measured it, regardless of climate or species. Tree cover reliably reduces light availability to
understorey pasture, and biomass tracks light availability closely at the plot scale.

**Where the field disagrees, or simply hasn't replicated:** whether any of that translates into
mortality, growth, or yield at a scale a farm would notice. The shelter-lambing literature itself
contains a non-replicating result and a non-monotonic result. The heat-shade literature splits
cleanly along a climate line (real effects in hot climates, null in mild ones). One silvopasture
trial found a real microclimate effect with no forage effect at all. **This project's own
archived finding — a real, robust *association* between cover and mortality that pointed the
wrong way, with the "genuine" corrected version (lambing-season protection) subsequently
downgraded to unsupportable on its own re-examination — sits squarely inside this pattern of an
inconsistent, non-replicating literature, not outside it.** That is grounds for taking a new
outcome variable seriously rather than assuming any of it will simply confirm the shelterbelt
story either.

**Geographic and scale bias:** shelter-lambing evidence is almost entirely Australia/NZ (a good
match to the beta-farm sample); heat-shade and silvopasture evidence is heavily Brazil/US and
mostly tropical or subtropical (a weaker match to temperate/Mediterranean Australian rangeland);
remote-sensing biomass methodology has genuine Australian precedent (Tasmania, NSW, Queensland).
Almost the entire silvopasture and heat-production literature is small-plot or single-farm
(n = 1–9 systems); the two heat-mortality epidemiological studies and this project's own beta-farm
panel (thousands of paddocks, ~154 properties) are unusually large by comparison — a real
methodological strength if a new outcome is pursued here.

### Synthesis matrix (representative subset — full set in `output/paper-cache/`)

| Paper | Method / Dataset | Outcome measured | Key finding | Limitation |
|---|---|---|---|---|
| Baker et al. 2018 | Narrative review, Australian focus | Livestock productivity | States impact "not yet meaningfully quantified" | No new data; a gap statement, not evidence |
| Robertson et al. 2011 | 3-year field trial, 382 single + 726 twin lambs | Perinatal survival | Shrub belts +10% twin survival in 1 of 3 years | Small, non-replicating across years |
| Knight et al. 2023 | Replicated field trial, 16 plots, 320 sheep | Respiration, CBT, growth, immunology | Behavioural/welfare effect only; no production effect | Single (mild) Australian summer |
| Vitali et al. 2015 | Case-crossover, 46,610 deaths, 6 yr, Italy | All-cause mortality vs. heat wave | Mortality risk rises with heat-wave duration | Dairy only; no tree-cover/shelter term |
| Cowan et al. 2024 | Climatology of 7 historical heat-death events, Australia | Cattle mortality events | Compound humidity+wind or solar+temp drives worst events | Event-based, not a continuous panel |
| Ripamonti et al. 2025 | Global systematic review, 131 articles | Forage yield/quality | Light competition is the primary biomass suppressor | Synthesis of small-plot trials, not a new large-N test |
| Castillo et al. 2020 | RCBD field trial, 3 tree species, NC USA | Forage yield/quality, microclimate | Real microclimate effect, no forage effect | Single site, 3 tree species only |
| Gargiulo et al. 2023 | Multi-sensor comparison, NSW dairy farms | Pasture biomass (TSDM) | Satellite NDVI RMSE 226–347 kg DM/ha | Dairy pasture species only (kikuyu, ryegrass) |
| Ogungbuyi et al. 2025 | Nanosatellite VI vs. field TSDM | Green vs. total biomass | Green/total biomass can be oppositely correlated with same VI | Single-region validation |
| Joy et al. 2021 | Field trial, 60 lambs, 1 Australian summer | Liveweight gain | +0.047 vs. −0.028 kg/day with vs. without tree shade | 1 month, 1 site, no mortality/formal stats reported |

---

## Gap Analysis

Scored `Novelty × 0.4 + Feasibility × 0.35 + Impact × 0.25` (each 1–10).

| Rank | Gap | Dimension | Novelty | Feasibility | Impact | Score |
|---|---|---|---|---|---|---|
| 1 | **Paddock-scale, multi-year test of tree-cover fraction against satellite-derived pasture biomass (TSDM), across the full beta-farm panel** | Methodological / Data | 9 | 9 | 8 | **8.75** |
| 2 | **Heat-stress case-crossover mirroring the existing cold-stress (B6) design** — THI built from `AW_PADDOCKS_CLIMATE`, same `run_coldstress_casecrossover.py` machinery, `chill × cover` replaced with `heat × cover` | Validation / Methodological | 7 | 9 | 8 | **7.95** |
| 3 | **Liveweight gain (ADG) against tree cover**, using `ADG_*`/`WEIGH_RECORD_*` views | Data / Methodological | 6 | 4 | 7 | **5.55** |
| 4 | **Green-vs-total biomass definitional check** before any biomass result is trusted (fold into gap 1 as a mandatory diagnostic, not a standalone project) | Validation | 3 | 9 | 6 | **5.85** |
| 5 | **Tree structure (arrangement, species, age), not just cover fraction, as the true moderator** | Methodological | 6 | 4 | 5 | **5.05** |

**Reading the ranking.** Gap 1 (pasture biomass) scores highest on novelty and impact — no paper
found here crosses satellite TSDM against tree-cover fraction at paddock scale across a large
commercial sample, and it would test the first-stage mechanism (does cover even change feed
availability?) behind the whole shelterbelt story. Gap 2 (heat-stress deaths) scores close behind
on a different profile: lower novelty (case-crossover-for-heat-mortality is established in dairy
literature) but the highest feasibility by a clear margin, since it reuses this project's own
existing case-crossover code and the already-pulled `AW_PADDOCKS_CLIMATE` table outright. Gap 3
(weight gain) fell further behind once its schema was actually probed (see below) — it is the
weakest of the three ideas floated at the end of Stage 5. Gaps 4–5 are refinements/diagnostics
that should attach to whichever of 1–3 gets picked, not stand alone.

**Update, 2026-08-27 (post-lit-review schema probe, one Snowflake connection, one Duo push):**
`PADDOCK_SOURCE.CIBO_HISTORICAL_TSDM_80X80_V3` and `LIVESTOCK_SOURCE.WEIGH_RECORD_SPANS`/`ADG_*`
were column-probed and coverage-checked directly (`output/data-scoping/`). This *raised* gap 1's
feasibility and *lowered* gap 3's:

- **Biomass (gap 1) confirmed strong.** `CIBO_HISTORICAL_TSDM_80X80_V3` is national, paddock-level
  (`ENCRYPTED_PADDOCK_ID` on every row — no attribution join needed), spans **2017-01-05 to
  2026-08-26** (533,552 paddocks, 373M rows nationally) and is actively maintained (batch files
  last modified 2026-08-11). It separates `SUM_TSDM`/`MEAN_TSDM` from `..._GREEN_TSDM` and
  `..._DRY_TSDM`, so the green-vs-total measurement caveat (gap 4) can be checked directly rather
  than assumed. The smaller, plaintext-ID `BETA_TSDM_80X80` view is a trap of the same shape as
  Stage 5's `ANIMAL_LOAD_PER_PADDOCK_DAILY` finding — only **544 paddocks** (a small fraction of
  the ~6,800–9,500-paddock beta cohort used elsewhere in this project) and **stale since
  2025-03-29** — use the national `_V3` table filtered locally, not the beta convenience view.
- **Weight gain (gap 3) has a real, previously-unknown structural problem.** None of
  `WEIGH_RECORD_SPANS`, `WEIGH_RECORD_CLEANED`, `ADG_FARM`, or `ADG_SINGLE` carry a `PADDOCK_ID` —
  weight is recorded per animal/farm, not per paddock. `WEIGH_RECORD_SPANS` does usefully carry a
  pre-computed per-animal `ADG` plus `SEX` and `AGE_MONTHS` (the only sex field found anywhere in
  this project's Snowflake access so far), but attributing a weigh-to-weigh span to "the paddock(s)
  this animal grazed" would need the same occupancy-join machinery as
  `attribute_deaths_to_paddocks.py`, complicated further by animals plausibly changing paddocks
  mid-span (spans of 12–70+ days seen in the sample). `ADG_FARM`/`ADG_SINGLE` are pre-aggregated at
  the farm level only, too coarse for a within-property paddock-cover test (the design this
  project's own `EXPERIMENT_PLAN.md` deliberately chose over pooled between-farm comparisons).

Full column lists and 5-row samples: `output/data-scoping/biomass_weight_schema_probe.json`;
coverage check: `output/data-scoping/tsdm_coverage_check.json`.
