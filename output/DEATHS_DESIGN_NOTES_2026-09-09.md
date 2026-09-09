# Colleague's IAM mortality pipeline + chat notes: what they change in the shelter × deaths design

**Date**: 2026-09-09
**Inputs read in full**: `data/iam_mortality_pipeline_overview.html` (his 7-view notebook explainer),
`data/iam_mortality_study.md` (168 KB methods spec incl. Appendix C, the R model — the first copy
saved was 0 bytes; re-saved copy read), the user's chat notes (reproduced in Section 4), plus
`output/DEATH_DATA_QUALITY_AUDIT.md`, `output/IDEA_REPORT_LIVESTOCK_DEATHS.md`, the archived
Stage 1–5 results, and the 52 SUSTAINABILITY objects already pulled on 2026-09-07.
**New numbers in this document** come from three exploration scripts run today on data already on
disk (no Snowflake session): `src/agriwebb/explore_baseline_rates_and_thi.py`,
`explore_deaths_on_hot_days.py`, `explore_shade_categories.py`; logs in
`output/data-scoping/explore_*.log`. Each ran in ~1 min on the login node.

---

## 1. Short answer

Yes, it helps — but as a **template and a covariate source**, not as a design for our question.

- His pipeline answers a different question: does stocking density / energy load / feed
  availability predict mortality of **individually-tracked (IAM) cattle**, at farm × month ×
  cohort grain, on 259 farms, 2023–2025. There is **no shelter or tree variable anywhere** in it,
  and it deliberately does **not** work at paddock level for the outcome (his paddock-level rate
  views exist only for region 3030, which contains 1 beta farm).
- Population overlap with us is small on the outcome side: 13 of our 114 beta farms are in his IAM
  study; our deaths are ~99% mob-recorded and, on the 37 beta farms in his **MOB** qualifying list,
  **96% sheep by head** (Section 5). His cohort is cattle; his own spec says a sheep-centric
  version needs new age classes, a breed grouping and a wether field that doesn't exist.
- What transfers directly: (i) his data-cleaning conventions — one of them is the fix for a
  problem we diagnosed but never fixed; (ii) the model form (negative-binomial GLMM with an
  animal-day offset, farm and region random intercepts, Fourier seasonality) as the thing our
  design should be comparable to; (iii) his cattle age classes; (iv) ready-made covariates we did
  not have — farm-level daily THI covering 110/114 beta farms back to 2016, farm-month density
  and energy load, paddock-month biomass with imputation, water-point metrics; (v) his own
  recipe (and list of blockers) for building the MOB- and sheep-centric equivalents we would
  actually need.

The chat notes matter more than the notebook for our design. Two of them, followed literally
("baseline first", "look at heatwave days"), produced a result that changed the plan. **Corrected
later the same day** (Section 6 header, and `PREREGISTRATION_SHELTER_MORTALITY.md` §5.1): the
apparent depletion was mostly a farm-day rather than animal-day denominator plus between-farm-month
composition. The standing finding is **no detectable heat–mortality relationship in either
direction**, and the heatwave × shelter design is excluded on power, not on a negative main effect.

---

## 2. What his pipeline is

| | |
|---|---|
| Question | Density, MJ load and feed availability as predictors of IAM cattle mortality |
| Grain | (farm, calendar_month, age_class, sex, major_category); 90,216 cohort-months |
| Population | 259 farms (`IAM_MORTALITY_STUDY_QUALIFYING_FARMS`), 2023-01-01 → 2025-12-31 |
| Outcome source | `MONTHLY_FARM_DEATH_RATES_MORTALITY_STUDY` (death_count, total_animal_days) |
| Model (Appendix C) | `death_count ~ age_class + sex + major_category + overall_region + year + fourier(2 harmonics) + (1|region) + (1|farm) + offset(log(animal_days)) + cohort_density_all_grazing + log(green/mj_load+1) + log(dry/mj_load+1) + farm_density_per_ha`, `glmmTMB`, `nbinom2` |
| Status | Density/MJ predictors ready to model; biomass predictors blocked on an upstream CIBO non-additivity bug (green + dry ≠ total on some rows) |
| Views | 1 envelope (10,706 paddocks), 2 farm density monthly, 2B farm MJ density, 3 paddock-day density (11.7M rows), 4 cohort segments (8.5M), 5 cohort density monthly, 6 paddock biomass monthly (386k), 7 cohort biomass monthly. All already local from the 2026-09-07 pull. |

Design decisions worth copying because they are reasoned and reconciled:
- **PLH cleaning** (`PADDOCK_LOAD_HISTORIES`): `SELECT DISTINCT` on the full key; cast to DATE;
  coalesce null `end_date` with `start_date + day_count`; **trim each stay's `end_date` to the
  next stay's `start_date` for the same `livestock_id`**; drop zero-duration; `end_date`
  exclusive. **Adopted 2026-09-09, with two measured corrections** (see
  `PREREGISTRATION_SHELTER_MORTALITY.md` §0.1): (i) the trim is a **no-op** on our pull — 0 of
  2.68M rows overlap; the "84.8% overlapping rows" of `LIVESTOCK_DEATHS_ATTRIBUTION.md` was an
  *inclusive-end membership test* on a clean chain of half-open intervals, not overlapping data;
  (ii) a **strictly exclusive end is wrong for a death-day join** — a stay's end date is when the
  animal left, and for an animal that left by dying that is the death date (354/355 IAM deaths sit
  there; IAM attribution collapses 89% → 10%). The rule adopted instead: the end day belongs to the
  stay unless a following stay starts on it. Same coverage as before, 0% ambiguity instead of
  19–23%. Worth telling him: if his IAM pipeline applies exclusive-end anywhere near a death-day
  join, it may be losing the same records.
- `landsize_ha` not `arablelandsize_ha`; zero-area paddocks kept for exposure, excluded from
  density; `birth_date::DATE` (a real bug he hit); confinement states (yard/pen/feedlot/laneway)
  split from grazing everywhere; sheep count as 1 head for crowding terms, but as their MJ for
  feed terms; a cohort's own animals count toward the density it experiences.
- Sparse cohort-months (`TOTAL_ANIMAL_DAYS < 30`) dropped in R; NULLs preserved, not imputed.

What it does not give us: any paddock-level death numerator we can use (his study settled at
farm-month, which is itself a judgement about what the paddock data can bear), any exposure to
trees/shade, or a death-record cleaning rule beyond `FLAGGED_FATE_DETAILS` (already integrated,
`build_paddock_deaths.py::flag_text`).

---

## 3. What to take from it, concretely

| Take | Where | Use |
|---|---|---|
| Overlap-trim + exclusive-end animal-day arithmetic | spec §Conventions | **DONE 2026-09-09** in `build_paddock_deaths.py` (+ `--span-rule legacy` for comparison) and `build_paddock_month_panel.py`, with the two corrections in §2 above. Day-level attribution ambiguity: 19–23% → 0% |
| Model form | spec Appendix C | Our farm-month sheep model should be the same family so results are comparable (see `STATS_LEARNING_GUIDE.md`) |
| Age classes 0–6 / 6–12 / 12–24 / >24 months | spec View 4 | Adopt for cattle. For sheep his own text says revise; `MONTHLY_FARM_DEATH_RATES_MORTALITY_STUDY_MOB` already carries these classes for our farms (Section 5 shows why they mislead for lambs) |
| `AW_ACTIVE_FARMS_THI` daily | local CSV, 16.4M rows | Covers **110/114 beta farms, all 37 qualifying**, 2016-07-01 → 2026-09-05. Farm-level. Use the raw THI, not his severity labels (Section 6) |
| `AW_ACTIVE_FARMS_THI_SEVERITY` | local | Cattle-breed-specific (Bos taurus / Bos indicus / Dairy thresholds), only **25 beta farms**, no sheep thresholds. Not usable for our sheep-dominated deaths |
| Farm-month density / MJ (Views 2, 2B, 5) | local | IAM farms only → 13 of ours. For our 37 MOB farms, rebuild from `PADDOCK_LOAD_HISTORIES` using his SQL as the recipe |
| Paddock-month biomass w/ imputation (View 6) | local, 386k rows | Envelope is IAM-cattle paddocks (527 of ours). Recipe transfers; the CIBO non-additivity caveat travels with it |
| `MONTHLY_FARM_DEATH_RATES_MORTALITY_STUDY_MOB` | local | **Already the MOB/sheep farm-month outcome table for our 37 farms** — Section 5 is computed from it |
| ~~`MONTHLY_FARM_EXPOSURE`~~ | local | **CORRECTED 2026-09-09: covers exactly 1 of our 37 qualifying farms.** Not usable here; take farm-month exposure from the death-rates view's own `TOTAL_ANIMAL_DAYS`. (The two views also disagree on case: `sheep` vs `Sheep`.) |
| Water metrics | local, 59 farms / 1,019 paddocks | Beta overlap not yet checked; a plausible confounder class we never had |
| MOB-/sheep-centric recipe | notebook last two sections | Blockers he lists: mob-level `birth_date` (fuzzy age), 68% sheep sex known, **no castration (wether) field**, mob split/merge, one large mob dominating a cohort |

---

## 4. The chat notes, one by one

Format: what we already have → what is new → recommendation.

**4.1 "Use a week threshold for sick animals moving paddocks before dying, not a single day."**
Already measured (`DEATH_DATA_QUALITY_AUDIT.md`, Warning #3; `test_premortem_moves.py`):

| Days since mob arrived | Share of death head | Enrichment vs occupancy-days |
|---|---|---|
| same day | 20.6% | **3.52×** |
| ≤1 | 25.3% | **2.19×** |
| ≤3 | 29.0% | 1.44× |
| ≤7 | 33.3% | 1.08× |
| ≤14 | 40.5% | 0.96× |

The excess is on the arrival day and the day after; by day 3–7 it is at baseline. A 7-day rule
drops a third of all head for almost no additional cleaning over a 1-day rule. His own 7-day
threshold is not a drop — it *reassigns* deaths from one hard-coded dead-pit paddock back to the
previous paddock (`..._DEADPIT_REASSIGN` DDL). Also: post-arrival deaths do **not** land in
special-purpose paddocks more than baseline (2.9% vs 3.4%), so "sick animal moved to die" is not
what drives the spike; mustering deaths and count-day discovery fit better.
→ **Pre-register three arms**: primary = drop/censor deaths ≤1 day after arrival (we currently do
same-day only: `excl_same_day_move`); sensitivity = ≤7 days; third arm = *reassign* ≤7-day deaths
to the origin paddock using `PADDOCK_DURATION`'s source/destination columns, as he does. Report all
three; the estimate should not depend on the choice.

**4.2 "His heat-stress views; heatwave days sheltered vs unsheltered; also drought, or both."**
New, and it is the biggest result today — Section 6. Short version: THI covers our farms, but
recorded deaths are *depleted* on hot days (0.75× at THI ≥ 79, 0.35× on 3-day heatwaves), not
shifted to following days, so there is no farm-level heat main effect to interact shelter with.
Drought: we already have farm-monthly SPEI for 94/110 properties (own construction, short
calibration caveat in `EXPERIMENT_PLAN.md`), and his View 6/7 give a direct feed-availability
measure. Drought is slow-moving → a farm-month rate model with a drought × shelter interaction,
not a case-crossover — and the interaction-term lesson (`agriwebb-fe-interaction-lesson`) applies
in full.

**4.3 "Fuzzy-match 'death' in paddock names and drop those paddocks."**
Already done, and broader than "death". `build_paddock_deaths.py` classifies paddock titles into
`death_disposal` / `sick_hospital` / `lost_stray` → `excl_bookkeeping`, plus his non-grazing
`pasture_state_group` → `excl_nongrazing`. Audit counts: death/dead/pit/boneyard = 15 paddocks,
499 head (0.6%); sick/hospital = 12 paddocks, 74 head; **lost/stray/holding = 94 paddocks,
7,023 head (8.0%)** — the class that matters, and one "death" alone would miss ("Missing/Returned
Stock", "1 Missing", "zzz Lost sheep"). Excluding all of them moves the cover RR from 1.222 to
1.204 — it is not the confound. → Nothing new to build; mention in the write-up that the rule is
name-based *and* state-based, since the worst offenders are labelled `Grazing`.

**4.4 "Age brackets 0–6, 6–12, 12–24 months."**
His classes are in `MONTHLY_FARM_DEATH_RATES_MORTALITY_STUDY_MOB` for our farms already. Baseline
by class (Section 5) shows sheep 0–6 months at **3.6%/yr, the lowest class** — biologically
implausible (lamb mortality birth-to-marking is normally the highest of any class, often 10–30%).
The likely reason: lambs enter the exposure only when recorded (marking), so pre-marking deaths
are never death records. This matters for us specifically because **lamb survival at lambing is the
best-documented shelter benefit in the literature** and is probably invisible in this data.
→ Adopt his classes for cattle; for sheep, ask him how lambs enter exposure and define classes
around marking/weaning (lamb, weaner, hogget, adult). Treat the 0–6-month sheep class as
uninterpretable for shelter until that is answered.

**4.5 "Filter to animals with a detailed free-text field; assume no text = bad data."**
Already measured: **67.6% of head has blank `FATE_DETAILS`** (audit). Applying this filter drops
two-thirds of the outcome, and text-writing is a *farm* habit, so the filter is a farm selector in
disguise. → Use as a **quality stratum / sensitivity arm**, not a primary filter: estimate on
text-bearing records alone and check the estimate is unchanged. Where he has a
`FLAGGED_FATE_DETAILS` label, defer to it (already implemented).

**4.6 "Some farms move stock every 2–4 weeks, others never."**
Implications: (a) the ≤N-day rule in 4.1 bites hard on rotational farms and not at all on
set-stocked ones — on a 14-day rotation a 7-day rule removes half the occupancy time; (b) in
case-crossover designs the control-day pool depends on it (archive: median span 9 days, deaths at
span start); (c) it is a management-style covariate. → Compute mean stay length per farm from
`PADDOCK_LOAD_HISTORIES` (cheap), pre-register a rotational-vs-set-stocked split as an effect-
modification check, and report the 4.1 arms within each.

**4.7 "Separate sheep and cattle; split cattle by breed / age / sex / neutered / lactating; sheep
merino vs non-merino."**
Section 5: on our 37 qualifying farms 2023–25, **sheep 39,326 deaths vs cattle 1,608** (~540 cattle
deaths per year across 35 farms). A paddock-level shelter analysis on cattle alone is underpowered
in our cohort; his cattle cohort is national but we only have paddock geometries for our 9,283
beta paddocks. Neutered and lactating status are **not structured fields** (his spec: sex does not
capture castration; nothing records lactation) — only inferable from mob names, which is fuzzy.
→ Primary analysis = sheep, all classes. Cattle = pre-registered secondary, expected underpowered
unless the cohort is widened (question for him, Section 8). Breed/sex/age splits as pre-registered
secondaries with a multiplicity correction or a hierarchical model (guide §11). Merino vs non-merino
is a clean split: Merino carries 66% of sheep deaths on our farms.

**4.8 "Check the tree-cover correlation is consistent across regions, not only nationally."**
Our 37 farms: NSW 21, Vic 7, Tas 4, Qld 3, SA 2 (34 southern / 3 northern Australia). Stage 1
already ran leave-one-property-out (0 sign flips, RR 1.09–1.22) and spatial block CV (RR 1.15–1.22)
on the cross-section — the wrong-signed association was regionally consistent. → Repeat for any
new design: fit within NSW and within Vic separately, forest plot by state, and use his
`OVERALL_REGION`/`GEO_STATE` columns (now available) rather than our own clustering.

**4.9 "Look at the baseline mortality rate first."** Done — Section 5.

**4.10 "I need to understand the statistics — model, sample size — with tasks."**
→ `output/STATS_LEARNING_GUIDE.md`, written alongside this file.

**4.11 "Shade as binary/categorical, not percent cover; may need enough trees per head."**
Agree with the reasoning, with two cautions. Section 7 shows how the split falls in our data: 35%
of paddocks have ≤0.5% canopy (a natural "no shade" class); on a crude per-head basis 23% have
<1 m² canopy per head and 39% have >100 m². Cautions: (i) Stage 1 tested "every canopy threshold"
and the dose-response was monotone *upward* — coding cover as a category does not by itself fix a
confound the negative control already exposed; (ii) canopy area ≠ usable shade (shadow falls south
of the tree at our latitudes — the shadow pilot; fences and water location decide where stock
stand). What *is* new and worth pre-registering is the **sufficiency** definition: shade area
relative to the animals present, in classes, tested again against the confined-paddock negative
control.

---

## 5. Baseline first: mortality on our 37 MOB-qualifying beta farms

Source: his `MONTHLY_FARM_DEATH_RATES_MORTALITY_STUDY_MOB`, 2023-01 → 2025-12, joined on
`beta_records.ENCRYPTED_FARM_ID` (upper-cased) = his `FARM_ID`. 22,829 farm-month-cohort rows.
Annual % = deaths / (animal-days / 365.25) × 100.

| Species | Deaths | Head-years | Annual mortality | Deaths / 1,000 animal-days | Farms |
|---|---|---|---|---|---|
| Sheep | 39,326 | 725,571 | **5.4%** | 0.148 | 32 |
| Cattle | 1,608 | 102,663 | **1.6%** | 0.043 | 35 |

By age class (his boundaries):

| Species | Age class | Deaths | Head-years | Annual % |
|---|---|---|---|---|
| Sheep | >24 months | 22,543 | 371,152 | 6.1 |
| Sheep | 6–12 months | 6,376 | 104,313 | 6.1 |
| Sheep | 12–24 months | 5,569 | 116,520 | 4.8 |
| Sheep | 0–6 months | 4,838 | 133,585 | **3.6** (see 4.4) |
| Cattle | >24 months | 956 | 55,036 | 1.7 |
| Cattle | 0–6 months | 162 | 9,774 | 1.7 |
| Cattle | 12–24 months | 303 | 23,110 | 1.3 |
| Cattle | 6–12 months | 187 | 14,744 | 1.3 |

By sex and breed (sheep): Male 7.8% (108,631 head-years), Female 5.3% (466,884), Unspecified 4.2%
(150,056). Merino 6.1% (22 farms, 427,983 head-years), 1st Cross 5.4%, Maternal composite 4.1%,
2nd Cross 3.4%, Composite 2.9%. Cattle Angus 1.6% (33 farms). Sheep in northern Australia: 1 farm,
379 head-years — ignore.

**Between-farm heterogeneity is the dominant feature.** Per-farm annual mortality (farms with
>50 head-years):

| | 10th pct | 25th | median | 75th | 90th | max |
|---|---|---|---|---|---|---|
| Sheep (32 farms) | 0.6% | 3.2% | 4.6% | 6.2% | 11.1% | 18.9% |
| Cattle (32 farms) | 0.5% | 1.0% | 1.5% | 2.1% | 4.1% | 6.4% |

A 20-fold spread across farms against a plausible shelter effect of RR 0.8–0.9. Any design must
compare *within* farm, and the effective sample size is closer to the number of farms (37) than to
the number of animal-days (300 million). The guide's §5 and §10 are about exactly this.

**Seasonality** (deaths per 1,000 animal-days): sheep peak in **June (0.33, ~2× the annual
mean)**, secondary October (0.21), trough March (0.09) — winter/lambing, consistent with the
archive's Stage 4/5 thread. Cattle peak in **December (0.12, ~3× a typical month of 0.03–0.05)** on
small counts; before reading that as heat, check whether it is end-of-year bulk records (81% of IAM
animal-rows came from 45 bulk entries, per the audit).

---

## 6. Heat-stress days: recorded deaths are *depleted*, not enriched

> **SUPERSEDED, same day, by `src/agriwebb/explain_hotday_depletion.py`** — see
> `output/PREREGISTRATION_SHELTER_MORTALITY.md` §5.1. The depletion below is largely an artefact of
> this section's own denominator. Farms genuinely destock over summer (summer mean 6,578 head on
> THI >= 79 days vs 9,302 otherwise), so counting farm-DAYS instead of animal-DAYS understates the
> exposure on hot days. With an animal-day denominator the summer THI >= 79 enrichment is 1.09, not
> 0.80; and **within farm-month, conditioning on the days each farm was stocked, O/E = 1.01**. The
> reporting-behaviour explanation is refuted outright: mob movements are *enriched* 1.5x on hot
> summer days, so it is not that nobody works stock in the heat. Read the tables below as the
> uncorrected version. The correct statement is **no detectable heat-mortality relationship in
> either direction**, and the design conclusion (no heatwave x shelter interaction) is unchanged but
> now rests on power, not on a negative main effect.


Method (`explore_deaths_on_hot_days.py`): pair-deduplicated `DEATH_RECORD_MOB` for beta farms
(16,551 records, 105,382 head; 97% match a THI farm-day), joined to his farm-level daily THI.
Compares the share of death *head* (and records) falling on hot days with the share of farm-days
that are hot, restricted to farm-months with ≥1 recorded death so farms/months with no reporting
don't dilute the denominator. Farm-level THI, no animal-day denominator (assumes stocking within a
farm-month doesn't track THI), **not species-split** (96% sheep by head on qualifying farms).

Summer only (Dec–Feb; 3,179 records, 25,874 head, 16,122 farm-days):

| Condition | Death records | Death head | % of death head | % of farm-days | Enrichment |
|---|---|---|---|---|---|
| THI ≥ 68 (any stress) | 2,448 | 19,614 | 75.8 | 79.6 | 0.95 |
| THI ≥ 72 (his "mild") | 1,771 | 13,358 | 51.6 | 59.0 | 0.88 |
| THI ≥ 79 (his "moderate–severe") | 489 | 3,817 | 14.8 | 18.4 | **0.80** |
| THI ≥ 86 (his "significant, all breeds") | 12 | 40 | 0.2 | 0.6 | 0.28 |
| Tmax ≥ 35 °C | 184 | 1,198 | 4.6 | 8.7 | **0.53** |
| 3-day heatwave, THI ≥ 79 on each day | 206 | 811 | 3.1 | 8.9 | **0.35** |

Death head per 1,000 farm-days by summer THI band falls monotonically: <68: 1,899 · 68–72: 1,887 ·
72–79: 1,458 · 79–86: 1,314 · ≥86: 444 (only 90 farm-days). The all-year table shows the same
pattern (THI ≥ 79: 0.75; heatwave: 0.35) and frost days are neutral (Tmin ≤ 0 °C: 0.97). The
pattern holds on record counts as well as head, so it is not one bulk record.

**Is it discovery delay?** If nobody musters at 40 °C, deaths would surface on the next cooler
days. They don't, cleanly: summer enrichment on the day after a THI ≥ 79 day is 0.81, two days
after 0.49, three days after 0.61; "hot in the previous 3 days but not today" is 0.94; "hot today
or in the previous 3 days" is 0.87. A short shift would show >1 somewhere here. Longer delays
(weeks) can't be tested this way and remain possible.

**What this means for the design**
1. The colleague's suggestion, followed as stated, produces a farm-level *negative* heat–death
   relationship in recorded deaths. Before any shelter × heat interaction is fit, this needs an
   explanation: species (sheep are less heat-sensitive than cattle and are shorn in spring;
   split the enrichment by species via the mob → `CHARACTERISTICS_MOB` join); reporting behaviour
   (farmers record deaths in batches on cooler working days — testable against weekday pattern
   and `CREATION_DATE` if ever pulled); genuinely low heat mortality in southern sheep.
2. **Ask him directly**: does his cattle GLMM show a THI main effect? Adding `MAX_TEMP_THI` (farm-
   month mean or count of days ≥ 79) to his model is a one-line change on his side and would tell
   us whether the absence is sheep-specific or a property of the recording system.
3. Sample size for a heatwave × shelter interaction is set by deaths *on hot days*: 556 records /
   4,202 head at THI ≥ 79 all-year, 243 records / 943 head on 3-day heatwaves — and 31% of the
   THI ≥ 79 head sits on just 2 farms. Splitting ~243 records into shade / no-shade halves gives a
   smallest detectable rate ratio of roughly 0.70 even under independence (guide §10). Realistic
   shelter effects (0.8–0.9) are out of reach for the heatwave-day design in this cohort. The
   all-cause farm-month design has ~39,000 sheep deaths and is confound-limited, not power-limited.
4. B6 (cold × cover case-crossover) had the same structure — null main effect, robust wrong-signed
   interaction, discovery-date outcome — and is this project's canonical failure. A heat version
   with no main effect starts from the same place.

---

## 7. Shade as a category: how it splits our paddocks

`explore_shade_categories.py`: 8,931 beta paddocks with a canopy extraction
(`paddock_directional_shelter.parquet`, `pct_canopy` from GCH v2 1 m CHM), joined to
`paddocks.gpkg` for area (EPSG:3577) and to `PADDOCK_LOAD_HISTORIES` for a crude stocking figure
(head-days / span-days over the whole history, 6,684 paddocks).

| Canopy % of paddock | ≤0.5 | 0.5–2 | 2–5 | 5–10 | 10–20 | >20 |
|---|---|---|---|---|---|---|
| Share of paddocks | 34.7% | 16.6% | 14.6% | 12.0% | 10.0% | 12.1% |

| Canopy area (ha) | ≤0.05 | 0.05–0.25 | 0.25–1 | 1–5 | 5–20 | >20 |
|---|---|---|---|---|---|---|
| Share of paddocks | 40.0% | 18.9% | 18.1% | 15.3% | 4.9% | 2.8% |

| Canopy m² per head (mean head over span; median stocking 37 head, IQR 11–101) | <1 | 1–5 | 5–20 | 20–100 | >100 |
|---|---|---|---|---|---|
| Share of paddocks | 23.0% | 7.2% | 12.0% | 19.2% | 38.7% |

So a three-class exposure has plenty of support in every class. The thresholds should come from
the literature on shade requirements (commonly quoted in the low single-digit m² per head for
cattle; sheep lower — **verify before using**, guide task 1c), not from these quantiles. The per-
head figure here is crude (time-averaged, not concurrent head; canopy ≠ shadow ≠ accessible shade)
and is only meant to show the split is feasible.

---

## 8. Recommended pre-registration choices and next steps

1. **Outcome table**: farm × month × species × age × sex × breed from
   `MONTHLY_FARM_DEATH_RATES_MORTALITY_STUDY_MOB` for the 37 qualifying farms (exists, local), for
   the farm-level model; paddock × month from `build_paddock_deaths.py` after adopting his overlap-
   trim rule, for the within-farm shelter contrast. Primary species: sheep.
2. **Exposure**: three-class shade sufficiency (none / limited / ample, m² canopy per head at
   observed stocking, thresholds from literature), with `pct_canopy` continuous as secondary;
   directional (shadow-free sector) fraction as a robustness axis.
3. **Model**: NB rate model with `offset(log(animal_days))`, farm fixed effects for the shelter
   contrast (plus his random-effects form for comparability), year + Fourier seasonality, cluster-
   robust SEs at farm, state-wise refits. Confined-paddock negative control mandatory.
4. **Pre-death move rule**: ≤1 day drop (primary), ≤7 day drop, ≤7 day reassign-to-origin.
5. **Heat**: do **not** design a heatwave × shelter interaction until the Section 6 depletion is
   explained. Drought × shelter as a farm-month interaction only with the named time-varying
   confounders (terrain × drought, pasture type × drought, stocking response) pre-specified.
6. **Strata**: sheep primary; Merino vs non-Merino, sex, age class, cattle as secondaries with a
   Holm correction or hierarchical shrinkage; report rotational vs set-stocked farms.
7. Then run `experiment-design` with these fixed — not before.

**Questions for him** (each changes the design):
- Does his cattle GLMM show any THI / heat main effect? (Section 6)
- How do lambs enter `PADDOCK_LOAD_HISTORIES` exposure — at birth, marking, or first record? (4.4)
- Is there any field anywhere for castration (wether) or lactation status? (4.7)
- Could we obtain paddock geometries for non-beta MOB-qualifying farms, to give a cattle arm real
  power? (4.7) — this would be a new Snowflake pull and needs his OK.
- What sheep age classes would he use, given his own note that the cattle ones don't transfer?
- Is `MONTHLY_FARM_DEATH_RATES_MORTALITY_STUDY_MOB` built with the same overlap-trim rule as the
  IAM view? (Section 2 — it is described as "the production mortality exposure view", so likely yes.)
