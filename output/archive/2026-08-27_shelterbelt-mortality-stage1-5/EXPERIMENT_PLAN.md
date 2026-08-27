# Experiment Plan — Tree Cover and Livestock Mortality

**Problem**: Does tree cover on a grazing paddock reduce livestock mortality? Shelterbelt benefit
to stock survival is widely assumed in Australian extension advice but rests on small-plot trials
and modelled cold-stress indices, not on observed mortality at scale.
**Method Thesis**: Paddock-level all-cause mortality *rate* (deaths per animal-day of exposure),
compared against 1 m canopy cover **within farm**, isolates a shelter association from the
management and climate differences that dominate between-farm comparisons.
**Date**: 2026-08-26
**Upstream scoping**: `output/LIVESTOCK_DEATHS.md` (data viability, attribution, denominator)

---

## Design decisions taken with the user (2026-08-26)

| Decision | Choice | Consequence |
|---|---|---|
| Exposure variable | **Canopy cover fraction only** for this run | Extractor is written against a swappable layer interface so the national shelterbelt layers now being generated from the `shelterbelts` repo can be dropped in and every block re-run unchanged |
| Scope | **Cross-sectional now, BARRA event framing specified but not run** | B1–B5 execute; B6 is written to the level of detail needed to launch it, not launched |

---

## Claim Map

| Claim | Why It Matters | Minimum Convincing Evidence | Linked Blocks |
|-------|-----------------|-----------------------------|---------------|
| **C1 (primary)** — Within a property, paddocks with more canopy cover carry a lower all-cause livestock mortality rate per animal-day | This is the shelter hypothesis stated as something the data can actually refute. Direction and magnitude are the paper. | A negative-binomial rate ratio on canopy cover that is (a) signed negative, (b) survives property fixed effects, (c) survives `log(area_ha)` and species adjustment, (d) has a cluster-robust CI excluding 1, and (e) shows a monotone dose–response across cover bins rather than being driven by one tail | B1, B2, B3 |
| **C2 (supporting)** — The association is a property-*internal* contrast, not a between-property or spatial artefact | 65 properties spread over 30° of latitude differ in climate, breed, and management far more than their paddocks differ in tree cover. A pooled correlation would measure geography, not shelter. | Mundlak decomposition separating within- from between-property components; residual Moran's *I* not significant after FE; effect stable under leave-one-property-out and spatial block CV | B2, B4 |
| **A1 (anti-claim to rule out)** — "The coefficient is a repackaged paddock-size, stocking-intensity, or denominator effect" | Tree cover correlates with paddock size, terrain, and how hard a paddock is stocked. Any of these could manufacture the result. | Effect survives stepwise covariate entry; negative-control outcomes show no comparable coefficient; result stable across exposure thresholds and across Poisson / NB / quasi-Poisson | B3, B5 |

**Not claimed.** No causal claim. This is an observational within-property association; the causal
framing is B6, which is planned, not run. The paper language must stay at "associated with".

---

## Paper Storyline

- **Main paper must prove**: C1 with the within-property contrast (B1, B2), the confound ablation (B3), and the spatial-validity panel (B4).
- **Appendix can support**: robustness grid and negative controls (B5); the property-cluster recovery validation (B0.3).
- **Experiments intentionally cut**:
  - *Cause-of-death-specific outcomes* — only 48 records (293 head) name weather or exposure; `FATE_REASON` has no exposure category at all. Underpowered, cut. (`LIVESTOCK_DEATHS.md` §"Cause of death is mostly missing".)
  - *Lambing-specific mortality* — 1,181 records is defensible but identifiable only from free text; deferred, not cut permanently.
  - *IAM (individual-animal) death stream* — 9.8 % paddock attribution. Structurally unusable.
  - *GWR / MGWR* — considered and **skipped**: the hypothesis is about a paddock-scale mechanism, not spatially varying coefficients, and property FE already absorbs the regional variation MGWR would model. Revisit only if B4 shows strong residual spatial structure.
  - *Wind-direction-aware leeward shelter* — belongs with the shelterbelt layers, not with a plain cover fraction. Deferred to the re-run.

---

## Experiment Blocks

### Block 0: Sanity and Extraction Correctness — `MUST-RUN`
- **Claim tested**: none directly; it protects every downstream block.
- **Why this block exists**: the entire analysis rests on one join — 1 m canopy pixels onto paddock polygons — across two projections and 128 tiles, with 190 paddocks straddling a tile boundary. A silent error here is invisible later.
- **Dataset / split / task**: all 7,018 paddocks; 128 local CHM v2 tiles (18.5 GB).
- **Checks**:
  - **B0.1 Geometry/CRS** — paddocks EPSG:4326 → EPSG:3857 to match tiles; verify reprojected paddock area against the existing `area_ha` (computed in EPSG:3577) to within 2 %.
  - **B0.2 Tile-spanning** — the 190 multi-tile paddocks accumulate a 256-bin height histogram across tiles; assert per-paddock summed pixel count matches polygon area / 1.4264 m² to within 1 %.
  - **B0.3 Property-cluster recovery** — DBSCAN on EPSG:3577 centroids, `eps=3000 m, min_samples=1`. Validate against the 2,333 paddocks carrying a true `farm_id`. **Pre-registered gate: homogeneity ≥ 0.90.** (Observed in pilot: ARI 0.803, homogeneity 0.945, completeness 0.922.)
  - **B0.4 Denominator** — confirm `deaths_per_1000_animal_days == 1000 * deaths_head / animal_days` and that the offset reproduces it.
  - **B0.5 Coverage** — confirm the 226 non-Australian paddocks are the only ones outside tile coverage, and that they contribute zero deaths.
- **Success criterion**: all five pass. B0.3 failing its gate forces the fallback in Risks.
- **Failure interpretation**: stop; do not run B1.
- **Table / figure target**: appendix table A1; no main-paper artefact.

### Block 1: Main Anchor — Mortality Rate vs Canopy Cover — `MUST-RUN`
- **Claim tested**: C1.
- **Why this block exists**: the headline result.
- **Dataset / split / task**: Australian paddocks, `PASTURE_STATE == 'Grazing'`, `animal_days >= 10,000`, bookkeeping-artefact deaths removed. Expected n ≈ 2,000–2,600 paddocks across ~120 property clusters. Single full-sample fit — no train/test split; this is estimation, not prediction.
- **Compared systems** (three model families, not a baseline ladder):
  1. **Poisson GLM** with `offset = log(animal_days)` — reference specification
  2. **Negative Binomial GLM** (α estimated) — primary, because paddock counts are heavily overdispersed (mean 8.2, sd 57.8)
  3. **Quasi-Poisson** — dispersion-robust cross-check
  All with cluster-robust (property) standard errors.
- **Specification**:
  ```
  deaths_head ~ canopy_cover_frac + log(area_ha) + MAIN_SPECIES + C(property_cluster)
                + offset(log(animal_days))
  ```
- **Metrics** (decisive first): rate ratio per +10 pp canopy cover with 95 % cluster-robust CI; then AIC/BIC across families, dispersion α, deviance residual behaviour.
- **Setup details**: cover threshold ≥ 2 m (canopy vs pasture/shrub); `canopy_cover_frac` = fraction of in-paddock pixels ≥ threshold; no seeds — deterministic fit.
- **Success criterion**: NB rate ratio < 1 with CI excluding 1, consistent in sign across all three families.
- **Failure interpretation**: RR ≈ 1 with a tight CI is an informative **null** and is publishable as such given the exposure base (646 M animal-days) — it would bound the shelter effect. A *positive* RR most likely reflects trees marking rough, steep, or unimproved country; B3 must then adjudicate, and the claim becomes about confounding rather than shelter.
- **Table / figure target**: **Table 1** (main).

### Block 2: Within- vs Between-Property Isolation — `MUST-RUN`
- **Claim tested**: C2; guards C1.
- **Why this block exists**: the single most likely way this analysis is wrong is that it reads management and climate differences between properties as a tree-cover effect. `LIVESTOCK_DEATHS.md` names farm clustering as essential.
- **Compared systems**:
  1. Pooled, no FE (deliberately naive — shows what the confounded answer looks like)
  2. Property fixed effects (**primary**)
  3. Property random intercepts (efficiency comparison)
  4. **Mundlak** — paddock cover *and* property-mean cover entered together, decomposing within from between
- **Metrics**: within vs between coefficients side by side; Hausman-style comparison of FE against RE; share of properties contributing within-property cover variance (a property whose paddocks are all equally treed contributes nothing and must be counted, not hidden).
- **Success criterion**: within-property coefficient retains sign and rough magnitude from B1; between-property component may differ freely — that difference *is* the finding.
- **Failure interpretation**: if the effect lives entirely in the between component, C1 collapses to "treed districts have lower recorded mortality", which is geography, and the paper must say so.
- **Table / figure target**: **Table 2** + Figure 2 (within/between coefficient plot).

### Block 3: Confound Ablation and Dose–Response — `MUST-RUN`
- **Claim tested**: A1; sharpens C1.
- **Why this block exists**: to show the coefficient is not paddock size, stocking intensity, or species mix wearing a different hat.
- **Compared systems** — stepwise covariate entry, coefficient on cover tracked at every step:
  | Step | Added |
  |---|---|
  | S0 | cover only + offset |
  | S1 | + `log(area_ha)` |
  | S2 | + `MAIN_SPECIES` |
  | S3 | + stocking intensity (`animal_days / area_ha`) |
  | S4 | + perimeter-to-area ratio (shape; large paddocks have proportionally less edge shelter) |
  | S5 | + record-span length (paddocks observed longer accrue more of both) |
  | S6 | + property FE (= B1 primary) |
- **Plus dose–response**: cover entered as quintile dummies and as a restricted cubic spline (4 knots), to test monotonicity rather than assume linearity.
- **Metrics**: coefficient trajectory across S0→S6 with CIs; spline shape; ΔAIC linear vs spline.
- **Success criterion**: coefficient stable in sign and within roughly a factor of two across S1–S6, and a monotone (or plausibly saturating) dose–response.
- **Failure interpretation**: a coefficient that dies at a specific step names its confounder — that is a result, not a failure, and should be reported as one.
- **Table / figure target**: **Figure 1** (coefficient trajectory) + **Figure 3** (dose–response).

### Block 4: Spatial Validity — `MUST-RUN`
- **Claim tested**: C2.
- **Why this block exists**: paddocks are not independent. Neighbouring paddocks share weather, soil, and a manager. Untreated, this inflates significance.
- **Checks** (each is a deliberate inclusion; nothing here is reflexive):
  - **B4.1 Residual Moran's *I*** on paddock centroids, k = 8 nearest neighbours, before and after property FE. *Included* because spatial dependence is the mechanism by which C2 fails.
  - **B4.2 Leave-one-property-out** refit — is the effect one property's story?
  - **B4.3 Spatial block CV** — hold out whole property clusters; report coefficient stability across folds, not predictive skill.
  - **B4.4 MAUP / threshold sensitivity** — canopy threshold ∈ {1, 2, 3, 5} m; **and** cover measured over (a) paddock interior, (b) paddock + 100 m external buffer. *Included* because "how much tree" and "tree where" are the two arbitrary choices in the exposure definition. The buffer variant is the cheapest available test of whether shelter comes from trees the paddock does not contain.
  - **Skipped**: alternative spatial weight matrices (queen/rook/distance-band) — paddocks are irregular and non-tessellating, so kNN is the only defensible weighting; testing three arbitrary alternatives would be noise. **Skipped**: GWR/MGWR, per Storyline above.
- **Success criterion**: residual Moran's *I* not significant after FE; no single property flips the sign; coefficient sign stable across all 8 threshold × extent combinations.
- **Failure interpretation**: surviving spatial autocorrelation means the CIs are too narrow and a spatial error model is required before any inference stands.
- **Table / figure target**: **Table 3** + appendix figure A2 (sensitivity grid).

### Block 5: Negative Controls and Robustness — `MUST-RUN` (appendix)
- **Claim tested**: A1.
- **Why this block exists**: a negative control that comes back positive reveals bias that no amount of covariate adjustment would have exposed.
- **Compared systems**:
  - **Negative-control outcome**: mortality in `Yard` / `Feedlot` / `Laneway` paddocks (n = 376). Stock in these is confined and not relying on paddock trees for shelter — canopy cover there should carry **no** effect. A significant coefficient indicts the whole design.
  - **Exposure-threshold grid**: `animal_days` ≥ {1,000 / 10,000 / 50,000} — the long rate tail is a small-denominator artefact (`LIVESTOCK_DEATHS.md`).
  - **Bookkeeping-record sensitivity**: with and without the ~2,019 head of data-cleanup "deaths" identifiable only from free text.
  - **Zero-inflation**: NB vs zero-inflated NB — roughly two-thirds of paddocks have zero deaths, and structural vs sampling zeros matter.
  - **Species split**: sheep-only (n ≈ 541) and cattle-only (n ≈ 395) paddocks separately, avoiding the `MAIN_SPECIES` mislabelling of the 1,397 mixed paddocks.
- **Success criterion**: negative control null; primary effect stable across the grid; sheep effect ≥ cattle effect in magnitude (sheep carry the mortality signal ~10:1 and are the classic shelterbelt-response species).
- **Failure interpretation**: a non-null negative control invalidates B1 and the analysis stops there.
- **Table / figure target**: appendix Table A2.

### Block 6: Cold-Stress Event Windows — `PLANNED, NOT RUN`
- **Claim tested**: a causal version of C1 — does shelter *attenuate* mortality response to cold-stress events?
- **Why this block exists**: it is the strongest identification available in this data, because each paddock becomes its own control and property-level confounding drops out entirely.
- **Design**: build a paddock-day panel from the 2.7 M occupancy spans; join BARRA-R2 daily tmin / wind / precipitation from **`/g/data/ob53/BARRA2` (confirmed present on gadi — no Snowflake pull needed, contrary to `LIVESTOCK_DEATHS.md` §"Cold-stress event windows")**; construct a chill index; estimate `deaths ~ chill_index × canopy_cover + paddock FE + date FE`.
- **Why deferred**: needs the daily panel built and BARRA extraction at paddock resolution — a materially larger pipeline than B1–B5, and better run against the shelterbelt layers than a plain cover fraction.
- **Precondition**: B1 result in hand, and the national shelterbelt layers available.

---

## Run Order and Milestones

| Milestone | Goal | Runs | Decision Gate | Cost | Risk |
|-----------|------|------|---------------|------|------|
| **M0** | Extraction + sanity | R001–R003 | All B0 checks pass; property-cluster homogeneity ≥ 0.90 | ~30–60 min CPU, 18.5 GB read | Tile-spanning paddocks mis-accumulated |
| **M1** | Main anchor | R004–R006 | NB model converges; dispersion sane | < 5 min | Separation from sparse property FE cells |
| **M2** | Within/between isolation | R007–R010 | Enough within-property cover variance to identify | < 5 min | Properties with uniform cover contribute nothing |
| **M3** | Confounds + dose–response | R011–R018 | Coefficient stable across S1–S6 | < 10 min | A confound genuinely explains it — report it |
| **M4** | Spatial validity | R019–R024 | Residual Moran's *I* ns after FE | ~15 min | Surviving autocorrelation forces a spatial error model |
| **M5** | Negative controls + robustness | R025–R032 | Negative control null | ~10 min | Non-null control halts the analysis |
| **M6** | Re-run on shelterbelt layers | — | User's national layers available | rerun of M0–M5 | Layer semantics differ from cover fraction |

**Must-run**: M0–M5. **Nice-to-have**: M6 (blocked on the user's layers), B6 (deferred).

## Compute and Data Budget
- **Total estimated compute**: ~1.5 h CPU on a login/compute node. No GPU. Dominated by M0 raster I/O.
- **Data preparation needs**: none external — CHM v2 tiles and the deaths gpkg are both already local.
- **Human evaluation needs**: none.
- **Biggest bottleneck**: reading 18.5 GB of deflate-compressed 1 m tiles. Mitigated by grouping paddocks by tile so each tile opens once, and by windowed reads rather than whole-tile reads.

## Risks and Mitigations

| Risk | Mitigation |
|---|---|
| **`farm_id` is null for the 4,685 paddocks with no deaths** — the raw `beta_records_<date>.csv` bridge is not synced to gadi. Using only paddocks with known farms would select on the outcome and bias everything. | Property clusters from DBSCAN on centroids (`eps=3000 m`), validated against the 2,333 known-farm paddocks (pilot: homogeneity 0.945, completeness 0.922). Sensitivity at `eps` ∈ {1, 3, 8} km. **Fallback if homogeneity < 0.90**: halt and ask the user to sync `beta_records_2026-08-26.csv` from their local machine (it carries the true `FARM_ID` for every paddock). |
| **Reverse causation / siting confound**: trees survive where stock pressure is lowest, and rough treed country may be grazed differently | Cannot be resolved cross-sectionally. Named as a limitation; B6 is the designed answer. |
| **Cover threshold is a planner-set number** (≥ 2 m) with no basis in `LIVESTOCK_DEATHS.md` | Not treated as fixed — swept over {1, 2, 3, 5} m in B4.4 and reported as a grid, so no single choice carries the result. |
| **Minimum-exposure threshold** (10,000 animal-days) | Taken from `LIVESTOCK_DEATHS.md` (keeps 92 % of paddocks, removes small-denominator artefacts), not invented here; swept in B5. |
| **Significance threshold** (α = 0.05, cluster-robust) | Planner-set convention. Effect sizes and CIs are reported throughout; no result rests on a p-value crossing a line. |
| **Exposure layer will change** — user is generating national shelterbelt layers | Extractor written against a layer-agnostic interface (`tile_dir` + `tile_index` + threshold/derivation function); all blocks re-runnable by swapping one config entry. No block hard-codes "canopy height". |
| **Multiple comparisons** across the robustness grid | The grid is reported as a stability display, not as 30 independent tests; only B1's primary specification is inferential. |

> **Synthesis note (Phase 4.5)**: no synthetic data, no imputation, no pseudo-labels are used anywhere
> in this plan. The one planner-defined grouping is the DBSCAN property cluster (a *derived*
> covariate, not generated data), which is validated against ground truth in B0.3 before use, and
> the spatial CV folds in B4.3 are defined by that same clustering rather than chosen to favour any
> specification.

## Final Checklist
- [x] Main paper tables are covered — Table 1 (B1), Table 2 (B2), Table 3 (B4), Figures 1–3 (B3, B2)
- [x] Novelty is isolated — B2 separates the within-property contrast from the between-property confound
- [x] Simplicity is defended — B1 keeps three model families rather than a baseline ladder; B3's spline tests whether the linear term is enough
- [x] Frontier contribution is justified or explicitly not claimed — **explicitly not claimed.** The canopy raster is a frontier product (DINOv3 CHM v2) used as measurement, not as method. No frontier necessity block; forcing one would be decoration.
- [x] Nice-to-have runs are separated from must-run runs — M6 and B6 are marked and gated
