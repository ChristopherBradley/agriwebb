# Experiment Tracker — Tree Cover and Pasture Biomass (Revised)

> Fresh run numbering (R001+), not a continuation of the archived investigation's R001-R081
> (`output/archive/2026-08-27_shelterbelt-mortality-stage1-5/EXPERIMENT_TRACKER.md`). Replaces the
> original 18-run, two-claim tracker after `refine-research` cut the plan to one claim — see
> `output/refine-logs/REFINE_REPORT.md` for why.

| Run ID | Milestone | Purpose | System / Variant | Split | Metrics | Priority | Status | Notes |
|--------|-----------|---------|-------------------|-------|---------|----------|--------|-------|
| R001 | M0 | Pull `CIBO_HISTORICAL_TSDM_80X80_V3`, filtered to beta cohort | national pull, chunked, local filter | — | rows landed, coverage | MUST | TODO | One Duo push |
| R002 | M0 | Valid-pixel quality filter | >=80% valid cells | paddock-months | n retained | MUST | TODO | Threshold pre-declared, not swept |
| R003 | M0 | Contamination diagnostic | BARE/valid-pixel/amplitude ~ cover | full panel | coefficients vs. pre-declared numeric pass/fail rule | MUST | TODO | STOP gate |
| R004 | M1 | Descriptive TOTAL/GREEN/DRY triptych + placebo | property FE, 1000-permutation placebo | full panel | kg/ha per 10pp vs placebo band | MUST | TODO | Context table, not the claim |
| R005 | M1 | Drought x cover interaction, SILO SPEI-3/6 | paddock FE, PPML, month FE, wild bootstrap SEs | full panel | gamma, delta | MUST | TODO | **Anchor result** |
| R006 | M1 | Destocked-month subsample replication | same spec as R005 | destocked only | gamma, delta | MUST | TODO | Anti-claim (b) check |
| R007 | M1 | Biomass negative-control stratum | same spec | non-grazing / spatially-offset placebo stratum | gamma, delta | MUST | TODO | Anti-claim (c) check |
| R008 | M1 | Residual spatial autocorrelation gate | Moran's I on model residuals (reuse archived B4.1 code) | full panel | Moran's I, p-value | MUST | TODO | Fallback: spatial-block CV if significant |
| R009 | M1 | log(1+TSDM) OLS robustness | OLS, same FE structure | full panel | gamma, delta | NICE | TODO | Named robustness, not primary |

## Deferred (not run-numbered — pending C1's result and/or user sign-off)

- Archived-mortality re-fit (previously "C2") — cut entirely; if revisited, scope as a
  separately-labelled Stage 6 of the archived investigation, not this tracker.
- Richer-covariate horse-race (linear/blocky, wind-sheltered fraction, specification-curve sweep),
  height-scaled exposure (Idea M), Sentinel-2 downscaling (Idea N) — all need a national 10m
  category raster whose current path is **unconfirmed**; the user has asked not to proceed without
  sign-off (candidate path `/scratch/xe2/cb8590/barra_trees_s4_ag_noxy_df_4326_2025/indices/` is
  under active concurrent development in a separate project).
- Seasonal wind-sheltered fraction (wind rotates on fixed geometry) — flagged in
  `FINAL_PROPOSAL.md` as the strongest deferred follow-on, but needs new raster processing, not a
  zonal join.
- Ideas H/I/J/K/L/N from `IDEA_REPORT.md` — unchanged deferral status.
