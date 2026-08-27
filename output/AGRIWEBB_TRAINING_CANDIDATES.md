# AgriWebb beta-farm data as a second training-label source

Written 2026-08-24. Builds on `src/agriwebb/` (Snowflake export) and directly targets the
national-map blocker in `output/NONCROP_CLASS.md`: the group3 model classifies **100 % of 125
NLUM-derived pasture paddocks as a crop** (79 % as Cereal, median confidence 0.999), and NLUM's
grazing probability was shown to be a static long-run land-use prior uncorrelated with actual
crop-like phenology in a given year (`graz_prob` vs crop-like: r = 0.051). AgriWebb's
`PASTURE_STATE` and seed/harvest records are dated, farmer-entered operational records for real
farms, not a prior — a materially different evidence source, particularly for the negative
class NLUM could not supply.

Code: `src/agriwebb/export_beta_paddocks.py` (Snowflake pull), `build_training_candidates.py`
(classification + candidate polygons). Data: `data/raw/agriwebb/` (raw exports, gitignored,
synced to gadi `/g/data`), `data/derived/agriwebb/` (candidate gpkgs, gitignored, synced to gadi
`/scratch`). Access note: the beta paddock dataset is the extent of this project's Snowflake
access — no broader AgriWebb database is available.

## 1. What the beta cohort actually is

Not primarily a cropping population. Of 9,469 live beta paddocks, `PASTURE_STATE` is **Grazing
for 7,427 (78 %)** and Cropping for only 282. AgriWebb's ForageCaster product is livestock/pasture
-oriented, so this dataset's real strength is the negative (non-crop) class, not an alternative
crop-type source at NVT's scale.

## 2. Crop-type candidates: 174 events, 92 distinct paddocks

**174 events** (paddock x sowing-or-harvest date) classify cleanly to one of the 9 NVT crops used
by `train_species.py`'s `GROUP` mapping — Cereal 129 (75 paddocks), Canola 35 (15 paddocks),
Legume 10 (2 paddocks). Small next to NVT's ~2,300 usable trials, but each carries a real sowing
and/or harvest date, so it can be phenology-checked with the same Stage-2 CFI method if useful.

**Why so few, and it is not a bug.** `HARVEST_RECORD`/`SEED_RECORD` are national AgriWebb tables
(17,468 / 2,248 distinct paddocks respectively), not beta-restricted — only 485 harvest + 64 seed
records nationally happen to key on a beta paddock at all. Of those 548, 176 (32 %) survive
classification; the rest are dropped, not guessed, because the free text is genuinely ambiguous:
multi-species mixes (`"Field peas, Oats, mammoth"`), oversowing (`"Oats (Wintaroo) oversown into
Lucerne"`, 56 records alone), fertiliser co-records (`"Canola - 44Y30RR, Map"` — `Map` stripped
before counting items), forage descriptors. This mirrors how the NVT pipeline already treats
`group_conflict`/ambiguous paddocks — drop rather than guess.

**Geometry is snapped to the boundary version closest to each event's date** via
`BETA_PADDOCKS_HISTORY` (21,450 dated snapshots of the same 9,469 paddocks — it does not add new
paddocks, so it doesn't raise the 174 count; a paddock re-drawn since a 2018 harvest would
otherwise get today's shape). 174/176 events matched a dated version; 2 fell back to today's
boundary.

**Known limitation to check visually:** "Oats"/"Oats (Tungoo)" alone (no pasture keyword) is
counted as Cereal, matching how NVT trials use the word — but AgriWebb's oats are frequently
forage oats grown for grazing/hay rather than grain, and text alone cannot always distinguish
them. This is exactly the kind of thing the QGIS sample should surface.

## 3. Grazing (non-crop) candidates: 6,848 paddocks

Filter chain, each step measured, not assumed:

| step | paddocks |
|---|---|
| `PASTURE_STATE == Grazing` (current snapshot) | 7,427 |
| ... AND never appears in `HARVEST_RECORD`/`SEED_RECORD` (any beta-linked crop event, ever) | 7,226 |
| ... AND `CROP_TYPE` field names no grain crop (catches stale/residual text) | 6,987 |
| ... AND has boundary geometry | **6,848** |

**History-based confidence tiers**, using `BETA_PADDOCKS_HISTORY`: **every** paddock in the final
6,848 has shown `Grazing` in **100 % of its historical snapshots** — no paddock in this set has
ever recorded a transition to Cropping. But that claim's *strength* varies a lot by how much
history exists:

| tier | rule | paddocks |
|---|---|---|
| `high` | ≥365 days of history span AND last modified ≥2022 | 1,003 |
| `medium` | ≥180 days of history span | 263 |
| `low` | single snapshot on file (58 % of the population) or short span | 5,582 |

**Read `low` correctly**: it does not mean "less likely to be grazing" — it means "no dated
confirmation beyond the current snapshot," because most paddocks (4,004/6,848) have only ever
been recorded once. The QGIS sample below draws from `high` specifically so the reviewed cases
carry the strongest possible claim.

This 6,848-paddock, dated, farmer-recorded negative set is categorically stronger evidence than
the 125 NLUM-derived candidates in `NONCROP_CLASS.md` (a static 2021 land-use prior) — worth
re-running the non-crop confidence test (§2 there) against this set once reviewed.

## 4. QGIS review sample

`data/derived/agriwebb/agriwebb_review_sample.gpkg` — 68 polygons, stratified, fixed seed
(reproducible): Canola 20, Cereal 20, Legume 8 (all that exist), Grazing 20 (drawn from the
`high`-confidence tier). Columns include the original AgriWebb text (`crop_raw_text` /
`CROP_TYPE`), event date, area/history metadata, and empty `verdict`/`note` columns for your
markup — same convention as `sample_review.py` elsewhere in the project. Also produced in full
(not just the sample): `agriwebb_crop_candidates.gpkg` (174 rows), `agriwebb_grazing_candidates.gpkg`
(6,848 rows).

Local paths (already on this machine, ready to open in QGIS):
- `data/derived/agriwebb/agriwebb_review_sample.gpkg`
- `data/derived/agriwebb/agriwebb_crop_candidates.gpkg`
- `data/derived/agriwebb/agriwebb_grazing_candidates.gpkg`

Also pushed to gadi (`/g/data/xe2/cb8590/paddock-species-data/raw/agriwebb`,
`/scratch/xe2/cb8590/paddock-species-data/derived/agriwebb`) for continuing this from there.

## 5. Data-handling note (self-correction, recorded so it isn't repeated)

While pushing this work to gadi, `sync/sync_to_gadi.sh code` briefly copied
`examples/credentials.py` and `src/agriwebb/credentials.py` (containing the real Snowflake
password) and the raw AgriWebb CSVs/gpkgs sitting in `examples/`/`outdir/` to gadi `/home` —
those two directories are `.gitignore`d for git but rsync does not read `.gitignore`, and the
sync script's own exclude list didn't cover them. Caught immediately (before any further use),
deleted from gadi, and `sync_to_gadi.sh` now explicitly excludes `examples/`, `outdir/`, and any
file named `credentials.py`, verified with a dry run before re-pushing. No secrets or farm data
are exposed anywhere externally — this was local-machine-to-your-own-gadi-account only — but
flagging it plainly since it involved a password.

## 6. Suggested next steps (not yet done — your call)

1. **Review the QGIS sample** (§4) — this report's actual checkpoint.
2. If the Grazing candidates hold up, **re-run `NONCROP_CLASS.md`'s confidence test** against
   them instead of / alongside the NLUM set — same extraction pipeline
   (`extract_paddock.py --no-upgrade`), real dated negatives instead of a static prior.
3. If the crop candidates hold up, they could be phenology-checked the same way as NVT (Stage 2
   CFI) and added as extra training rows — small in count (92 paddocks) but a genuinely
   independent label source, useful for cross-validation even if not for volume.
4. `BETA_PADDOCKS_HISTORY` could also be mined for **within-paddock CROP_TYPE transitions** (a
   paddock whose recorded crop_type itself changes between snapshots, not just seed/harvest
   events) — not attempted here, flagged as a possible further source if 174 events proves too
   thin.
