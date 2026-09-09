# Statistics for the shelter × mortality analysis: what the models do, and tasks to learn them

**Date**: 2026-09-09. Companion to `output/DEATHS_DESIGN_NOTES_2026-09-09.md`. Written for someone
who knows the data and Python well and wants to understand *why* the design has the shape it has.
Every section ends with what it means for this project. Tasks are in §13; they use only data already
on disk and the `shelterbelts` conda env (`statsmodels`, `scipy`, `sklearn`, `matplotlib` all
present; `pymc`/`bambi` absent). R 4.3–4.5 is installed under `/apps/R/`; whether `glmmTMB` (the
colleague's package) is installed there is unchecked — task 10 starts by checking.

The one-sentence version: **we are estimating a rate ratio for a rare event, within farms, with
heavy clustering — so precision is governed by the number of deaths and the number of farms, not by
the number of animals or animal-days, and validity is governed by confounding, not by sample size.**

---

## 1. Mortality is a rate, and exposure is the denominator

A death count means nothing without knowing how many animals were at risk for how long. The
natural denominator is **animal-days**: 100 sheep for 30 days = 3,000 animal-days. Rates:

- deaths per 1,000 animal-days (the colleague's `DEATHS_PER_1000_ANIMAL_DAYS`)
- annual mortality % = deaths / (animal-days / 365.25) × 100

Our 37 qualifying farms: sheep 0.148 per 1,000 animal-days = 5.4%/yr; cattle 0.043 = 1.6%/yr.

Exposure in AgriWebb comes from `PADDOCK_LOAD_HISTORIES` stays (head × days, end date exclusive).
Getting exposure right is half the analysis: the archive's Stage 5 lambing result was downgraded
purely because its exposure table covered 8 months of one year (`agriwebb-paddock-duration-tested`
memory), and the colleague's overlap-trim rule exists because untrimmed stays double-count.

## 2. From counts to rates: the offset

A Poisson regression models `E[deaths] = μ = exp(Xβ)`. To model a *rate* you write
`μ = animal_days × exp(Xβ)`, i.e. `log μ = log(animal_days) + Xβ`. The `log(animal_days)` term has
a coefficient fixed at 1 — that is an **offset**. Everything else is unchanged. This is why every
model in this project and in his Appendix C has `offset(log(animal_days))`.

Consequence: a coefficient β on a predictor x means the death *rate* multiplies by exp(β) per unit
of x, regardless of how many animals were present. That multiplier is the **rate ratio (RR)**.
Stage 1's headline "RR 1.190 per +10 pp cover" means: within a property, a paddock with 10 pp more
canopy had a 19% higher death rate per animal-day.

## 3. Poisson, overdispersion, negative binomial

Poisson assumes variance = mean. Death counts across paddocks or farm-months are far more variable
than that (disease outbreaks, mustering losses, bulk records, farm habits): **overdispersion**.
Ignoring it leaves the point estimate roughly right but makes standard errors and p-values far too
small.

The **negative binomial** adds a dispersion parameter: `var = μ + μ²/θ` (his `nbinom2`; in
`statsmodels` the parameter is α = 1/θ). Stage 1 estimated α = 4.18 — severe. Poisson gave RR 1.44,
NB gave 1.19: the point estimates differ too, because NB down-weights the very high-count units
that dominate a Poisson fit. Quasi-Poisson (inflate the SEs by a scale factor) is the cheap
alternative and agrees on sign.

Rule for this project: **always fit NB (or quasi-Poisson) and report the dispersion.** If it is
near 1, Poisson is fine. It won't be.

## 4. Fixed vs random farm effects — what "within farm" buys

Farms differ 20-fold in baseline mortality (design notes §5). Any predictor that varies between
farms (tree cover does: hill-country farms are treed and run sheep) will pick up farm effects
unless you remove them.

- **Fixed effects (FE)**: a dummy for every farm. The estimate uses only *within-farm* contrasts
  (paddock A vs paddock B on the same farm). Anything constant within a farm — climate, region,
  manager, breed mix, reporting habit — is differenced out. Cost: you cannot estimate the effect of
  anything that is constant within a farm, and farms with no within-farm variation contribute
  nothing (Stage 1: 586 zero-death paddocks in 61 properties dropped).
- **Random effects (RE)**: farm intercepts drawn from a normal distribution; the estimate is a
  precision-weighted blend of within- and between-farm information (**partial pooling**). More
  efficient, and lets you include farm-level predictors — but it *assumes* farm effects are
  uncorrelated with the predictors. When treed farms have different baseline mortality for reasons
  other than trees, RE is biased toward the between-farm (confounded) answer.
- **Mundlak / within-between**: add the farm-mean of the predictor as its own covariate in an RE
  model. The coefficient on the deviation-from-mean is the within effect (= FE); the coefficient on
  the mean is the between effect. Stage 1 R010: within RR 1.147, between − within 0.845 (p = 0.51)
  — the association was entirely within-property.

His model uses `(1|farm) + (1|region)` (RE). Ours needs FE for the shelter contrast, and can report
the RE version for comparability. Both need the offset.

**Identification, in one line**: with *paddock* FE, cover's level is not identified at all (it's
constant within a paddock) — only cover × time-varying interactions are. With *farm* FE, cover's
level is identified from paddock-to-paddock variation inside the farm.

## 5. Clustering and effective sample size

Observations inside a farm are correlated (shared weather, manager, recording habit). Treating
2,000 paddock-months on one farm as 2,000 independent observations overstates precision badly.
Fixes:

- **Cluster-robust standard errors** at the farm (or property-cluster) level — the default. Stage 1
  clustered at 3 km property clusters and checked 1/3/8 km.
- **Design effect** intuition: with intra-cluster correlation ρ and m observations per cluster,
  effective n ≈ n / (1 + (m − 1)ρ). With 37 farms and strong ρ, the effective n is closer to 37
  than to the number of animal-days.
- **Spatial autocorrelation**: after farm FE, residuals should not be spatially patterned. Stage 1's
  residual Moran's I = 0.182 (p = 0.001) was one of its two fired gates — neighbouring paddocks
  shared something the model didn't have.
- The biomass plan clusters at NRM-region/state for drought interactions because Australia has ~2–3
  independent drought episodes in the window, not 154.

## 6. Interaction terms, and what fixed effects do *not* protect

An interaction `heat × shade` asks: is the heat–death slope different in shaded paddocks? With
paddock FE, the *level* of shade is differenced out — but the interaction is identified from
anything that (a) is fixed within a paddock, (b) correlates with shade, and (c) changes how the
paddock responds to heat. Terrain (gullies are treed and cold), pasture type, distance from water,
inspection frequency all qualify. FE does not touch them because they enter through the
time-varying term.

This project has a live example: B6's `chill × cover` came out robust and wrong-signed and got
*stronger* under every restriction (`agriwebb-fe-interaction-lesson`). The rule now: **any
interaction design must name the specific time-varying channels that could confound the
interaction, and test them** — terrain × heat, pasture type × heat, a stocking-response placebo,
and a mechanism-impossible stratum (§8).

## 7. Case-crossover and conditional logistic regression

Design for "did deaths happen *on* heatwave days": each death is its own **stratum**; its exposure
on the death day is compared with exposure on **control days** from the same paddock in the same
month/year when the paddock was known to be stocked. Everything constant within the stratum —
paddock, farm, season, year, terrain, management — cancels. Fit with **conditional logistic
regression** (`statsmodels ConditionalLogit`; `run_coldstress_casecrossover.py` is a working
implementation).

Two properties that matter here:
1. Shade's main effect is not identified (constant within stratum) — only `heat × shade` is.
   That is the point of the design, and also §6's vulnerability.
2. It is only as good as the **event date**. Stage 2 found `OBSERVATION_DATE` is a discovery
   date: 83% equal `DISPOSAL_DATE`, deaths are recorded on weekdays 5.7× more than chance, and
   they cluster 3.5× on mob-movement days. A delayed date attenuates the true weather effect and
   can manufacture an interaction with anything correlated with delay (remoteness, tree cover).
   Today's finding that deaths are *depleted* on hot days (design notes §6) is the same problem
   from another angle.

## 8. Negative controls, placebos, and pre-registration

- **Negative-control stratum**: fit the same model where the mechanism cannot operate. Stage 1 did
  this in yards/feedlots/pens (trees can't shelter confined stock) and found the same RR (1.236) —
  which is how it knew the association was confounded, not causal. Any new shelter design must
  carry this stratum, using his `pasture_state_group` confinement classes.
- **Placebo / permutation**: shuffle the exposure's *timing* (drought months, heat days) within
  each unit and re-fit many times; the real estimate should sit in the tail of the placebo
  distribution. Permuting only the cross-sectional exposure is weaker.
- **Pre-registration**: fix the primary outcome, exposure classes, exclusion rules, model, strata
  and stopping rules *before* fitting. This project has paid for post-hoc design three times
  (`agriwebb-biomass-block0-gated`). Write the plan, then run `experiment-design`.

## 9. Seasonality and time

Deaths are seasonal (sheep peak June; cattle December on small counts). Options: month dummies
(11 parameters), or **Fourier terms** `sin(2πm/12), cos(2πm/12), sin(4πm/12), cos(4πm/12)` (4
parameters, smooth, his choice). Add year as a factor for drought years and reporting drift. In a
case-crossover, season is handled by the stratum (same paddock-month).

## 10. Power and sample size — the numbers that actually matter

For a rate ratio estimated from event counts, the approximate standard error of log RR from two
groups with d₁ and d₂ deaths is `sqrt(1/d₁ + 1/d₂)`. Animal-days barely enter; **deaths do**. To
detect a true RR at two-sided α = 0.05 with 80% power, with equal deaths d per group:

`d ≥ 2 × (1.96 + 0.84)² / (ln RR)² ≈ 15.7 / (ln RR)²`

| True RR | Deaths needed per group | Total |
|---|---|---|
| 0.5 | 33 | 65 |
| 0.7 | 123 | 250 |
| 0.8 | 315 | 630 |
| 0.9 | 1,414 | 2,830 |

Read the other way, the smallest RR detectable with n records per group is `exp(−sqrt(15.7/n))`:

| Design in this cohort | Records available | Per group | Detectable RR (independence assumed) |
|---|---|---|---|
| 3-day heatwave days (THI ≥ 79) | 243 | ~120 | **0.70** |
| Any THI ≥ 79 day | 556 | ~280 | 0.79 |
| All summer deaths | 3,179 | ~1,590 | 0.90 |
| All-year, all deaths (mob, beta farms) | 16,069 | ~8,000 | 0.96 |

Three corrections all make it worse: overdispersion (multiply the variance by roughly
1 + α·μ), clustering (31% of hot-day death head is on 2 farms), and using head instead of records
(a 40-head mob record is one event, not 40). Two conclusions: the heatwave-day design cannot see a
realistic shelter effect (0.8–0.9) in this cohort; the all-cause design has power to spare and its
problem is confounding. Task 8 does this by simulation, which is how to do it properly when
clustering and overdispersion matter.

## 11. Many strata = many chances to be fooled

Species × breed × age × sex × region gives dozens of subgroup tests. At α = 0.05, 24 null tests
produce ~1.2 "significant" results on average. Options: one pre-registered primary (sheep, all
classes) and everything else labelled secondary; **Holm/Bonferroni** across secondaries; or a
**hierarchical model** that estimates all strata at once with shrinkage toward the common effect
(the honest version of "does it hold in every region"). A forest plot of per-stratum estimates
with CIs, not a table of p-values.

## 12. Reading this project's own history as a statistics course

| Episode | Lesson |
|---|---|
| Stage 1: RR 1.19, survives every covariate, then fires the confined-paddock negative control | Robustness to covariates ≠ causal; a negative control is the only test of confounding you didn't think of |
| Residual Moran's I after FE | FE removes farm-level, not neighbourhood-level, structure |
| B6: null main effect, robust wrong-signed interaction | FE protects levels, not interactions; a discovery-date outcome can manufacture interactions |
| Dedup key bug (44% → 94% attribution) | Check the denominator before the model |
| Stage 5 exposure table covered 8 months | Exposure is half the estimate |
| Cover–mortality *strengthens* on cleaner data | Data quality was a testable, refutable explanation — test explanations, don't assume them |

---

## 13. Tasks

Ordered; each builds on the last. Suggested home: `notebooks/stats_learning/` or
`src/agriwebb/learning/`, with a short markdown note of what you saw after each. Keep runs under
5 min on the login node or `qsub` them (`agriwebb-pbs-smoketest-first`).

**Task 1 — Rates by hand (§1).** From
`/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/sustainability/monthly_farm_death_rates_mortality_study_mob_2026-09-07.csv`,
filtered to our 37 farms (join `beta_records_2026-08-26.csv` `ENCRYPTED_FARM_ID`, upper-cased):
(a) reproduce design notes §5 — deaths, animal-days, annual % by species × age class; (b) plot the
per-farm annual % distribution; (c) look up published shade-area-per-head recommendations for
cattle and sheep and write down the three class thresholds you would pre-register. *Aha*: the
farm-to-farm spread is 20×; any effect you're chasing is 0.8–0.9×.

**Task 2 — Poisson → NB by simulation (§2–3).** Simulate 500 paddocks with animal-days drawn
log-normally, true rate `λ = 0.0001 × exp(β·x)` with x ~ N(0,1) and β = ln(0.8). (a) Draw
Poisson counts, fit `smf.glm(..., family=Poisson(), offset=np.log(ad))`, recover β and its CI.
(b) Multiply each paddock's λ by a Gamma(shape = 1/α, scale = α) draw with α = 4 before drawing
counts; refit Poisson and `NegativeBinomial()`; compare SEs and coverage over 200 replicates.
*Aha*: Poisson CIs cover the truth far less than 95% of the time once α is real.

**Task 3 — Within vs between (§4).** Add 40 farms to task 2. Give each farm a baseline log-rate
u_f ~ N(0, 1) and make x correlated with u_f (treed farms have higher baseline). Fit: pooled (no
farm term), farm FE (`C(farm)`), farm RE (`statsmodels` `GLMGam`/`MixedLM` is awkward for counts —
use the Mundlak trick instead: add the farm mean of x as a covariate to the pooled NB). *Aha*:
pooled is biased, FE and Mundlak-within recover β, the Mundlak-between coefficient shows the
confounding.

**Task 4 — Reproduce Stage 1 and its negative control (§4, §8).** Load the archived
`output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/data/analysis_table.parquet`.
Fit NB with property FE, `offset(log(animal_days))`, `cover_pp10` + `log_area` + `log_stocking`,
on grazing paddocks; then on the yard/feedlot/pen/laneway stratum. Compare with R005 (1.190) and
B5 (1.236). *Aha*: what a fired negative control looks like in your own hands.

**Task 5 — Clustering (§5).** On the task 4 fit, compare naive SEs, `cov_type='cluster'` by
property, and a cluster bootstrap (resample properties with replacement, 500 draws). Compute
Moran's I on the residuals with paddock centroids (`libpysal`/`esda` if present, else a hand-rolled
k-nearest-neighbour weights version). *Aha*: the naive CI is a fantasy.

**Task 6 — The interaction trap (§6).** Simulate paddock × month panels with paddock FE, a drought
indicator, and a true `drought × cover` effect of zero. Add a hidden terrain variable that is
correlated with cover and that *amplifies* drought mortality. Fit `drought × cover` with paddock FE
and watch it come out significant. Then add `drought × terrain` and watch it go away. *Aha*: B6, in
20 lines.

**Task 7 — Case-crossover with a discovery-date bug (§7).** Simulate daily deaths in 300 paddocks
over 2 summers with a true heat effect (RR 1.3 per +1 SD THI) and a true `heat × shade` of RR 0.85.
Build strata like `run_coldstress_casecrossover.py` (death day vs same paddock-month stocked days),
fit `ConditionalLogit`, recover both. Then delay each recorded date by 0–5 days with the delay
increasing with shade, and refit. *Aha*: the main effect attenuates and the interaction flips —
the archive's B6 pattern, reproduced synthetically.

**Task 8 — Power by simulation (§10).** Take the real farm-level daily THI for our farms
(`aw_active_farms_thi_2026-09-07.csv`, filtered as in `explore_deaths_on_hot_days.py`) and the
real per-farm death counts. Assign half the paddocks to "shade". Simulate deaths with
`heat × shade` RR ∈ {0.5, 0.7, 0.8, 0.9}, keeping the real total of 243 heatwave records, and
compute the share of 500 simulations where the interaction is significant. Compare with the
analytic table in §10; then add farm clustering (a shared farm random effect) and see power drop
further. *Aha*: 0.7 is the floor, and clustering pushes it toward 0.6.

**Task 9 — Multiplicity (§11).** Simulate 24 strata (2 species × 4 ages × 3 sexes) with no true
effect; count significant strata over 1,000 replicates; apply Holm; then fit all 24 with a shared
prior (a simple empirical-Bayes shrinkage: shrink each estimate toward the pooled mean by
τ²/(τ² + SE²)). *Aha*: the forest plot of raw estimates always has a winner; the shrunk one
usually doesn't.

**Task 10 — His model, in R (§3–4, §9).** `module load R/4.5.0` (or the version present);
`Rscript -e 'library(glmmTMB); library(DHARMa)'` to check availability. If present, run his
Appendix C model on `MONTHLY_FARM_DEATH_RATES_MORTALITY_STUDY_MOB` restricted to our 37 farms and
`SPECIES == "Sheep"`, without the density/biomass predictors (we don't have them for MOB farms
yet): cohort factors + year + Fourier + `(1|farm)` + offset, `nbinom2`. Look at `DHARMa`
residuals and the estimated θ. Then add a farm-level shade class (share of paddocks with ample
shade) and note that its coefficient is a *between-farm* estimate — which is why the paddock-level
FE design exists. *Aha*: you now understand his model well enough to ask him the THI question.

**Task 11 (optional) — Adopt his overlap-trim rule.** Implement "trim each stay's end to the next
stay's start for the same livestock_id" in a copy of `build_paddock_deaths.py`; re-run the smoke
test; compare `deaths_head_disagree` before and after. This one produces a real project artefact.

---

## Short reading list (standard references — check editions)

- Gelman & Hill, *Data Analysis Using Regression and Multilevel/Hierarchical Models* — FE/RE,
  partial pooling, simulation-based inference.
- McElreath, *Statistical Rethinking* — the clearest treatment of multilevel models and why
  shrinkage is not optional.
- Hilbe, *Negative Binomial Regression* — overdispersion, offsets, rate models.
- Maclure (1991), "The case-crossover design", *Am J Epidemiol* — the original design paper.
- Rothman, Greenland & Lash, *Modern Epidemiology* — rates, negative controls, confounding;
  Lipsitch, Tchetgen & Cohen (2010) on negative-control exposures/outcomes.
- Angrist & Pischke, *Mostly Harmless Econometrics* — fixed effects, clustering, and what an
  interaction with FE does and doesn't identify.
- Wooldridge on the Mundlak device; Cameron & Miller (2015), "A practitioner's guide to
  cluster-robust inference".
