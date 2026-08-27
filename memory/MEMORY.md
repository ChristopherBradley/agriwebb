# Memory

Carried over from `paddock-species/memory/MEMORY.md` on 2026-08-26 — the entry documenting the
AgriWebb work this repo was split out of. It references a few sibling docs
(`output/NONCROP_CLASS.md`, `output/NATIONAL_INFERENCE_BENCHMARK.md`, `NEXT_STEPS.md`) that live
in `paddock-species`, not here.

## AGRIWEBB SNOWFLAKE CONNECTION RESTORED + FIRST EXPORT (2026-08-24) — `src/agriwebb/`
`examples/agriwebb.py` had two dead auth attempts (`externalbrowser` -> wrong SSO federation;
plain password -> broke when Duo MFA was enforced 23 June 2025). **Default (username+password)
auth still works** — it blocks and sends a live Duo Mobile push each run, user approves manually,
no way to make this unattended. `externalbrowser` is confirmed dead for this account (federates
to Google Workspace SSO, no path to the ANU_CHRISTOPHER+Duo login) — do not retry it.
Working script: `src/agriwebb/export_beta_paddocks.py`. Two bugs fixed while restoring it: (1)
the final boundary query was hardcoded to a frozen Oct-2024 snapshot schema (`PADDOCK_10_24_2024`,
593 rows) instead of the live `PADDOCK_SOURCE` schema (views, 9,469 rows, fresh same-day) — the
dated schemas (`PADDOCK_10_24_2024`/`_12_13_2024`/`_4_28_2025`/`_9_1_2024`/`_8_5_2023`) are frozen
snapshots, never use them for a fresh pull; (2) BINARY id columns (`PADDOCK_ID`/`FARM_ID` on
seed/harvest records) must be `.hex()`-encoded BEFORE `to_csv`, or pandas round-trips them as
unusable `bytearray(b'...')` string reprs.

**Data-handling near-miss, fixed:** `sync_to_gadi.sh code` copied `examples/credentials.py` +
`src/agriwebb/credentials.py` (real Snowflake password) and raw AgriWebb CSVs sitting in
`examples/`/`outdir/` to gadi `/home`, because rsync does not read `.gitignore` and the script's
own `CODE_EXCLUDES` never listed those dirs. Caught before further use, deleted from gadi,
`sync_to_gadi.sh` now excludes any `credentials.py` by name, verified with `DRYRUN=1` before
re-pushing. **Lesson: `.gitignore` and the gadi rsync excludes are two separate lists that can
silently drift — check both before syncing anything new that touches credentials or raw data.**

**Direct hit on the `NONCROP_CLASS.md` blocker.** `output/NATIONAL_INFERENCE_BENCHMARK.md` §
"THE REAL BLOCKER IS NOT COMPUTE" already named the missing "not a crop" class as the thing
standing between this project and a national map; `NONCROP_CLASS.md` then measured that NLUM
(the only negative-label source so far) is a static long-run land-use prior uncorrelated with a
given year's actual phenology (`graz_prob` vs crop-like: r = 0.051). AgriWebb's beta cohort is
78 % `PASTURE_STATE == Grazing` (7,427/9,469) — dated, farmer-entered records, not a prior.
Built `output/AGRIWEBB_TRAINING_CANDIDATES.md`: **6,848 candidate Grazing paddocks** (conservative
filter — excludes any paddock ever appearing in a seed/harvest crop record) survive to
`data/derived/agriwebb/agriwebb_grazing_candidates.gpkg`, of which **1,003 are `high`-confidence**
(≥365 days of `BETA_PADDOCKS_HISTORY` span showing `Grazing` in every snapshot, last modified
≥2022) — categorically stronger evidence than the 125 NLUM candidates. Also built **174 crop-type
candidate events / 92 paddocks** (Cereal 129/75, Canola 35/15, Legume 10/2) from a deliberately
conservative text classifier (multi-species/oversowing/ambiguous text dropped, not guessed — same
philosophy as the NVT pipeline's `group_conflict` handling); small next to NVT's ~2,300 usable
trials, but each carries a real date so could be phenology-checked the same way. A 68-polygon
stratified QGIS sample (`agriwebb_review_sample.gpkg`) is built and waiting on the user's review
— **that review is the next checkpoint**, same pattern as the still-open NLUM `GRAZING_REVIEW.gpkg`
review in `NEXT_STEPS.md`. Not yet done: re-running `NONCROP_CLASS.md`'s confidence test against
the AgriWebb negatives once reviewed.
