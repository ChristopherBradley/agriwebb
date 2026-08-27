# Experiment Tracker — Tree Cover and Pasture Biomass

> Fresh run numbering (R001+). This is a new investigation post-NORA-restart, not a continuation
> of the archived mortality investigation's R001–R081
> (`output/archive/2026-08-27_shelterbelt-mortality-stage1-5/EXPERIMENT_TRACKER.md`).

| Run ID | Milestone | Purpose | System / Variant | Split | Metrics | Priority | Status | Notes |
|--------|-----------|---------|-------------------|-------|---------|----------|--------|-------|
| R001 | M0 | Pull `CIBO_HISTORICAL_TSDM_80X80_V3`, filtered to beta cohort | national pull, chunked, local filter | — | rows landed, coverage | MUST | TODO | One Duo push. See EXPERIMENT_PLAN.md's correction note. |
| R002 | M0 | Valid-pixel quality filter | ≥80% valid cells (proposed) | paddock-months | n retained | MUST | TODO | Threshold pending user confirmation |
| R003 | M0 | Contamination diagnostic (Idea A) | BARE/valid-pixel/amplitude ~ cover | full panel | coefficients | MUST | TODO | STOP gate if contamination signature found |
| R004 | M1 | TOTAL TSDM triptych leg | property FE spline | full panel | RR-equivalent, kg/ha per 10pp | MUST | TODO | |
| R005 | M1 | GREEN TSDM triptych leg | property FE spline | full panel | kg/ha per 10pp | MUST | TODO | |
| R006 | M1 | DRY TSDM triptych leg | property FE spline | full panel | kg/ha per 10pp | MUST | TODO | |
| R007 | M1 | Placebo (permuted cover) x3 | same specs as R004-R006 | full panel | null-distribution comparison | MUST | TODO | |
| R008 | M1 | Destocked-paddock-months estimate (Idea C) | same spec, destocked subset | destocked only | kg/ha per 10pp | MUST | TODO | Uses PADDOCK_LOAD_HISTORIES occupancy flag |
| R009 | M2 | Drought x cover interaction, SILO-defined | paddock FE, SPEI<=-1 | full panel | gamma, delta | MUST | TODO | SILO already local, no pull |
| R010 | M2 | Same interaction, BARRA-defined drought period | paddock FE | full panel | gamma, delta | MUST | TODO | Robustness axis vs R009, not a replacement |
| R011 | M2 | Continuous rainfall-anomaly robustness version | paddock FE, rolling 3/6mo anomaly | full panel | gamma, delta | NICE | TODO | |
| R012 | M3 | Confirm `linear_categories` national raster path | — | — | path found y/n | MUST | TODO | **Blocking** — do not proceed to R013 on an assumed path |
| R013 | M3 | Zonal-extract cover_linear / cover_blocky | linear_categories raster | beta paddocks | cover_linear, cover_blocky | MUST | BLOCKED | Blocked on R012 |
| R014 | M3 | Zonal-extract sheltered_frac | gch_v2_ag_indices shelter_categories | beta paddocks | sheltered_frac | MUST | TODO | Path already confirmed current (2026-08-26) |
| R015 | M3 | Horse-race: cover_pp10 vs richer covariates, TSDM outcome | property FE | full panel | partial R2/AIC | MUST | TODO | Depends on R013/R014 |
| R016 | M3 | Horse-race re-fit on archived mortality outcome | property FE, read-only reuse of archived table | archived analysis table | partial R2/AIC, coefficient by sub-covariate | MUST | TODO | Read-only against archived Stage1-5 data |
| R017 | M3 | Specification-curve sweep (Idea G) | ~20-40 specs | both outcomes | coefficient distribution | MUST | TODO | |
| R018 | M4 | Height-scaled exposure vs flat sheltered_frac (Idea M) | H-banded shares | tall-shelterbelt subset | AIC/partial R2 delta | NICE | TODO | Only if R015/R017 show a real effect worth refining |

## Deferred / Follow-On Ideas (not yet run-numbered)

Per `IDEA_REPORT.md`'s sequencing: Idea H (within-year heat gating), Idea I (phenology/senescence
timing), Idea J (pasture stability outcomes), Idea K (formal mediation cover→TSDM→mortality — only
after R004-R017 give a signed effect worth mediating), Idea L (apparent-area overstocking,
descriptive half only — mortality half is gated on crippled single-year stocking data), Idea N
(Sentinel-2 downscaling — only if R018 shows Idea M worth extending).
