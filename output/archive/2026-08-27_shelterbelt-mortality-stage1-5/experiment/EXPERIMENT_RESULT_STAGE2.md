# Experiment Result, Stage 2 — Confound Hunt and Cold-Stress Event Windows

> **CORRECTION (2026-08-26, after a Snowflake re-pull).** This report originally concluded that
> `OBSERVATION_DATE` is "substantially a data-entry date". **That is wrong.** The re-pull added
> `CREATION_DATE`, `LATEST_EVENT_DATE` and `LAST_MODIFIED_DATE`, which the original pull omitted.
> `OBSERVATION_DATE` differs from `CREATION_DATE` in **100%** of records: `CREATION_DATE` is the
> entry date (46.7% Mondays, 8.4% weekends — bulk entry), while `OBSERVATION_DATE` is the farmer's
> **discovery** date (18.3% Mondays, 14.0% weekends). `LATEST_EVENT_DATE` duplicates
> `OBSERVATION_DATE` in 99.9% of rows, so no separate event timestamp exists.
>
> The R049 weekday finding stands as a measurement — 14.0% weekend against 28.6% expected — but
> its **mechanism** was misattributed. It is not record creation; it is that stock are *checked*
> on working days. `OBSERVATION_DATE` is therefore a discovery date: closer to the death than an
> entry date would be, but still separated from it by an unknown, paddock-dependent delay.
> **B6 is not dead, as stated below — it is biased by discovery delay**, which is a narrower and
> more tractable problem. See `EXPERIMENT_RESULT_STAGE3.md` for the re-run.

> Follows `EXPERIMENT_RESULT.md` §7, which named these two next steps.
> Runs: **R035–R041b** (confound hunt), **R042–R048** (B6 cold-stress case-crossover),
> **R049–R050** (recording-artefact diagnostic). Date: 2026-08-26.

## Summary

Both next steps were executed. Neither rescues the shelter hypothesis, and the second one turned
up a data problem that matters more than either.

1. **The infrastructure-proximity story is wrong.** Canopy cover does not fall with distance from
   yards and laneways (p = 0.49), and adding distance changes the cover coefficient by less than
   1%. The land-quality story is also wrong: unimproved country *is* more treed (+3.4 pp,
   p = 0.0008), but pasture-improvement class absorbs nothing either.
2. **Distance is a powerful moderator even though it is not the mediator.** The entire positive
   association lives in paddocks far from the operational core (RR 1.50 unimproved / 1.35
   improved) and is absent next to it (RR 0.91 / 1.02). This holds inside every paddock-size
   tercile, and distance is essentially uncorrelated with paddock size (r = 0.095).
3. **B6 ran, and the shelter interaction comes out the wrong way.** 7,033 case-crossover strata,
   87,450 paddock-days, 1,791 paddocks. Cold stress does **not** predict which day a death is
   recorded (OR 1.034, CI 0.989–1.081), and the `chill × cover` interaction is **positive**
   (OR 1.130, p = 3.5 × 10⁻¹¹) — treed paddocks show a *stronger* cold-mortality response, not a
   blunted one. In sheep-only paddocks, where the shelterbelt literature is most confident, the
   interaction is flatly null (OR 0.974, p = 0.60).
4. **The reason is that `OBSERVATION_DATE` is a data-entry date, not a death date.** Only 14.3% of
   recorded deaths fall on a weekend against 28.5% of matched control days — a conditional-logit
   odds ratio of **0.44, p = 2.6 × 10⁻¹²⁰**. Weather has no weekday cycle. Recorded deaths run
   Mon 18.3%, Tue 18.8%, Wed 17.7%, Thu 16.3%, Fri 14.7%, Sat 5.0%, Sun 9.3%, and
   `OBSERVATION_DATE` equals `DISPOSAL_DATE` in 83% of records.

**Bottom line (as revised): B6's outcome is a discovery date, not a death date.** Any analysis
that needs a death located to a *day* inherits an unknown delay between death and discovery, and
that delay plausibly grows with canopy cover and remoteness — which is the leading explanation for
the wrong-signed interaction. See `EXPERIMENT_RESULT_STAGE3.md`.

---

## Step 2 — Confound hunt (R035–R041b)

### The named hypothesis is refuted

`EXPERIMENT_RESULT.md` §7 proposed that yards, laneways and homestead paddocks are both more
treed and where at-risk stock get moved. Distance was measured to the nearest non-grazing paddock
**on the same property** (550 infrastructure paddocks across 80 of 166 properties). Pasture classes: 1,810 unimproved, 1,397 improved, 778 unknown.

| Run | Test | Result |
|---|---|---|
| R035 | Is cover lower further from infrastructure? | **No.** +0.05 pp per e-fold, CI −0.09 to +0.19, p = 0.49 |
| R035b | Lower further from the property core? | Weakly. −0.54 pp per e-fold, p = 0.038 — real but tiny |
| R036 | Is mortality lower further from infrastructure? | RR 0.991 per e-fold, CI 0.897–1.095, p = 0.86 — **no** |
| R037 | Does distance absorb the cover effect? | **No.** 1.211 → 1.222 (+ infra dist) → 1.207 (+ core dist) → 1.216 (+ both) |

Both legs of the story fail. The mechanism named in the Stage 1 report is not what is happening.

### Land quality is not it either

| Run | Test | Result |
|---|---|---|
| R039 | Is unimproved country more treed? | **Yes.** +3.37 pp, CI 1.40–5.33, p = 0.0008 (median cover 2.70% vs 1.46%) |
| R040 | Does pasture class absorb the cover effect? | **No.** 1.249 → 1.246 → 1.275 |
| R041 | Effect within each pasture class | unimproved 1.230 (p = 0.010), improved 1.387 (p = 0.002) — present in **both** |

Pasture-improvement class was derived conservatively from farmer-entered `CROP_TYPE`: sown
species by name → improved, native/naturalised → unimproved, anything ambiguous → `unknown` and
excluded rather than guessed.

### What distance *does* do (R041b — Figure 5)

| Pasture | Position | n | RR per +10 pp cover | 95% CI | p |
|---|---|---|---|---|---|
| unimproved | near core | 513 | **0.909** | 0.649–1.274 | 0.58 |
| unimproved | far from core | 540 | **1.500** | 1.279–1.758 | 5.9 × 10⁻⁷ |
| improved | near core | 577 | **1.016** | 0.891–1.159 | 0.81 |
| improved | far from core | 453 | **1.354** | 1.160–1.581 | 0.0001 |

Formal interaction: `cover × far` p = 0.0007, ratio 1.39.

**In both pasture classes, cover carries no penalty near the operational core and a large one far
from it.** And it is not a paddock-size effect — within size terciles the same split holds
(small 0.94/1.17, mid 1.13/1.38, large 0.74/1.31 near/far), with correlation between log-distance
and log-area of only 0.095. Large paddocks near the core are the one cell trending *protective*
(RR 0.742, CI 0.538–1.024) — the closest thing to a shelter signal anywhere in this work, and far
too fragile to lean on as one cell of a six-cell grid.

---

## Step 1 — B6 cold-stress event windows (R042–R048)

### Design

BARRA-C2 daily `tasmin`, `sfcWind` and `pr` were extracted at 2,333 paddock centroids for
2021-01 → 2026-03 (4.47 M paddock-days, `/g/data/ob53/BARRA2`, no Snowflake needed) and combined
into the Nixon-Smith sheep chill index.

Occupancy spans proved too short for a within-span referent (median 9 days, deaths usually at the
span start), so a **time-stratified case-crossover** was used: each death record is a stratum, and
its control days are days the *same paddock* was known to be stocked in the *same calendar month
and year*, excluding ±3 days around the case and excluding any other death day at that paddock.

Because cover is constant within a paddock, its main effect is not identified — **only the
`chill × cover` interaction is**, which is exactly the point: paddock, season, year, terrain, land
quality, distance from the homestead, species and management all difference out.

### Results (Figure 6)

| Run | Specification | strata | chill OR per +1 SD | `chill × cover` OR per +10 pp |
|---|---|---|---|---|
| R042 | **Primary, 3-day chill** | 7,033 | 1.034 (0.989–1.081) | **1.130 (1.090–1.172), p = 3.5e-11** |
| R043 | Same-day chill | 7,033 | 0.986 (0.953–1.021) | 1.055 (1.025–1.084), p = 2.0e-4 |
| R045 | Sheep-only | 1,062 | 1.066 (0.977–1.163) | **0.974 (0.880–1.077), p = 0.60** |
| R046 | Cattle-only | 462 | 1.032 (0.866–1.228) | 1.104 (0.992–1.228), p = 0.070 |
| R047 | Cold season (May–Sep) | 3,970 | 1.037 (0.975–1.104) | 1.097 (1.036–1.161), p = 0.0014 |
| R048 | Multi-head events (≥5 head) | 1,147 | 0.959 (0.864–1.064) | 1.211 (1.149–1.276), p = 6.8e-13 |

Component decomposition (R044), all interactions with cover:
`tasmin × cover` **0.843** (p = 3.8e-12) · `rain × cover` **1.066** (p = 3.6e-9) ·
`wind × cover` 1.023 (p = 0.13). Colder and wetter days carry more recorded deaths in more
treed paddocks. Main effects: wind 1.052 (p = 0.003), temperature and rain both null.

**The shelter hypothesis predicts an interaction below 1. It is above 1 in every specification
except sheep-only, where it is null.**

### Why — the recording-date artefact (R049–R050, Figure 7)

Before attributing that to biology, the design was given a falsification test. Weather does not
know what day of the week it is, so if death *dates* were death dates, weekdays and weekends
should be equally represented among case days.

| Run | Test | Result |
|---|---|---|
| R049 | Is a death more likely to be recorded on a weekday? | **OR 0.442 for weekend, CI 0.413–0.473, p = 2.6 × 10⁻¹²⁰** |
| — | Raw shares | 14.3% of case days are weekends vs **28.5%** of control days |
| R050 | Does the weekday pattern itself vary with cover? | OR 0.954, p = 0.16 — no |

Supporting evidence: `OBSERVATION_DATE` == `DISPOSAL_DATE` in **8,940 of 10,717** records (83%),
and the timestamps are scattered through the day rather than at midnight — the signature of an
app-entry timestamp, not an observation.

~~So `D` is substantially *when the record was created*.~~ **Superseded — see the correction at
the top.** `D` is the farmer's *discovery* date. A death that happened Saturday is found Monday;
deaths in remote or timbered paddocks are found later still. That misalignment
attenuates any true weather signal toward null (which is what the chill main effect shows) and can
manufacture a wrong-signed interaction with anything that correlates with detection delay —
canopy cover being an obvious candidate. R050 says cover does not modify the *weekday* pattern
specifically, but that rules out only the crudest version of the mechanism, not delay generally.

---

## Verdict

| Claim | Verdict |
|---|---|
| Infrastructure proximity explains the Stage 1 association | ❌ **Refuted** (R035, R036, R037) |
| Land quality / pasture improvement explains it | ❌ **Refuted** (R039, R040, R041) |
| The association is concentrated far from the operational core | ✅ **Supported** (R041b, size-tercile check) |
| B6: tree cover blunts the mortality response to cold stress | ❌ **Not supported** — interaction is wrong-signed overall and null in sheep |
| B6 as designed is sound on this data pull | ❌ **No** — the outcome is partly a recording date (R049) |

Stage 1's headline stands unchanged and unrescued: this data does not show that trees reduce
livestock mortality, and the positive association it does show is still unexplained.

## Next Steps

1. **Re-pull the death records looking for a true event date.** This is now the highest-value
   action available and it is a schema question, not a modelling one. `DEATH_RECORD_MOB` was
   pulled with `OBSERVATION_DATE` and `DISPOSAL_DATE`, which are identical in 83% of rows —
   check whether the view or the underlying table carries a separate event/occurrence date, a
   record-created timestamp, or an `updated_at`. If a genuine death date exists, B6 re-runs
   unchanged and becomes interpretable. If it does not, **no daily event-timing analysis on
   AgriWebb mortality is sound**, and that is itself worth writing down.
2. **Coarsen the outcome as a fallback.** If no true date exists, aggregate to weekly or monthly
   paddock counts, which absorbs entry delay of a few days. Power drops but the design survives.
3. **Chase the remaining confound with terrain, not more attributes.** Two named hypotheses are
   dead and the effect is sharply localised to back paddocks. The leading survivor is
   within-paddock terrain — trees marking gullies, ridges and rough country where stock are
   cast, bogged or lost. That needs a DEM: the NSW 5 m DEMs at `/scratch/xe2/cb8590/NSW_5m_DEMs`
   cover part of the cohort, or a national product would cover all of it. Slope, ruggedness and
   gully density per paddock are the covariates to test.
4. **Still hold off on the shelterbelt layers.** The extractor is ready and swapping them in is a
   one-line change, but until the confound is identified they would measure the same thing more
   precisely.
