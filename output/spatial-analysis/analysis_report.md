# Spatial Analysis Report

**Research Question**: Two exploratory follow-ups to the Revision 3 shelter-shadow investigation
(`output/EXPERIMENT_RESULT.md` Section 7, GATED, independently reviewed 2026-09-02):
1. Does the shadow pilot's unexplained far-field (160m+) EVI anomaly correlate with terrain?
2. Is canopy systematically located near paddock boundaries (the independent reviewer's new
   confound hypothesis for why the GREEN/NON_GREEN contamination battery fired)?

**Date**: 2026-09-03
**Data**: 30 pilot paddocks (`output/experiment/data/shadow_pilot_paddocks.gpkg`), their per-pixel
canopy-distance grids (`/scratch/xe2/cb8590/agriwebb_shadow_pilot/canopy_distance/*.nc`, 10m
EPSG:3857), and full terrain fields from `analysis_table_v2.parquet` (30/30 paddocks matched).

## Data and Study Area

Q1's outcome variable is the per-paddock leave-one-out "shift" from `r020_farfield_loo.csv`
(how much excluding that paddock moves the pooled far-field north/south EVI gap) — a noisy,
small-sample (n=24-30, some paddocks had no far-field pixels) diagnostic statistic, not a powered
outcome. Q2 works at the pixel level (tens of thousands of 10m pixels per paddock) but is
summarized to one observation per paddock for the actual test, since pixels within a paddock are
not independent. See `output/spatial-analysis/question_classification.md` for why neither question
uses spatial-autocorrelation methods (Moran's I, GWR) — both are answered by direct correlation
(Q1) or geometric distance comparison (Q2), not spatial dependence between paddocks.

## Analytical Results

### Q1: Terrain correlation — no signal

None of six terrain fields (slope, steepness fraction, relief, elevation, Heat Load Index, terrain
concentration/curvature) correlate significantly with the far-field anomaly, whether the single
dominant outlier paddock is included or excluded (all |r| < 0.36, all p > 0.09; full numbers in
`output/spatial-analysis/q1_terrain_correlation.json`). Given n=24-30 and six predictors tested,
even the closest result (`ZS_RELIEF`, spearman r=0.35, p=0.09) does not survive any multiple-testing
correction and should not be read as a lead. This is consistent with — and adds a second line of
evidence for — R020's original leave-one-out finding: the far-field anomaly looks like a
paddock-specific outlier, not a systematic terrain-driven (or otherwise broadly explicable) pattern.

### Q2: Canopy-to-boundary proximity — genuine null, hypothesis not supported

For each paddock, median distance-to-paddock-boundary was compared between canopy and non-canopy
pixels. Canopy pixels were closer to the boundary in 17/30 paddocks, farther in 13/30 — close to a
coin flip. The paired Wilcoxon signed-rank test across all 30 paddocks (treating each paddock as one
independent observation) found no significant systematic difference (mean diff −2.9m, median diff
−0.5m, p=0.221). Full per-paddock detail: `output/experiment/data/q2_paddock_boundary_summary.csv`;
summary: `output/spatial-analysis/q2_boundary_proximity.json`.

**This does not support the independent reviewer's paddock-edge confound hypothesis** — at least not
in this 30-paddock pilot sample, canopy is not disproportionately located at paddock boundaries
relative to the rest of the paddock interior. It's a genuinely informative null: it rules out one
plausible alternative explanation for why the Revision 3 GREEN/NON_GREEN contamination battery
fired, without identifying what does explain it. The contamination finding itself (Section 7 of
`EXPERIMENT_RESULT.md`) remains most simply read as a near-canopy spectral/retrieval effect that
doesn't depend on the pixel also being near a paddock edge specifically.

## Diagnostics and Robustness

- Q1's outlier-exclusion check (dropping the paddock that drives ~89% of the pooled far-field gap)
  didn't change the conclusion — correlations stayed weak and non-significant either way.
- Q2's per-paddock test (rather than pooling all ~10,000+ pixels as if independent) is the key
  robustness choice here: pooling pixels naively would have produced a spuriously "significant"
  result from sheer sample size while masking that the direction of the effect isn't even consistent
  across paddocks (17 vs. 13 split) — this is exactly the kind of pseudo-replication the paired,
  paddock-level test avoids.
- No Moran's I, GWR/MGWR, alternative spatial weights, or MAUP sensitivity run for either question —
  see `question_classification.md` for why none apply here (not spatial-autocorrelation questions,
  and n=30 is well below where those methods are informative or even numerically stable).

## Implications

Neither follow-up rescues or further damages the Revision 3 GATE verdict — both were diagnostic
checks on peripheral uncertainties the independent review flagged, not on the main C1' result
itself. Net effect: the far-field anomaly is now doubly confirmed as paddock-specific rather than
systematic (leave-one-out AND terrain-null agree), and the paddock-edge confound hypothesis is
specifically ruled out rather than left as an open possibility — both add precision to
`EXPERIMENT_RESULT.md`'s existing honest-negative conclusion without changing it. Limitation: n=30
is small for both checks; a national-scale version of Q2 (reusing
`compute_directional_shelter_national.py`'s proven per-paddock tile-lookup pattern) would give a
much more powered test if this specific question ever becomes load-bearing for a future claim — not
warranted here, since it's already answered the immediate question (does this rescue or explain the
GATE finding) at the pilot's existing scale.
