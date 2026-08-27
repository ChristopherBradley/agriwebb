# Experiment Result, Stage 4 — Predation/Lambing, Real At-Risk Panel, SILO Weather

> Follows `EXPERIMENT_RESULT_STAGE3.md`, executing its four next steps. Runs **R061–R077** plus
> a self-contained verification pass. Date: 2026-08-26.

## Summary

All four Stage 3 next steps were executed. One produced a genuine, appropriately-caveated new
finding; one confirmed and sharpened an existing result; one turned out to be a false lead that
was caught and refuted before being reported as real.

1. **Predation/lambing (step 1), refined with true exposure**: a real finding. Once mortality is
   measured against species-specific monthly exposure instead of an annual approximation, canopy
   cover shows a **significant protective association during lambing season** (RR 0.815,
   CI 0.692–0.958, p = 0.013) — the classic shelterbelt story, in the one place it was always
   expected to show up. Caveat: the formal season interaction is not itself significant
   (p = 0.70), and coverage is partial (43% of the analysis sample).
2. **Real at-risk panel (steps 2–3)**: B6's original at-risk pool massively undercounted exposure
   (median 21 vs 882 real days). Rebuilding on the real pool **confirms, not reverses**, B6's
   wrong-signed cold-stress interaction (OR 1.096, p = 9.4×10⁻⁹, tighter than before).
3. **SILO weather (step 4)**: a promising-looking reversal that **did not survive verification**.
   On the exact same stratified subset, BARRA chill is already null — SILO didn't correct a
   positive effect, it happened to select a different, smaller, already-null group of paddocks.
   Reported here specifically because it looked real before the check.

**Net effect on the standing conclusion: unchanged.** The positive canopy–mortality association
from Stage 1 remains real, robust, and unexplained by six now-refuted candidates. The one addition
is a genuine, separate finding: shelter looks protective specifically in lambing season, when
measured correctly — worth pursuing on its own, not as an explanation for the main effect.

---

## Step 1: predation/lambing, refined (R061–R070)

The initial pass (R061–R066, using `animal_days` split evenly across two unequal-length "seasons"
as an approximation) found the *opposite* of the predation hypothesis: the cover effect was
**weaker**, not stronger, in lambing season (interaction ratio 0.867, p = 0.008), and refuted
predation as an explanation for Stage 1's headline.

That approximation assumes flat stocking across the year, which is wrong for ewe paddocks
specifically. `ANIMAL_LOAD_PER_PADDOCK_DAILY` (pulled this stage) gives real daily, **species-
specific** head counts, closing that gap:

| | Approximate exposure (R061) | True monthly exposure (R069) |
|---|---|---|
| Lambing season (Jul–Nov) | RR 1.071, CI 0.945–1.214, p = 0.28 (null) | **RR 0.815, CI 0.692–0.958, p = 0.013** |
| Other months | RR 1.262, CI 1.083–1.471, p = 0.003 | RR 1.077, CI 0.814–1.425, p = 0.60 (null) |

This was checked against a selection-effect explanation directly: restricting the *approximate*-
exposure model to the exact same 1,620 paddocks that have true monthly data gives RR 0.934,
p = 0.22 — still null. The shift to significant protection comes specifically from correcting the
exposure measurement, not from which paddocks happen to have coverage.

**Caveats, stated plainly**: `true_monthly_exposure_coverage` is 53% of the analysis sample
(1,722 of 3,985 paddocks) — `ANIMAL_LOAD_PER_PADDOCK_DAILY` does not cover every paddock. And the
formal lambing-vs-other-season interaction, fit on the matched subset with both season outcomes
present, is **not significant** (ratio 0.934, p = 0.70, n = 3,081). So: a real, precisely measured
protective effect *within* lambing season, but not yet a confirmed *difference* between seasons.
This is worth a dedicated follow-up once `ANIMAL_LOAD_PER_PADDOCK_DAILY` coverage gaps are
understood, not a closed result.

---

## Steps 2–3: the real at-risk panel (R067–R073)

`PADDOCK_LOAD_HISTORIES` (17.8 GB, 2.5M beta-cohort rows after filtering) replaces the at-risk set
B6 reconstructed from the union of death-record spans.

| | Proxy (Stage 2/3) | Real occupancy |
|---|---|---|
| Median at-risk days per paddock | 21 | **882** (42× richer) |
| Correlation between the two | — | 0.445 |

The undercount was severe — the proxy could only ever see days already adjacent to a death, so it
was structurally biased toward exactly the periods B6 was trying to test. Rebuilding the
case-crossover on the real pool (same stratification logic: one stratum per death, controls from
the same paddock/month/year, ±3-day exclusion) gives:

| | Proxy at-risk | Real at-risk |
|---|---|---|
| Strata / paddocks | 7,033 / 1,791 | **9,489 / 2,159** |
| Controls per case (median) | 10 | **21** |
| `chill × cover` OR | 1.130, p = 3.5×10⁻¹¹ | **1.096, p = 9.4×10⁻⁹** |
| Sheep-only interaction | 0.974, p = 0.60 | 0.959, p = 0.29 |
| Cattle-only interaction | 1.104, p = 0.070 | **1.101, p = 0.035** |

**The wrong-signed interaction survives the richer, unbiased at-risk pool — with a tighter
confidence interval, not a wider one.** This rules out "the death-span proxy manufactured the
sign" as an explanation. It was a real risk given how the proxy was constructed; it did not
materialise.

---

## Step 4: SILO weather — a lead that did not survive checking (R074–R077, + verification)

`AW_PADDOCKS_CLIMATE` (SILO, 120M rows nationally, 21.8 GB) gives point-exact temperature and
rainfall per paddock, no grid-matching needed — unlike BARRA-C2's 4 km cells. It does not carry
wind, so a blended index (SILO tmin + rain, BARRA wind) was built.

**R074 found a real, large mismatch between the two weather sources**, on the paddock-days both
cover: temperature agrees reasonably (mean abs diff 2.73 °C, r = 0.76) but **rainfall barely
agrees at all** (mean abs diff 3.26 mm, **r = 0.17**). A 4 km reanalysis cell genuinely cannot
resolve a localised convective storm — this is a real limitation of the BARRA-based B6 runs, not
a data-quality artefact.

That made the next number look important: on the paddocks where SILO coverage exists, the blended
index gave `chill × cover` OR **0.949** (direction reversed from every prior B6 run), and
**sheep-only showed OR 0.592, p = 0.034** — the first significant protective interaction anywhere
in this investigation.

**It did not hold up.** SILO coverage is partial — only 935 of the 9,489 real-at-risk strata
(58 properties, 603 paddocks, ~10%) have it. Refitting BARRA's *own* chill index on that exact
same 935-stratum subset gives `chill × cover` OR **1.013, p = 0.85** — already null, not
wrong-signed. **SILO did not correct a positive effect; the coverage gap happened to select a
smaller group of paddocks where BARRA itself showed nothing to correct.** The component
decomposition confirms it: none of temperature, rain, or wind interact with cover on this subset
(all p > 0.5). The apparent reversal was underpowered noise in a non-representative sample, not a
measurement fix, and the sheep-only "finding" is the same artefact in a smaller slice again
(n = 248 strata).

**This is reported in the same detail as the other steps specifically because it looked real
before the check ran.** The correct reading is: BARRA-C2 rainfall is demonstrably a poor match to
ground truth (worth fixing properly, with full SILO coverage, before trusting any rain-driven term
in B6), but the fix has not been done yet — this attempt just showed why it will need broader
coverage than currently exists.

---

## Operational notes from this stage

- **Two farm-scope bugs, both caught before causing harm.** `pull_missing_tables.py` and
  `pull_exposure_panels.py` pulled `PADDOCK_LOAD_HISTORIES` and `AW_PADDOCKS_CLIMATE` with no
  `FARM_ID` filter — the entire national tables (17.8 GB and 21.8 GB). Not fixed retroactively:
  disk headroom is ~36 TiB, filtering server-side would not have sped up the scan anyway (per
  `LIVESTOCK_DEATHS.md`), and re-authenticating mid-session costs a fresh Duo push. Filtered to
  the beta cohort locally in chunks instead, matching the existing pipeline's own pattern.
- **One near-miss, caught before it ran.** The first SILO-chill script called `pd.read_csv` on the
  full 21.8 GB file with no chunking — the exact mistake that killed the first
  `PADDOCK_LOAD_HISTORIES` pull attempt in Stage 3. Killed at 7 seconds (RSS still under 150 MB)
  and rewritten to filter in chunks before running again.
- **A genuinely wrong-looking result was checked before being reported, not after.** The SILO
  sign-flip was verified against the exact same subset before it reached this document as a
  finding rather than a claim.

## Verdict

| Question | Answer |
|---|---|
| Does true exposure change the predation/lambing conclusion? | **Yes** — a real protective lambing-season effect emerges, appropriately caveated |
| Does the real at-risk pool change B6's cold-stress conclusion? | **No** — confirmed and tightened |
| Does precise SILO weather change B6's cold-stress conclusion? | **No** — apparent change was a coverage-selection artefact, refuted on verification |
| Is the Stage 1 canopy–mortality association explained by any of this? | **No** — seven candidates now refuted; association stands, unexplained |

## Next Steps

1. **Chase the lambing-season finding on its own terms.** It is the first positive, correctly-
   measured, significant result in this investigation's favour. Test whether it strengthens
   further restricting to ewe-only paddocks (species + sex, if recorded), and investigate why
   `ANIMAL_LOAD_PER_PADDOCK_DAILY` covers only 53% of the analysis sample before trusting the
   result beyond that subset.
2. **Do not use BARRA-derived rain terms in B6 without full SILO coverage.** R074's r = 0.17 is
   low enough that the rain component of the chill index run in Stages 1–3 was close to noise.
   A proper fix needs `AW_PADDOCKS_CLIMATE` coverage broad enough to redo the full 9,489-stratum
   panel, not the 935-stratum subset that happened to be available here.
3. **The Stage 1 canopy–mortality association is still unexplained** after seven refuted
   candidates (infrastructure, land quality, terrain, recording delay, cluster-proxy artefact,
   discovery-delay artefact, predation/lambing). No new candidate is proposed here — this stage
   was about closing out Stage 3's action items, not generating new hypotheses.
