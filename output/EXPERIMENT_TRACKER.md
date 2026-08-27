# Experiment Tracker — Tree Cover and Pasture Biomass (Revision 2)

> Fresh run numbering (R001+), not a continuation of the archived investigation's R001-R081.
> Replaces Revision 1's tracker after `idea-review` (run retroactively, see
> `output/IDEA_REVIEW_REPORT.md`) found the design needed hardening against interaction-specific
> confounds before any run should start.

| Run ID | Milestone | Purpose | System / Variant | Split | Metrics | Priority | Status | Notes |
|--------|-----------|---------|-------------------|-------|---------|----------|--------|-------|
| R001 | M0a | Join-key gate | `HEX(ENCRYPTED_PADDOCK_ID)` match test, 100 known IDs | — | match count | MUST | TODO | **Blocking** — do this before any pull |
| R002 | M0b | Scoped pull: CIBO TSDM + FEED_ON_OFFER + PASTURE_GROWTH_RATE + PLANT_COMPOSITION + full PADDOCK_LOAD_HISTORIES | ~4.7M rows, beta-ID-filtered | — | rows landed | MUST | TODO | One Duo push, same session for all five |
| R003 | M0b | Valid-pixel filter + endogenous-selection check | >=80% valid cells; test filter's response to cover x drought first | full panel | n retained, selection test result | MUST | TODO | |
| R004 | M0b | Contamination battery (a): identity-link vs PPML | same spec, two link functions | full panel | gamma under each link | MUST | TODO | Decisive artefact test |
| R005 | M0b | Contamination battery (b): mechanism-impossible stratum | same interaction, non-grazing/never-stocked | negative-control stratum | gamma | MUST | TODO | |
| R006 | M0b | Contamination battery (c): fractional-cover bands | interaction on BARE/GREEN/NON_GREEN | full panel | gamma per band | MUST | TODO | |
| R007 | M1 | Binned drought x cover interaction (anchor) | PPML, paddock FE, month FE, NRM-region clustering | full panel | gamma per bin | MUST | TODO | Pre-declared bins: 0/>0-2/2-5/5-10/10-20/>20% |
| R008 | M1 | Leverage-trimmed robustness | same spec, cover <=50% only | trimmed panel | gamma per bin | MUST | TODO | n~86 dropped |
| R009 | M1 | Terrain x drought controls | add slope/HLI/relief/aspect x drought | full panel | gamma, control coefficients | MUST | TODO | BETA_PADDOCK_TERRAIN, already probed |
| R010 | M1 | Pasture-type x drought controls | add plant-composition/pasture-class x drought | full panel | gamma, control coefficients | MUST | TODO | Already local |
| R011 | M1 | Stocking-rate first-stage placebo | stocking_rate ~ cover x drought, full PADDOCK_LOAD_HISTORIES window | full panel | gamma_s | MUST | TODO | Report as placebo, not covariate |
| R012 | M1 | Destocked-month subsample (secondary) | same anchor spec, destocked only | destocked subset | gamma per bin | NICE | TODO | Demoted from Revision 1's primary check |
| R013 | M1 | Drought-timing randomization inference | time-shifted SPEI per property, re-estimate | full panel | placebo distribution | MUST | TODO | Primary placebo, replaces cover-only permutation |
| R014 | M1 | CHM vintage / fire-confound check | pin acquisition epoch; exclude 2019-20 burnt paddocks | full panel, robustness subset | gamma | MUST | TODO | Public burnt-area mapping |
| R015 | M1 | C1b: TSDM level model (named secondary claim) | property FE | full panel | coefficient, kg/ha per 10pp | MUST | TODO | Connect explicitly to archive's open confound question |
| R016 | M2 | FEED_ON_OFFER_RECORD comparison | check SOURCE column first | overlapping paddock-dates | correlation/agreement | NICE | TODO | Check for circularity before trusting |
| R017 | M2 | PASTURE_GROWTH_RATE_RECORD comparison | derivative comparator | overlapping paddock-dates | correlation/agreement | NICE | TODO | |
| R018 | M2 | AussieGRASS / Long Paddock comparison | public modelled pasture growth | national overlap | correlation/agreement | NICE | TODO | Independent, not ground truth |
| R019 | M2 | Construct-validity battery | rainfall lag, stocking drawdown, destocking recovery, BETA vs V3 agreement | various | multiple | NICE | TODO | 544 overlapping paddocks for BETA-vs-V3 |

## Deferred (unchanged from Revision 1)

- Archived-mortality re-fit — cut entirely, would need a separately-labelled Stage 6 of the
  archive if ever revisited.
- Richer-covariate horse-race, height-scaled exposure, Sentinel-2 downscaling — need a national
  raster path the user has asked not to be used without sign-off; not needed for C1/C1b.
- Ideas H/I/J/K/L/N from `IDEA_REPORT.md` — unchanged deferral status.
