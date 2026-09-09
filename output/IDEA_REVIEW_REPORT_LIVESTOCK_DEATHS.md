# Idea Review Report — Livestock Deaths, Idea 1 (Detection-Delay Artefact)

**Run 2026-09-04**, as the third step of the NORA sequence the user explicitly chose
(generate-idea → novelty-check → idea-review) before deciding whether to proceed to
refine-research/experiment-design. No Codex MCP configured; run by independently re-deriving
every load-bearing claim from source files rather than critiquing the documents as written —
matching this project's own established idea-review practice (`output/IDEA_REVIEW_REPORT.md`,
the biomass work's review, which found a materially wrong anchor claim the same way).

**Verdict: REVISE.** Idea 1's central premise is factually wrong, not just untested: the exact
experiment it proposes — pull an entry-timestamp column, build a delay measure, test whether it
correlates with cover and whether restricting to low-delay records attenuates `chill×cover` — was
**already run** in the archived investigation (Stage 2/3, `EXPERIMENT_RESULT_STAGE2.md`/
`_STAGE3.md`, runs R057–R060), using the same columns Idea 1 proposes to newly pull, and it came
back **negative on both counts**. Running it again would spend a real Duo-gated Snowflake pull
re-deriving a result that is already documented and already closed. A narrower, genuinely new,
zero-new-pull sub-test survives and should replace it — see "What should change" below.

## The single most important finding

**`CREATION_DATE`/`LATEST_EVENT_DATE` were already pulled, and delay was already tested directly
against both cover and the interaction — not just via the crude weekday proxy the idea report
describes.**

`output/IDEA_REPORT_LIVESTOCK_DEATHS.md` (Idea 1, lines 90–92) states: *"pull `CREATION_DATE`/
`LATEST_EVENT_DATE`... (not currently local)"* and frames R049/R050 as having tested "only...
whether cover modifies the *weekday* recording pattern" (line 47), implying no direct delay
measure was ever built. Both halves of that framing are wrong:

1. **The columns were pulled.** `EXPERIMENT_RESULT_STAGE2.md`'s correction note (added
   2026-08-26, after "a Snowflake re-pull"): *"The re-pull added `CREATION_DATE`,
   `LATEST_EVENT_DATE` and `LAST_MODIFIED_DATE`, which the original pull omitted."* Verified this
   is genuinely absent from the *current* local files
   (`death_records_mob_2026-08-26.csv`/`death_records_iam_2026-08-26.csv` — checked their headers
   directly, no `CREATION_DATE` column) — so Idea 1's narrower claim "not in the files this
   session's pipeline uses" is technically true, but its framing ("never pulled," "confirmed
   absent... per `AGRIWEBB_DATA_INVENTORY.md`") reads as "this data doesn't exist yet anywhere in
   the project," which is false: it existed, was analyzed at length, and the analysis is fully
   written up in the archive. Idea 1 should have found and cited `EXPERIMENT_RESULT_STAGE2.md`/
   `_STAGE3.md` directly — both are in the exact archive directory (
   `output/archive/2026-08-27_shelterbelt-mortality-stage1-5/experiment/`) Idea 1's own novelty
   section says it read.

2. **An actual delay measure ("entry lag") was built and tested directly — not just the weekday
   proxy.** From `EXPERIMENT_RESULT_STAGE3.md`:
   - **R057**: entry lag does **not** vary with canopy cover (β = −0.005 log-days per +10pp,
     **p = 0.83**; median lag ≈ 1 minute in both low- and high-cover paddocks — "the app
     timestamps at the moment of observation for attributed records"). This directly refutes Idea
     1's stated mechanism ("delay plausibly grows with canopy cover and remoteness") with the
     actual measure, not a proxy.
   - **R058–R060**: restricting to short-lag records makes `chill×cover` **stronger**, not
     weaker (entry lag ≤2 days: OR 1.163, p=9.7e-13, vs. the full-panel R042 baseline of OR
     1.130) — the opposite of what a delay-artefact explanation predicts (the cleanest records
     should show the *weakest* interaction if delay were manufacturing it). Only the long-lag,
     backfilled subset (>30 days) goes null (OR 1.021, p=0.72) — consistent with delay
     *attenuating* a real signal in that specific subset, not with delay *creating* the
     interaction generally.
   - Also directly informative for Idea 1's Monday-clustering caveat: `CREATION_DATE` (the
     data-entry date) is 46.7% Monday / 8.4% weekend — bulk office-admin entry, confirmed, exactly
     as Idea 1 worried. But `OBSERVATION_DATE` (what B6 and Idea 1's proposed `delay` measure both
     anchor to) is only 18.3% Monday / 14.0% weekend — much closer to a genuine discovery-date
     distribution, not an entry-batching artefact. So the specific worry Idea 1 raised about its
     own proposed measure (Monday-batching noise) applies to `CREATION_DATE` far more than to the
     `OBSERVATION_DATE`-anchored lag Stage 3 actually used — another point in favour of trusting
     R057–R060's null over re-deriving it.

   `EXPERIMENT_RESULT_STAGE2.md`'s own correction note states the implication plainly: *"B6 is not
   dead... it is biased by discovery delay, which is a narrower and more tractable problem"* — but
   that sentence was written *before* R057–R060 ran; `EXPERIMENT_RESULT_STAGE3.md`'s heading for
   this section states the resolved answer directly: **"Does that bias explain the wrong-signed
   interaction? No."** Idea 1 read the pre-resolution sentence (via the "standing, unexplained
   result" framing carried into `LIT_REVIEW_REPORT.md`) but not Stage 3's resolution of it.

3. **Scope caveat**: B6 (`src/agriwebb/run_coldstress_casecrossover.py`) is mob-only (reads
   `deaths_attributed_mob_2026-08-26_SENSITIVE.csv`, no iam path in the script). R057–R060 were
   run as part of the same mob-focused Stage 2/3 debugging effort, so this refutation is
   strongest for mob and not independently confirmed for iam — but iam has only 758 death
   records (vs. mob's 15,394) and was never the outcome B6 tested in the first place, so this is a
   minor scope note, not a live gap worth a new investigation on its own.

## Is the proposed statistical test even the right one, given the B6 interaction-term lesson?

Separately from the factual error above: even if delay *had* been untested, "does restricting to
low-delay records attenuate `chill×cover`" is a *within-unit, level-stratification* test — it
does not touch the structural problem `output/IDEA_REVIEW_REPORT.md` (biomass) and this
project's own B6 already demonstrated (FE/case-crossover designs don't protect an *interaction*
term from a time-varying, cover-correlated confounder). Delay itself would need to be shown
**not** to correlate with cover for this test to mean anything — which is exactly what R057
already checked, directly, with p=0.83. So the logic of Idea 1's proposed test was sound; it's
just that the test has already been run.

## What should change

Drop the "pull `CREATION_DATE`, test delay" plan entirely — it is redundant with R057–R060 and
would spend a real Duo-gated Snowflake session re-deriving an already-negative, already-documented
result. Idea 1's only piece that is still genuinely untested is its third bullet: does
`LIVESTOCK_DEATHS_ATTRIBUTION.md`'s new per-paddock cross-source occupancy-disagreement rate
(`deaths_head_disagree / deaths_head`, built this session, unavailable to any archived stage)
correlate with `cover_pp10`? That check needs **zero new pull** — both inputs are already local —
and is a legitimate, cheap, standalone test:

- If disagreement rate is null against cover too, that's a second, structurally independent
  monitoring-quality proxy converging with R057's null — genuinely useful confirmatory evidence
  that closes off the "poor monitoring in treed paddocks" explanation more firmly than either
  proxy alone, and is worth stating plainly in whatever supersedes this idea.
- If disagreement rate *does* correlate with cover (unlike entry lag), that would be a real,
  new, surprising finding — two proxies for the same latent "monitoring quality" construct
  disagreeing with each other — worth its own follow-up before concluding anything about B6.

Recommend folding this narrower, zero-pull test into **Idea 2** (the three-way triangulation,
which already proposes using this project's various per-paddock artefact/residual measures as
correlates) rather than keeping it as a standalone "Idea 1" — it no longer has enough independent
content to justify its own pull-gated experiment block, and Idea 2's framing already asks the
right question ("is disagreement rate a proxy for a shared latent paddock-monitoring-quality
variable that explains multiple gated findings?").

## Ideas 2–4: not affected by this specific error

This review only covers Idea 1 (the one novelty-checked and put forward for this pipeline pass).
Ideas 2 (triangulation), 3 (hardened heat-stress case-crossover), and 4 (lambing-season redo on
the correct exposure table) don't depend on the "delay was never tested" claim and are not
undermined by this finding — Idea 2 in particular gets *stronger* once the disagreement-rate
check above is folded into it as a fourth candidate axis, per that idea's own design.

## Recommendation

Do not proceed to `refine-research`/`experiment-design` on Idea 1 as currently written. Either:
(a) promote **Idea 2** (triangulation, now absorbing the disagreement-rate check) as the next
idea to refine — it was already the second-ranked, zero-new-pull, and its central question is
undamaged by this finding; or (b) rewrite Idea 1 from scratch around the disagreement-rate-only
test before it goes to `refine-research`. Either path avoids spending a Duo push on a result this
project's own archive already has.
