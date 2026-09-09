# Research Question Classification

**Question**: Two exploratory follow-ups to the AgriWebb Revision 3 shelter-shadow investigation
(`EXPERIMENT_RESULT.md` Section 7, GATED result, independently reviewed 2026-09-02):
1. Does the shadow-distance pilot's unexplained far-field (160m+) EVI anomaly correlate with terrain?
2. Is canopy systematically located near paddock boundaries rather than distributed independently of
   paddock geometry (the independent reviewer's new confound hypothesis)?
**Date**: 2026-09-03

## Analytical Objective
- Primary: **Association** (Q1: terrain vs. anomaly magnitude; Q2: canopy location vs.
  boundary-proximity)
- Supporting: none — both are targeted diagnostic checks on an already-completed, already-reviewed
  main result, not new claims needing the full claim-map/contamination-battery treatment.

## Key Components
- **Q1**: outcome = far-field LOO shift / own-paddock gap (`r020_farfield_loo.csv`); predictors =
  `ZS_SLOPE_MEAN`, `ZS_STEEP_FRAC`, `ZS_RELIEF`, `ZS_ELEV_MEAN`, `ZS_HLI`, `ZS_CONCENTR`
  (`analysis_table_v2.parquet`). Spatial unit: paddock (n=30). Cross-sectional.
- **Q2**: outcome = pixel canopy status (binary); predictor = distance to paddock polygon boundary.
  Spatial unit: 10m pixel within paddock (30 paddocks, tens of thousands of pixels each), aggregated
  to paddock-level summary for the actual test (pixels within a paddock are not independent draws).

## Spatial Methods Needed?
- **Q1: No — plain small-sample correlation, not spatial statistics.** Checked against Section 1.2's
  three criteria: (a) is spatial dependence between *paddocks* theoretically plausible for this
  outcome? Weak — the far-field gap is a property of each paddock's own internal tree geometry, not
  something neighboring paddocks would be expected to share beyond regional climate (already handled
  by this project's SPEI-per-property design elsewhere). (b) Is spatial structure itself the
  question? No — the question is whether *terrain* explains the anomaly, not whether the anomaly
  clusters geographically. (c) Would ignoring spatial structure bias results? Unlikely to be a
  first-order concern at n=30, and n=30 is too small for Moran's I to be reliable regardless. All
  three are "no" — per Section 1.2's guideline, non-spatial correlation is the right tool. Given the
  outcome side (LOO shift, `this_paddock_own_gap`) is noisy at n=30, this is reported as exploratory,
  not a powered test — no p-value-driven conclusions.
- **Q2: Yes, but only geometric distance measurement, not autocorrelation/regression apparatus.**
  This is a within-paddock spatial-pattern question (is canopy closer to the boundary than expected),
  answered directly by computing distance-to-boundary per pixel and comparing canopy vs. non-canopy
  pixels — no Moran's I, GWR, or spatial weights needed, since the question is about a geometric
  relationship (distance), not about spatial autocorrelation between paddocks.

## Method Candidates
1. **Q1**: Pearson + Spearman correlation (both, since n=30 and the outcome is likely non-normal/
   outlier-driven per R020's own finding that one paddock dominates) between each terrain field and
   the anomaly metric. No regression model (too many candidate predictors for n=30 to support a
   multi-predictor OLS without overfitting — Section 2.4's MAX_FEATURES guidance argues for
   univariate screening at this sample size, not a joint model).
2. **Q2**: per-pixel distance-to-paddock-boundary (computed via `shapely`/`scipy.ndimage` distance
   transform against the polygon exterior, in the paddocks' existing EPSG:3857/10m grid — already a
   projected CRS, satisfying Section 2.1's CRS requirement for distance calculations) vs. canopy
   status (`dist_to_canopy_m == 0`), summarized per paddock as median boundary-distance for canopy
   vs. non-canopy pixels, then a paired (Wilcoxon signed-rank) comparison across the 30 paddocks —
   treats each paddock as one independent observation, avoiding pseudo-replication from treating
   thousands of non-independent pixels within a paddock as separate samples.

## Skipped spatial checks and why (Section 5.3)
- **Moran's I** (Q1 and Q2): not applicable — neither question is about spatial autocorrelation
  between paddocks; n=30 is also below where Moran's I is reliable.
- **GWR/MGWR**: no theoretical reason to expect the terrain-anomaly relationship (Q1) or the
  canopy-boundary relationship (Q2) to vary smoothly across the study's geographic extent in a way
  that a spatially-varying-coefficient model would capture better than paddock-level heterogeneity
  already does; also n=30 is far below MGWR_MAX_N/GWR_MAX_N in a way that would make any local
  bandwidth degenerate anyway.
- **Alternative spatial weights / MAUP sensitivity**: no areal aggregation choice was made by the
  analyst in either question (Q1 uses paddocks as the natural, data-defined unit; Q2 uses native 10m
  pixels) — nothing to sweep.
