# Pre-registration: shelter × livestock mortality on the AgriWebb beta cohort

**Date**: 2026-09-09. **Status**: steps 1–6 of `DEATHS_DESIGN_NOTES_2026-09-09.md` §8 executed and
fixed; step 7 (`experiment-design`) runs against this document. **Nothing in the primary
specification has been fitted to the real exposure.** The one thing deliberately withheld is the
estimate itself — see §3.4 for exactly what has and has not been looked at.

Everything below is backed by a script and a log, listed in §8.

---

## 0. What changed today, and why it matters before anything else

Two corrections landed while building the data, and both change numbers this project has been
quoting.

**0.1 `PADDOCK_LOAD_HISTORIES` is not internally overlapping.** Measured on all 2,682,116 rows of
the 2026-09-07 pull: **0 stays need trimming**. Consecutive stays for a livestock already satisfy
`END == next START` exactly — the table is a clean chain of half-open intervals. The DB owner's
overlap-trim rule was adopted anyway (it costs nothing and the next pull may differ) but it is a
no-op here.

What was actually happening is worse and easier to fix: `attribute_load_histories` tested
membership with an **inclusive** end (`S <= D <= E`), so on any boundary date a death matched both
the stay ending that day and the stay starting it, and `drop_duplicates` picked one arbitrarily.
That is the "2 to 18 candidate paddocks covering the same mob on the same day" of
`LIVESTOCK_DEATHS_ATTRIBUTION.md` §"Why do the two sources disagree" — **not** overlapping rows.

His literal rule (strictly exclusive end) is also wrong here, and dangerously so: a stay's end date
is when the animal left, and for an animal that left by dying that **is** the death date.
Measured: 354 of 355 placeable IAM deaths and 88 of 382 mob deaths sit exactly on the last stay's
end; `D < E` collapses IAM attribution from 89% to 10%.

The rule now in `build_paddock_deaths.load_spans`: **the end day belongs to the stay unless a
following stay starts on it**. Result on the full data:

| Rule | mob deaths placed by load-histories | matched ≥2 paddocks |
|---|---|---|
| old, inclusive end | 15,645 | **19–23%** (arbitrary tie-break) |
| his rule, exclusive end | far fewer (IAM 89% → 10%) | 0% |
| **adopted: end closed unless claimed** | **15,645** | **0%** |

Occupancy days count the same way (+1 day when the end is unclaimed), so the numerator and the
offset now agree about who was where. This is a strict improvement: same coverage, no ambiguity.

**0.2 `MONTHLY_FARM_EXPOSURE` covers 1 of our 37 qualifying farms**, not all of them. The design
notes §3 table lists it beside `MONTHLY_FARM_DEATH_RATES_..._MOB` as "already the MOB/sheep
farm-month outcome table for our 37 farms". Only the death-rates view is. Any farm-month exposure
we need for the 37 comes from the death-rates view's own `TOTAL_ANIMAL_DAYS` denominator, or from
`PADDOCK_LOAD_HISTORIES`. (Also: his two views disagree on case — `sheep`/`cattle` in one,
`Sheep`/`Cattle` in the other.)

---

## 1. Outcome tables — FIXED

Two tables, built, on disk, and both reproducing known numbers as a check.

### 1.1 Farm × month (comparability and drought arm)
`build_farm_month_panel.py` → `farm_month_panel_SENSITIVE.parquet`

- His `MONTHLY_FARM_DEATH_RATES_MORTALITY_STUDY_MOB`, restricted to the **37** beta farms on his
  MOB qualifying list: 22,829 farm-month-cohort rows, 2023-01 → 2025-12, grain
  farm × month × species × age class × sex × breed.
- His own sparse-cohort rule applied as a flag (2.9% of rows have < 30 animal-days).
- Added: farm-month THI summaries (mean/max THI, day counts over 68/72/79/86, 3-day heatwave days,
  frost days) at **96.7%** coverage; SPEI-3/6 at **96.3%**; a farm-level shade summary for all 37.
- **Check passed**: baseline reproduces design notes §5 exactly — sheep 5.42%/yr (39,310 deaths,
  725,563 head-years, 32 farms), cattle 1.55%/yr (1,595 deaths, 102,645 head-years, 35 farms).

### 1.2 Paddock × month (the shelter contrast) — the primary table
`build_paddock_deaths.py` → `death_events_2026-09-07_SENSITIVE.parquet` (22,506 attributed events,
107,383 head) → `build_paddock_month_panel.py` → `paddock_month_panel_SENSITIVE.parquet`

- Window **2019-01 → 2026-06** (90 months). Deaths outside it are reported, not silently dropped.
- 176,626 paddock-months over 6,880 paddocks and 106 farms; **analysis-ready** (occupied,
  canopy-measured, grazing, not bookkeeping-named, on a qualifying farm): **114,796 paddock-months,
  3,361 paddocks, 37 farms, 582M animal-days**.
- Offset: animal-days from the same cleaned occupancy panel the deaths were attributed against.
- 638 paddock-months carry deaths but no occupancy row (1,062 head, 1.7% of head). They have no
  offset and are excluded; the count is reported because a large number would mean the offset is
  wrong rather than the outcome.

Primary species: **sheep** (§6).

---

## 2. Exposure — FIXED

### 2.1 Three-class shade sufficiency (primary)
Canopy m² per head **actually present that month**, not a time-averaged whole-history figure.

*How "head present" is computed, and why it needed care*: 73% of paddock-months contain more than
one stay and 67% more than one distinct mob, so concurrent head cannot be read off a single stay.
Summing stay-days over-counts when mobs are concurrent; taking the longest stay under-counts when
they are sequential (median 1.13×, 4× at the 90th percentile) — and either error feeds straight
into the exposure class. The panel therefore reconstructs each paddock's **daily head** exactly
(+HEAD at a stay's start, −HEAD at its end, cumulative sum, collapsed to constant-head segments),
so `occupied_days` is the true union of occupied days and `mean_head = animal_days / occupied_days`
is the head that actually had to share the shade on an average occupied day. (Measured effect of
the fix: ~1% of paddock-months change class — small, but it is the exposure variable.)

Thresholds are from the literature, not from our own quantiles — design notes §7 warns explicitly
against quantile thresholds:

| Species | `none` | `limited` | `ample` | Source |
|---|---|---|---|---|
| sheep | < 0.4 m²/head | 0.4 – 2.0 | ≥ 2.0 | 0.4 = NSW DPI / MLA containment minimum; 2.0 = the provision used in sheep shade experiments that shifted respiration rate and behaviour (Saunders 2024: 2 m²/sheep; Knight 2023: 18 m² for 20 sheep = 0.9; López 2015: 3) |
| cattle | < 1.5 m²/head | 1.5 – 3.0 | ≥ 3.0 | 1.5 = MLA feedlot minimum; 3.0 ≈ the level that beat 2.7 on performance in feedlot heifers (Aguilar-Quiñones 2022) |

Support in the analysis-ready panel (crude rates are **unadjusted and pooled across farms**, so
they are not the estimate and are not interpretable as one — see §3.4):

| class | paddock-months | paddocks | farms | animal-days | deaths (arm1) | records |
|---|---|---|---|---|---|---|
| none | 28,697 | 1,099 | 34 | 132.0M | 10,014 | 2,306 |
| limited | 9,763 | 879 | 35 | 86.1M | 4,656 | 985 |
| ample | 76,336 | 2,524 | 37 | 363.8M | 27,727 | 5,278 |

**36 of 37 farms have ≥2 classes present and 33 have all 3** — the within-farm contrast the design
depends on exists.

### 2.2 Secondary exposure axes
- `pct_canopy` continuous (`cover_pp10`, per +10 pp) — the Stage 1 variable, for continuity.
- `pct_shadow_free_sheltered` — the directional/shadow-free fraction, as a robustness axis
  (Revision 3, `EXPERIMENT_RESULT.md` §7).
- Canopy distance zones (`pct_b_0_20`, `pct_b_20_40`) for a near-canopy sensitivity check.

### 2.3 The caveat that travels with all of it
Canopy area is not usable shade. Ginane et al. (2025) found ewes in a pasture with **one tree**
(0.8% canopy) spent 44% of scans in its shade — so a low-canopy paddock is not a no-shade paddock,
which is exactly why the `none` class is defined by a per-head ratio and not by a canopy
percentage. This project's own shadow pilot means canopy area approximates shade area only near
solar noon (when heat shade matters), not at low sun (when cold shelter matters).

---

## 3. Model — FIXED

### 3.1 Primary specification
```
deaths_head_arm1 ~ C(shade_class, Treatment(reference='none'))
                 + C(farm) + C(year) + sin1 + cos1 + sin2 + cos2
                 + log_area + log_stocking
                 + offset(log(animal_days))
family  = NegativeBinomial (dispersion estimated)
SEs     = cluster-robust at the farm
```
Farm fixed effects for the shelter contrast; 2-harmonic Fourier seasonality and year factors as in
his Appendix C. Farms with no within-farm variation in shade class are dropped explicitly so the
reported farm count is the count the estimate uses (30 farms, 1,810 paddocks, 68,060 paddock-months,
36,040 sheep deaths).

### 3.2 Companion specification, for comparability with him
The same terms with `(1|farm) + (1|region)` random intercepts instead of farm FE, `glmmTMB`
`nbinom2`, so a number can be placed next to his cattle GLMM. Reported **as a between+within
blend**, never as the causal estimate — see `STATS_LEARNING_GUIDE` §4.

### 3.3 Mandatory gates
1. **Confined-paddock negative control.** Same model on yard/pen/feedlot/laneway paddocks, where
   trees cannot shelter grazing stock. Available in the panel: 6,202 paddock-months, 691 paddocks,
   2,638 deaths, all three shade classes present. **If it returns the same sign and magnitude, the
   result is confounded and is reported as such** — this is how Stage 1's RR 1.19 was retired.
2. **State-wise refits** and a forest plot (NSW 21, Vic 7, Tas 4, Qld 3, SA 2 farms), using his
   `GEO_STATE` / `OVERALL_REGION`.
3. **Residual spatial autocorrelation** (Moran's I on paddock centroids after farm FE). Stage 1's
   0.182, p = 0.001 was a fired gate.
4. **Permutation null.** The within-farm permutation distribution in §3.5 is the reference the real
   estimate is judged against, not the asymptotic p-value alone.

### 3.4 What has been looked at, and what has not
Fitted so far: **nothing on the real exposure.** What has been seen is the marginal support table
in §2.1 (counts, animal-days, and an unadjusted pooled crude rate per class) — needed to confirm
every class has support, and uninterpretable as an effect because it has no farm adjustment. The
adjusted estimate is produced by `deploy-experiment` after `experiment-design` locks the plan.

### 3.5 Machinery check (running)
`verify_model_machinery.py` fits the pre-registered specification **only to data whose shade class
has been permuted among the paddocks of each farm**, which is the exact null the design is tested
against, and to permuted data with a known effect thinned in. It answers three questions that must
be settled before the real fit, not after:

- **A convergence** — does an NB rate model with ~40 farm/year dummies, an offset and cluster-robust
  SEs fit this panel, and how long does it take?
- **B calibration** — does the test reject at 5% under a true null? At 30 clusters, cluster-robust
  inference is in the regime where it is known to under-cover. If the rejection rate exceeds ~10%,
  the pre-registration switches to a **wild cluster bootstrap or the permutation p-value**, and
  that decision is taken now rather than after seeing the answer.
- **C power** — inject RR 0.7 / 0.8 / 0.9 by binomial thinning and count rejections, carrying the
  real overdispersion and the real clustering (`STATS_LEARNING_GUIDE` task 8, on the real panel).

Results append to §9 when the job lands.

---

## 4. Pre-death move rule — FIXED, three arms, all built

`days_since_arrival` is measured against the start of the **run** of unbroken occupancy of the
counted paddock, so a mid-stay head-count correction does not read as a fresh arrival. Known for
100% of attributed events (the old duration-based measure missed IAM entirely: it flagged 0 IAM
same-day deaths where the run-based one finds 38 in a 400-record sample).

| arm | rule | events kept | head kept |
|---|---|---|---|
| **arm1 (primary)** | drop deaths ≤ 1 day after arrival | 13,006 | 70,184 |
| arm7 | drop deaths ≤ 7 days after arrival | 10,828 | 61,363 |
| arm7r | **reassign** ≤ 7-day deaths to the origin paddock (what he actually does) | 16,861 | 97,927 |

6,033 events are ≤7 days after arrival; 5,303 (87.9%) have a known origin paddock and are moved
there under arm7r; 730 have none and stay put. All three ship as separate per-paddock and
per-paddock-month columns, so switching arm needs no re-attribution. **The estimate should not
depend on the arm; if it does, that is the finding.**

---

## 5. Heat and drought — FIXED, and the §6 gate is now resolved

### 5.1 The hot-day depletion is largely an artefact. Verdict: no heat main effect, in either direction.
`explain_hotday_depletion.py` tested the four explanations the design notes named.

**T1 — denominator.** The original comparison used farm-**days**. Farms genuinely carry fewer
animals on hot days (summer mean 6,578 head on THI ≥ 79 days vs 9,302 otherwise — southern farms
destock over summer). Rebuilding the denominator as true animal-days moves most of it:

| | farm-day denominator | animal-day denominator |
|---|---|---|
| all year, THI ≥ 79 | 0.75 | **0.91** |
| summer, THI ≥ 79 | 0.80 | **1.09** |
| all year, 3-day heatwave | 0.35 | 0.52 |
| summer, 3-day heatwave | 0.35 | 0.61 |

**T2 — reporting behaviour, refuted.** If nobody works stock on hot days, farm activity would fall
with heat. It rises: mob movements are **enriched** 1.26× on THI ≥ 79 days all year, 1.48× in
summer, and 1.89× on summer heatwaves. Weekday shares confirm recording is a weekday habit (5.2%
of death head on Saturdays vs 14.3% of days), but restricting to weekdays leaves the picture
unchanged (0.84 / 0.43). "Farmers don't record deaths on hot days" is not what is happening.

**T3 — species.** 27 of the 37 qualifying farms are sheep-dominant by animal-days, 6
cattle-dominant, 4 mixed. On sheep-dominant farms with an animal-day denominator: THI ≥ 79
enrichment **0.94**, heatwave 0.59 (89 records). The depletion is not a species artefact.

**T4 — within farm-month, the decisive test.** Comparing each death only against other days the
same farm was stocked in the same month, weighted by animal-days — which differences out farm,
season and composition:

| | strata | O/E on head | O/E on records |
|---|---|---|---|
| THI ≥ 79 | 558 | **1.01** | 0.89 |
| 3-day heatwave | 281 | 0.65 | **0.92** |

**Conclusion**: at THI ≥ 79 the depletion vanishes entirely once the denominator and the
farm-month composition are handled. The residual heatwave signal is present in head (0.65) but not
in records (0.92), i.e. it is carried by a few large bulk records rather than by more death events.
The honest statement is **there is no detectable heat–mortality relationship in this cohort in
either direction**, not "deaths are depleted on hot days". Design notes §6 and the
`agriwebb-colleague-iam-pipeline-baseline` memory should be read with this correction.

### 5.2 Decision on the heat arm: still excluded, for a corrected reason
Not because the main effect is negative — it is null — but because **there is no main effect to
modify and the power is not there**. 243 heatwave records all-year, ~120 per shade group, giving
an analytic detectable RR floor of ≈0.70 against realistic shelter effects of 0.8–0.9, before
overdispersion and clustering. A heat × shelter interaction is **not pre-registered**. It reverts
to a reported descriptive null, and the question for him (§7) stands.

### 5.3 Drought × shelter: pre-registered, as a farm-month interaction only
Available: **2,204 farm-months with SPEI-3 ≤ −1, carrying 8,461 sheep deaths across 32 farms** —
an order of magnitude more outcome than the heatwave arm.

Because `agriwebb-fe-interaction-lesson` applies in full (fixed effects protect a level term's
confounders, not an interaction term's, and B6 is this project's demonstration of exactly that on
exactly this data), the interaction is pre-registered **only with these time-varying confounder
channels named and tested alongside it**:
1. terrain × drought (treed paddocks are gullies; gullies hold moisture),
2. pasture type / `CROP_TYPE` × drought,
3. distance-to-water × drought — newly available from his paddock water metrics (949 of our
   paddocks),
4. a stocking-response placebo (does the farm destock differently in treed paddocks?),
5. the confined-paddock stratum, where the mechanism cannot operate.

If the drought × shelter term does not survive all five, it is reported as confounded.

---

## 6. Strata and multiplicity — FIXED

**Primary**: sheep, all classes, arm1, three-class shade sufficiency, paddock × month, farm FE.
One test, one number.

**Pre-registered secondaries**, Holm-corrected across the family (or reported as a hierarchical
model with shrinkage — `STATS_LEARNING_GUIDE` §11), each with a forest plot rather than a table of
p-values:
- Merino vs non-Merino (Merino carries 66% of sheep deaths on these farms)
- sex; age class — with the **0–6-month sheep class treated as uninterpretable** until he answers
  how lambs enter exposure (design notes 4.4: it reads 3.6%/yr, the lowest class, which is
  biologically impossible for lambs)
- cattle (expected underpowered: ~540 cattle deaths/yr across 35 farms)
- state-wise refits
- continuous `pct_canopy`, and the shadow-free directional fraction

**Effect-modification split, reported within every arm**: rotational vs set-stocked, from the
per-farm median stay length in the cleaned occupancy panel (≤30 days = rotational). Our farms:
**30 rotational, 7 set-stocked** (101,112 vs 13,684 analysis-ready paddock-months; 36,481 vs 5,916
deaths). This matters because the §4 move rules bite hard on rotational farms and not at all on
set-stocked ones.

**Quality sensitivity arm, not a filter** (design notes 4.5): re-estimate on records with non-blank
`FATE_DETAILS` only. 67.6% of head has blank text and text-writing is a farm habit, so using it as
a filter would be a farm selector in disguise.

---

## 7. Questions for the colleague — updated by today's results

Two are answered, three stand, one is new.

1. ~~Does his cattle GLMM show a THI main effect?~~ → **Still worth asking, and now sharper**: our
   sheep show none once the denominator and farm-month composition are handled (§5.1). Adding
   `MAX_TEMP_THI` to his model is a one-line change and would tell us whether the absence is
   sheep-specific or a property of the recording system.
2. **How do lambs enter `PADDOCK_LOAD_HISTORIES` exposure** — at birth, marking, or first record?
   The 0–6-month sheep class is uninterpretable until this is answered, and lamb survival at
   lambing is the best-documented shelter benefit in the literature.
3. **Is there any field for castration (wether) or lactation status?** (Neither appears structured.)
4. **Could we obtain paddock geometries for non-beta MOB-qualifying farms**, to give a cattle arm
   real power? New Snowflake pull; needs his OK.
5. **What sheep age classes would he use**, given his own note that the cattle ones don't transfer?
6. **NEW — is `MONTHLY_FARM_EXPOSURE` meant to cover only IAM-study farms?** It reaches exactly 1
   of our 37 (§0.2), while `MONTHLY_FARM_DEATH_RATES_..._MOB` reaches all 37. If that is a
   materialisation gap rather than intent, it is worth his knowing.
7. **NEW — worth telling him**: his PLH convention of a strictly exclusive end date deletes deaths
   that terminate a stay (354/355 IAM deaths in our sample sit on the last stay's end date). If his
   IAM pipeline applies `end_date` exclusive to a death-day join anywhere, it may be losing the
   same records.

---

## 8. Artefacts

| What | Script | Output | Log |
|---|---|---|---|
| Deaths, cleaned + 3 move arms + event-level | `build_paddock_deaths.py` | `death_events_2026-09-07_SENSITIVE.parquet`, `deaths_per_paddock_2026-09-07_SENSITIVE.csv`, `.gpkg`, `deaths_summary_2026-09-07.json` | `output/data-scoping/build_paddock_deaths.log` |
| Farm × month panel | `build_farm_month_panel.py` | `farm_month_panel_SENSITIVE.parquet` | `build_farm_month_panel.log` |
| Paddock × month panel | `build_paddock_month_panel.py` | `paddock_month_panel_SENSITIVE.parquet` | `build_paddock_month_panel.log` |
| Hot-day gate | `explain_hotday_depletion.py` | `hotday_depletion_diagnosis_2026-09-09.json` | `explain_hotday_depletion.log` |
| Model machinery / power | `verify_model_machinery.py` | `model_machinery_check.json` | `verify_model_machinery.log` |

All derived outputs are under `/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb`, gitignored via
`*_SENSITIVE`. PBS scripts of the same names are in `pbs_scripts/`.

---

## 9. Machinery-check results — and the most consequential number of the day

`verify_model_machinery.py`, 200 within-farm permutations plus 100 thinned draws per effect size,
fitted **only** to permuted/thinned data. Panel used for the primary spec: 68,060 paddock-months,
1,810 paddocks, **30 farms with within-farm shade variation**, 36,040 sheep deaths, 470M animal-days.

**A — convergence: PASS.** 9.9 s per fit, 44 parameters, 68,060 observations. NB dispersion
α = **79.0** by method of moments, against 4.18 for Stage 1's cross-section — a panel of mostly
zero-death paddock-months is far more overdispersed than an all-time cross-section. *The real fit
must estimate α by maximum likelihood, not by moments*; the MoM value is used here only to hold
dispersion fixed across draws so the permutations are comparable.

**B — calibration: PASS, and no bootstrap needed.** Rejection rate under the true null
= **0.050** at 200 draws (nominal 0.05), converging cleanly (0.040 → 0.080 → 0.064 → 0.050). The
null RR distribution is centred at 1.01 with a 95% body of 0.74–1.27. Cluster-robust SEs at 30
farms are therefore *correctly sized* here, and the pre-specified fallback to a wild cluster
bootstrap is **not triggered**. The permutation distribution is retained as the reference for the
real estimate regardless.

**C — power: this is the finding, and it is bad news for the study as designed.**

| True RR (ample vs none) | Power at α = 0.05 | Median estimate |
|---|---|---|
| 0.7 | **0.82** | 0.699 |
| 0.8 | **0.38** | 0.817 |
| 0.9 | **0.14** | 0.891 |

The estimator is **unbiased** — the median recovered RR matches the truth at every effect size, so
there is no attenuation problem. The problem is variance.

**Why this matters, and what it corrects.** Design notes §10 and `STATS_LEARNING_GUIDE` §10 read the
all-cause design as "confound-limited, not power-limited", on an analytic figure of a detectable
RR ≈ 0.96 from 16,069 records under independence. Carrying the *real* overdispersion (α = 79) and
the *real* farm clustering (30 effective clusters), the simulation says the detectable RR is
≈ **0.7**, not 0.96. The guide's own warning that "three corrections all make it worse" turns out to
cost roughly a factor of ten in detectable effect size. **The all-cause paddock-month design is
power-limited too.**

**Consequences, fixed now rather than after the fit:**
1. **A null result in Block 2 is inconclusive, not evidence of no effect**, and must be reported
   with this power curve beside it. Realistic shelter effects of 0.8–0.9 would be missed 62–86% of
   the time. Writing "no shelter effect" off this design would be wrong.
2. The design can only *confirm* a large effect (RR ≤ 0.7) or *refute* one. That is still worth
   knowing — the literature's lamb-survival effects are large (17.5% mortality reduction for
   twin-born lambs) — but the lamb stratum is exactly the one we cannot interpret yet (§6).
3. It sharpens what the paper's contribution is: the **identification** question (Block 3) and the
   **measurement** corrections (§0, Block 1), not an effect size.
4. **Exposure coding was re-checked on power while still blind, and the pre-registered coding won**
   (§9.1). The three-class contrast is the only one correctly sized under the null and is unbiased
   for its estimand; the binary and continuous alternatives are conservative and stay as robustness
   axes. No change to §2.1.
5. **The real lever is more farms, not more statistics.** 30 effective clusters is the binding
   constraint. Question 4 to the DB owner (paddock geometries for non-beta MOB-qualifying farms) is
   therefore not a nice-to-have for the cattle arm — it is the only route to detecting a realistic
   effect in sheep either.

### 9.1 Exposure-coding power comparison — the pre-registered coding survives

| Coding | Null rejection (nominal 0.05) | Power @ RR 0.7 | @ 0.8 | @ 0.9 | Median estimate @ 0.7 | Verdict |
|---|---|---|---|---|---|---|
| **three-class, `ample` vs `none`** | **0.050** | **0.82** | **0.38** | 0.14 | **0.699 (unbiased)** | **PRIMARY, unchanged** |
| binary, `none` vs any | 0.033 (conservative) | 0.77 | 0.33 | 0.17 | 0.750 (attenuated) | secondary |
| continuous, log m²/head per SD | 0.025 (conservative) | 0.73 | 0.45 | 0.25 | see caveat | secondary; **not comparable** |

**Decision: the three-class coding stays primary.** It is the only one of the three that is
correctly sized under the null (the other two are conservative, and a conservative test buys its
calibration with power), it is unbiased for its own estimand, and it has the highest power at the
two effect sizes that matter most. The blind check therefore *confirmed* the pre-registered choice
instead of overturning it — which is the outcome worth having, since a coding chosen after seeing
the estimate would have been worthless.

*Why the binary coding attenuates*: `any` pools `limited` (which receives a milder injected effect,
by construction) with `ample` (the full effect), so its estimand genuinely is a smaller contrast.
That is a different question, not a defect — it stays as a robustness axis (B4 / R021).

**CAVEAT — the continuous row is not on the same scale and must not be read as a win.** Its injected
effect is defined per standard deviation of `log1p(m²/head)` (`rr ** (z/2 + 1)`), not as a
class contrast, so its implied per-SD truth is roughly √rr (0.837, 0.894, 0.949) rather than
0.7/0.8/0.9. Its recovered medians (0.924, 0.950, 0.973) are still attenuated against *those*
values, and its apparently higher power at RR 0.8–0.9 is an artefact of the differing scale.
Comparing continuous against class codings properly needs a common estimand and was not worth
another hour of compute to settle, because the continuous coding is already pre-registered as a
secondary axis either way (B4 / R020, `cover_pp10`, for continuity with Stage 1). Recorded here so
the number is not later mistaken for a like-for-like comparison.
