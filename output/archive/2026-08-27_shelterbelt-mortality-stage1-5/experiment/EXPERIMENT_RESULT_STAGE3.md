# Experiment Result, Stage 3 — Snowflake Re-pull: True Farms, Terrain, and the Date Question

> Follows `EXPERIMENT_RESULT_STAGE2.md`. Runs **R051–R060** plus a schema probe.
> Date: 2026-08-26. Database access from gadi confirmed working — no local session needed.

## Summary

Gadi reaches Snowflake fine (TLS to `pawhkoa-mp20061` in 67 ms). Four things came out of the
re-pull, and one of them corrects Stage 2.

1. **Stage 2's central claim was wrong and is now corrected.** `OBSERVATION_DATE` is *not* a
   data-entry date. `CREATION_DATE` — a column the original pull never requested — is, and the two
   differ in **100%** of records. `OBSERVATION_DATE` is the farmer's **discovery** date.
2. **But the correction does not rescue B6.** Restricting to promptly entered deaths, where the
   record was created within 2 days of discovery, makes the wrong-signed interaction **stronger**
   (OR 1.163, p = 9.7 × 10⁻¹³), not weaker. Entry lag is also uncorrelated with canopy cover
   (p = 0.83). The recording-artefact explanation offered in Stage 2 is therefore **not**
   supported either.
3. **Terrain is refuted as the mediator — the last named candidate.** Cover *is* much higher on
   steeper country (+14.1 pp per log-unit slope, p = 8.6 × 10⁻⁵), but mortality is *not*
   (slope RR 1.27, CI 0.60–2.70, p = 0.53), and adding six terrain variables moves the cover
   coefficient from 1.187 to 1.238 — no absorption.
4. **Stage 1's biggest assumption is retired at zero cost.** With true `FARM_ID` for every
   paddock, the headline is RR **1.1869** (CI 1.033–1.364) against the DBSCAN proxy's **1.1898** —
   a 0.25% difference. The property-cluster proxy was sound.

**Net position: four named confounders have now been tested and refuted** — infrastructure
proximity, land improvement, terrain, and recording delay. The positive canopy–mortality
association is robust to all of them, and there is still no evidence anywhere of a protective
shelter effect.

---

## The date question, settled (schema probe + R057–R060)

The probe found three date columns the original pull omitted:

| Field | Monday | Weekend share | What it is |
|---|---|---|---|
| `CREATION_DATE` | **46.7%** | 8.4% | data-entry date — bulk Monday entry |
| `OBSERVATION_DATE` | 18.3% | 14.0% | farmer's discovery date |
| `LATEST_EVENT_DATE` | 18.3% | 14.0% | duplicates `OBSERVATION_DATE` in 99.9% of rows |

`OBSERVATION_DATE` == `CREATION_DATE` in **0.0%** of records; `OBSERVATION_DATE` ==
`LATEST_EVENT_DATE` in 99.9%. **No true death/event timestamp exists anywhere in the schema.**
The best the data offers is a discovery date.

So Stage 2's R049 weekday finding stands as a measurement but its mechanism was misattributed:
14.0% weekend is not office habits, it is that stock get *checked* on working days.

### Does that bias explain the wrong-signed interaction? No.

| Run | Subset | strata | chill OR | `chill × cover` OR |
|---|---|---|---|---|
| R042 | all (Stage 2) | 7,033 | 1.034 (0.989–1.081) | 1.130 (1.090–1.172) |
| **R058** | **entry lag ≤ 2 days** | 4,617 | 1.037 (0.984–1.093) | **1.163 (1.116–1.212), p = 9.7e-13** |
| R059 | entry lag ≤ 7 days | 5,211 | 1.034 (0.984–1.088) | 1.139 (1.096–1.184) |
| R060 | backfilled, lag > 30 days | 1,183 | 1.104 (0.987–1.236) | 1.021 (0.910–1.145), p = 0.72 |

If discovery delay were manufacturing the interaction, the cleanest records should show the
weakest one. They show the strongest. The null in the backfilled subset is what attenuation from
retrospectively guessed dates would produce, and is the expected direction there.

**R057**: entry lag does not vary with canopy cover (β = −0.005 log-days per +10 pp, p = 0.83;
median lag ≈ 1 minute in both low- and high-cover paddocks — the app timestamps at the moment of
observation for attributed records).

---

## Terrain (R053–R056)

`PADDOCK_SOURCE.BETA_PADDOCK_TERRAIN` publishes zonal terrain for 9,279 beta paddocks
(99.97% coverage of the analysis sample): mean slope, steep fraction, relief, elevation, heat-load
index, convergence, and a 12-bin aspect histogram.

| Run | Test | Result |
|---|---|---|
| R053 | Is cover higher on rough country? | **Yes, strongly.** slope +14.05 pp per log-unit (p = 8.6e-5); relief −4.74 pp (p = 0.004) |
| R054 | Is mortality higher on rough country? | **No.** slope RR 1.273 (0.601–2.696, p = 0.53); relief RR 0.812 (p = 0.39) |
| R055 | Does terrain absorb the cover effect? | **No.** 1.187 → 1.215 (+slope) → 1.212 (+relief) → 1.238 (+all six) |
| R056 | Effect by slope stratum | flat 1.089 (p = 0.63) · **steep 1.281 (p = 0.00016)** |

Same shape as the distance result in Stage 2: terrain is a **moderator**, not a mediator. The
association appears on steep ground and in back paddocks, and is absent on flat ground and near
the operational core — but neither variable explains it away.

## True farm identity (R051–R052)

| Grouping | n | groups | RR per +10 pp cover | 95% CI | p |
|---|---|---|---|---|---|
| DBSCAN property cluster, 3 km (Stage 1) | 3,399 | 93 | 1.1898 | 1.040–1.361 | 0.011 |
| **True `FARM_ID`** | 3,381 | 61 | **1.1869** | 1.033–1.364 | 0.016 |

Agreement across all 6,792 paddocks (not just the 2,333 with deaths): homogeneity **0.953**,
completeness 0.913, ARI 0.760. The proxy was doing its job.

---

## Data-quality finding: `DEATH_RECORD_MOB` fans out ~2.1×

The view returns **1,029,275 rows for 484,256 distinct `RECORD_ID`s** — exact duplicates, same
observation and creation timestamps. Any `HEAD_COUNT` aggregation over raw view rows is inflated
about twofold.

- **Stage 1 and Stage 2 results are unaffected** — the attribution pipeline deduplicated upstream
  (10,717 attributed rows, 10,717 distinct `RECORD_ID`s, summing to the gpkg's 57,773 head).
- **`output/LIVESTOCK_DEATHS.md` needs a correction**: its "32,976 mob records (207,555 head)" is
  a raw view-row count and roughly double the true figure.

---

## Verdict

| Candidate explanation for the positive cover–mortality association | Status |
|---|---|
| Infrastructure proximity (Stage 2) | ❌ refuted |
| Land improvement / pasture quality (Stage 2) | ❌ refuted |
| Recording / discovery delay (Stage 2's own explanation) | ❌ refuted (R057–R060) |
| Within-paddock terrain (Stage 2's leading candidate) | ❌ refuted (R053–R055) |
| DBSCAN property-cluster proxy artefact | ❌ refuted (R051) |
| **Shelter effect (the original hypothesis)** | ❌ **no support at any stage** |

The association is real, robust, and **unexplained**. It concentrates in back paddocks and on
steep ground, but neither of those measures mediates it.

## Next Steps

1. **Test predation and lambing.** The one mechanism consistent with everything seen — positive,
   concentrated in remote and steep paddocks, stronger under cold/wet conditions, absent in
   cattle-only paddocks — is **predation of lambs**, since foxes and wild dogs use tree cover and
   lambs die in cold wet weather regardless of shelter. `LIVESTOCK_DEATHS.md` counted 1,181
   lambing records and 22 predation records in free text against a 71% blank cause field. Test
   whether the cover effect concentrates in lambing months and in paddocks running ewes.
2. **Finish the `PADDOCK_LOAD_HISTORIES` pull.** It failed here — the gadi login node killed the
   process while it also held 1 M death rows in memory. Re-run it alone, chunked
   (`cur.fetch_pandas_batches()`), or as a PBS job on `copyq`. It gives B6 a real at-risk panel
   instead of the union-of-death-spans reconstruction.
3. **`ANIMAL_LOAD_PER_PADDOCK_DAILY` is a better denominator than what Stage 1 used** — daily head
   per paddock *per species*, which would let exposure be species-specific rather than relying on
   the `MAIN_SPECIES` label that mislabels 1,397 mixed paddocks.
4. **`AW_PADDOCKS_CLIMATE` supersedes the BARRA extraction** — SILO daily rain/max/min temp
   already joined to paddock, no 4 km grid mismatch, no 12-minute extraction.
5. **Shelterbelt layers: still hold.** Five candidate explanations are dead and the effect is
   unexplained. Swapping in richer exposure layers would measure the same unexplained thing more
   precisely.
