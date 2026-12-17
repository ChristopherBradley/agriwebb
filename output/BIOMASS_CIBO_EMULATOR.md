# Reproducing CIBO's pasture biomass from Sentinel-2

Goal: a model we own that maps Sentinel-2 surface reflectance to total standing dry matter
(TSDM, kg DM/ha), trained to reproduce the CIBO numbers in the AgriWebb tables, so it can be run
at locations with no AgriWebb or CIBO coverage — in particular to calibrate EVI against biomass
in the shelterbelts work.

---

## At a glance

**Model file** — `output/experiment/models/cibo_emulator_mean_tsdm.joblib` (1.3 MB, joblib bundle)

The bundle carries its own provenance, so a mis-scaled input is visible rather than silent:

| field | value |
|---|---|
| `selected` | `bands_plus_indices` + `hgb` (HistGradientBoostingRegressor) |
| `target` | `MEAN_TSDM` — total standing dry matter, kg DM/ha |
| `features` | 23 — ten Sentinel-2 `nbart` band means + 13 vegetation indices |
| `band_order` | blue, green, red, red_edge_1/2/3, nir_1, nir_2, swir_2, swir_3 |
| `reflectance_scale` | **0–1 (nbart DN ÷ 10000)** |
| `by_farm_r2` | 0.434 |

**Accuracy** (held out by farm, 34,138 scenes / 395 paddocks / 90 farms)

| | R² | RMSE | MAE | bias |
|---|---|---|---|---|
| per scene, **farm held out** ← use this one | **0.434** | 673 | 511 | +2.0 |
| paddock-month means, farm held out | 0.469 | 652 | 495 | -11.7 |
| random split (the paper's protocol) | 0.484 | 648 | 490 | -1.4 |
| whole state held out | 0.136 – 0.360 | — | — | — |

Units are kg DM/ha throughout. RMSE ≈ 670 against a median paddock of ~1,520 kg DM/ha, so expect
roughly ±45% on a single paddock-scene and considerably better on averages — bias is
+2.0 kg DM/ha, i.e. the errors cancel rather than accumulate.

**Usage** — needs the DEA module, not the `shelterbelts` conda env:

```bash
module use /g/data/v10/public/modules/modulefiles && module load dea/20231204

# any Australian AOI, 10 m pixels -> netCDF
python3 src/agriwebb/biomass/predict_biomass.py \
    --bbox 148.00 -34.95 148.15 -34.85 --start 2024-01-01 --end 2024-03-01 \
    --level pixel --out /scratch/xe2/cb8590/tsdm.nc

# your own polygons -> parquet, one row per polygon per scene (the trained operation)
python3 src/agriwebb/biomass/predict_biomass.py \
    --polygons my_paddocks.gpkg --start 2024-01-01 --end 2024-03-01 \
    --level polygon --out /scratch/xe2/cb8590/tsdm.parquet
```

From Python, against a Sentinel-2 Dataset you already have (e.g. in the shelterbelts pipeline):

```python
import sys; sys.path.insert(0, "src/agriwebb/biomass")
from predict_biomass import predict_tsdm_from_dataset
tsdm = predict_tsdm_from_dataset(ds)     # ds bands MUST be 0-1 reflectance, not raw DNs
```

**Three things to know before relying on it** — each measured below, not asserted:
1. **EVI alone will not work** (R² 0.124; §11). The SWIR
   bands are load-bearing because senesced matter has no greenness signature.
2. **For a paddock number, average reflectance then predict once** — don't predict per pixel and
   average, which loses accuracy (r 0.81 → 0.66; §10).
3. **Western Australia is absent** from training and Queensland extrapolates poorly
   (§9). Check locally before trusting it in a new region.

---

Source paper supplied for the method: Ogungbuyi et al. (2024), *Improvement of pasture biomass
modelling using high-resolution satellite imagery and machine learning*, J. Env. Management 356:
120564. `data/Ogungbuyi et al 2024, ....pdf`.

---

## 1. What the label actually is

Everything below was measured from `output/experiment/data/cibo_tsdm_v3_beta.parquet`
(`PADDOCK_SOURCE.CIBO_HISTORICAL_TSDM_80X80_V3`, 6,310,475 rows), not assumed.

| Property | Value | How it was established |
|---|---|---|
| Paddocks × dates | 8,944 × 705 = 6.31M | exactly one row per paddock per date |
| Cadence | **every 5 days**, 2017-01-05 → 2026-08-26 | `OBSERVATION_DATE.value_counts()` is flat at ~8,951/date |
| Native raster | **80 m** | `LANDSIZE_HA × 10⁴ / COUNT_VALID_TSDM` → median implied pixel side **79.87 m** |
| Spatial form | **zonal mean per paddock — no pixel data** | table is a `zonal_stats_tsdm_polygon_all_au_*.csv` product |
| Gap-filling | **18.8% of 5-day steps repeat the previous value exactly** | hold-forward when no clear image landed |
| Range | median 1,589, mean 1,743, capped at 10,000 kg DM/ha | `MEAN_TSDM.describe()` |

Three consequences drive the whole design:

1. **Every paddock has a value on every date regardless of cloud.** CIBO is a gap-filled
   product. Training on a held-forward value teaches the model to predict a stale number from
   fresh reflectance, so those rows are dropped (detected as an exactly-repeated `MEAN_TSDM`).

2. **The label is an 80 m zonal mean over the whole paddock.** There is no pixel-level CIBO
   truth at any resolution, for any paddock. A 10 m pixel model can be *run*, but it cannot be
   *validated* against this label at 10 m — see §5.

3. **The join key is uppercase hex.** `ENCRYPTED_PADDOCK_ID` is uppercase in the CIBO table and
   lowercase in `beta_paddocks_*.csv`; joining without `.str.upper()` silently returns zero rows.

## 2. What the paper specifies

"SPECTRA-FOR" = scikit-learn `RandomForestRegressor` over **ten raw Sentinel-2 surface
reflectance bands** — B2, B3, B4, B5, B6, B7, B8, B8A, B11, B12 — with no vegetation indices as
inputs. Grid search over `n_estimators ∈ {50,100,150}` × `max_depth ∈ {None,5,10}`; the reported
optimum was 150 trees, unlimited depth. Imagery is DEA surface reflectance (`nbart`, BRDF- and
terrain-corrected), the same archive available here. Reported accuracy: **R² = 0.53 per
observation**, rising to **0.87 on monthly aggregates**; RMSE 498 → 438 kg DM/ha.

Two caveats about treating those numbers as a target:

- The paper trains against **field measurements** (destructive cuts, C-Dax, rising plate meter)
  at 20 m over ten farms. We train against **CIBO's own 80 m product**. Ours is an emulator of
  CIBO, not an independent biomass model — it inherits CIBO's biases rather than testing them.
- Its 75/25 split is random, so consecutive scenes of the same paddock fall on both sides. With
  CIBO's TSDM moving a median of 84 kg DM/ha per 5-day step, that leaks. We report a
  farm-held-out split alongside it, because "a location outside the AgriWebb dataset" is
  precisely a held-out farm. See §4.

## 3. Pipeline

All under the DEA module (`module use /g/data/v10/public/modules/modulefiles; module load
dea/20231204`) — not the `shelterbelts` conda env, which fails to import numpy on this login node.

| Step | Script | Output |
|---|---|---|
| 1 | `biomass/select_training_paddocks.py` | `biomass_training_paddocks.gpkg` — 489 paddocks, 96 farms, 6 states |
| 2 | `biomass/extract_s2_features.py` | per-paddock parquet of per-scene 10-band zonal means |
| 3 | `biomass/build_training_table.py` | `biomass_training_table.parquet` — features joined to labels |
| 4 | `biomass/train_model.py` | `models/cibo_emulator_mean_tsdm.joblib` + results JSON |
| 5 | `biomass/predict_biomass.py` | TSDM for any AOI, `--level pixel` or `--level polygon` |
| 6 | `biomass/validate_scale.py` | measures whether pixel-level use is defensible |

`biomass/features.py` holds the single definition of the band list and index algebra, imported by
both the training and prediction paths so they cannot drift apart.

### Paddock selection
489 paddocks capped at **8 per farm** across **96 farms**. The cap is deliberate: the paper drew
~40% of its training rows from one farm, which is why its per-farm errors ranged from 389 to
1,473 kg DM/ha. Gates: `PASTURE_STATE == 'Grazing'`, ≥10 valid CIBO 80 m cells, and ≥70% of 5-day
steps genuinely observed rather than held forward.

### Feature extraction
Per paddock, per clear scene: the mean of each of the ten `nbart_*` bands over the pixels inside
the paddock polygon, at 10 m in EPSG:3577, cloud-screened with `s2cloudless` at
`min_gooddata=0.9` — the same gate the shadow pilot used. Reflectance is rescaled from DEA's
DN×10000 to 0–1 **at read time**, before any averaging.

> The shelterbelts repo computes EVI from raw `nbart` DNs without that rescale
> (`classifications/predictions.py:158`). EVI's `+1` soil term assumes 0–1 reflectance, so on DNs
> it is effectively ignored and the index becomes an unbounded ratio (observed median ≈1.1,
> range ≈ −5 to +8). **Any EVI→biomass calibration must rescale first, or the two sides are on
> different scales.** This repo's `features.py` is the reference implementation.

Because the satellite read dominates cost, the extractor shards (`--shard i --n-shards N`,
round-robin and resumable — a paddock whose parquet exists is skipped) and, **by default**, reads
short seasonal windows rather than every clear scene of every year.

**Why windowing is the default, measured rather than assumed.** A 3-paddock PBS check over the
full 2019–2026 range (job `178859206`) returned **0 of 3**: one `OverflowError`, one `ValueError:
cannot convert float NaN to integer`, and one 900 s timeout. The identical query over a one-month
window succeeds in seconds and returns clean reflectance. `load_ard` degrades over multi-year
ranges, and it also reads a cloud mask for every scene it is then about to discard. Use
`--full-range` only knowingly.

Measured on one paddock: **8 windows → 8 clear scenes in 11 s** (~1.4 s/window). The default
sampling — six months a year × 16 days, 46 windows over 2019–2026 — is therefore about a minute
per paddock, ≈8.7 h for all 489 single-threaded, or **~26 min per shard across 20 shards**.

**Sharding parallelises which paddocks, not the order within them.** Each shard takes
`gdf.iloc[shard::n_shards]` but still walks its own slice in file order, and
`biomass_training_paddocks.gpkg` is grouped by state — so every shard did NSW first and
South Australia / Western Australia last. After two hours of wall time NSW was 262/262 while SA
and WA were still **0 of 37**, which would have produced a model trained almost entirely on one
state and reported as national. Fixed with `--gpkg`, pointing the extractor at
`biomass_remaining_paddocks.gpkg` — the not-yet-done paddocks re-ordered least-covered-state
first (`pbs_scripts/extract_s2_biomass_mopup.pbs`). Worth remembering for any re-run: **check
coverage of the stratifying variable mid-run, not just the file count.**

Features are extracted at **20 m**, the resolution the paper resampled to. A polygon *mean* is
essentially unchanged between 10 m and 20 m, but 20 m reads a quarter of the data. Prediction can
still run at 10 m — only the training features are averaged here.

### Label matching
CIBO dates are composite endpoints, not acquisition dates. Each scene is matched to the first
CIBO composite closing on or after it, within 5 days (`merge_asof`, `direction="forward"`).
`--lag-scan` re-tests that choice across `forward/backward/nearest` × tolerance instead of
assuming it. Rows are then dropped if the label is held-forward, or if <80% of the polygon's
pixels were clear on that scene.

## 4. Usage

```bash
module use /g/data/v10/public/modules/modulefiles && module load dea/20231204

# 1. choose paddocks
python3 src/agriwebb/biomass/select_training_paddocks.py --n-paddocks 500

# 2. pull Sentinel-2 (20 parallel shards; re-run the same line to resume)
bash pbs_scripts/submit_biomass_shards.sh 20 "--season-windows"

# 3. join to CIBO
python3 src/agriwebb/biomass/build_training_table.py
python3 src/agriwebb/biomass/build_training_table.py --lag-scan   # check the matching rule

# 4. train
qsub pbs_scripts/train_biomass_model.pbs

# 5. apply anywhere in Australia — no AgriWebb or CIBO needed
python3 src/agriwebb/biomass/predict_biomass.py \
    --bbox 148.00 -34.95 148.15 -34.85 --start 2024-01-01 --end 2024-03-01 \
    --level pixel --out /scratch/xe2/cb8590/tsdm_demo.nc

python3 src/agriwebb/biomass/predict_biomass.py \
    --polygons my_paddocks.gpkg --start 2024-01-01 --end 2024-03-01 \
    --level polygon --out /scratch/xe2/cb8590/tsdm_polygons.parquet
```

The model bundle records its own band order, reflectance convention, feature list and held-out
score, so `predict_biomass.py` cannot be pointed at mis-scaled inputs without the mismatch being
visible in the bundle metadata.

## 8. The training set as built

| Stage | Rows |
|---|---|
| Sentinel-2 scenes matched to a CIBO composite | 41,744 |
| with a non-null label | 41,718 |
| after dropping hold-forward labels | 39,659 |
| after requiring ≥80% clear pixels in-polygon | 39,541 |
| after one scene per composite | 34,138 |
| **final training rows** | **34,138** |

34,138 rows over **395 paddocks** and **90 farms**,
2019-01-10 → 2026-07-26 — **4.4× the 7,760 samples** Ogungbuyi et al. trained on,
and across 90 farms rather than 10. `MEAN_TSDM` spans 4 to 9,153 kg DM/ha (median 1,517).

Note the hold-forward filter only removes ~5% here, against 18.8% across the whole CIBO table.
That is the matching working as intended: we only sample dates on which a clear Sentinel-2 scene
exists, which is precisely when CIBO had fresh imagery to update from.

**Coverage caveat, stated up front.** The sample is NSW-dominated — 262 of 395 paddocks — which
reflects AgriWebb's own footprint, not a sampling choice. A single national R² is therefore
largely an NSW number. Read the per-state and leave-one-state-out tables instead: those are what
say whether the model travels to a region it was not fitted on.

## 5. What CIBO's own numbers reveal about the achievable ceiling

Two structural facts, measured on a 200,000-row sample of the CIBO table itself (no satellite
data needed):

- **`MEAN_TSDM = MEAN_GREEN_TSDM + MEAN_DRY_TSDM` exactly** — the difference is ≤1 kg DM/ha on
  100.0% of rows. CIBO models green and senesced biomass separately and sums them.
- **Fractional cover sums to 100** (`MEAN_GREEN + MEAN_NON_GREEN + MEAN_BARE`, median 100.0),
  i.e. the standard PV/NPV/bare-soil triple.

So CIBO's chain is *Sentinel-2 → fractional cover → green and dry biomass → total*. That motivates
the `--compositional` mode, which fits the two components separately and sums them, mirroring the
structure of the thing being emulated: green biomass is a red-edge/NIR signal and senesced
biomass a SWIR one, and fitting the sum forces one model to straddle both.

More importantly, it bounds what a single-image model can achieve. Predicting `MEAN_TSDM` from
CIBO's **own** fractional-cover columns, farm-held-out:

| Predicting | from fractional cover alone | RMSE |
|---|---|---|
| `MEAN_TSDM` | R² = **0.25** | 816 |
| `MEAN_GREEN_TSDM` | R² = 0.57 | 582 |
| `MEAN_DRY_TSDM` | R² = 0.56 | 339 |

CIBO's total TSDM is **not** a function of one date's cover fractions — cover explains only a
quarter of it. Whatever else CIBO uses (time-series context, growth modelling, land-type or
regional priors), a model that sees a single scene's reflectance cannot see it. This is a real
ceiling on the emulator, and it is a property of the target, not a flaw in the method. Expect
per-scene agreement well below the paper's R² = 0.87 monthly figure, and read §6 before treating
any gap as a bug.

## 6. The two honest caveats

**Pixel-level output is extrapolation, not interpolation.** The label is a zonal mean over 80 m
cells across a whole paddock, so no pixel-level truth exists anywhere in the training data. The
model is fitted on paddock-mean reflectance and, at `--level pixel`, evaluated on individual 10 m
pixels whose reflectance distribution is far wider than any paddock mean it ever saw. Because a
random forest is non-linear, `mean(f(pixels)) ≠ f(mean(pixels))`. `validate_scale.py` measures
that gap on real paddocks rather than assuming it away. Until it reports a small gap, treat
per-pixel kg DM/ha as a **relative index** — which is all the EVI calibration in the shelterbelts
work needs — and not as a calibrated absolute.

**Near tree cover, biomass inherits the shadow artefact.** This project already established that
canopy-adjacent EVI depression tracks solar elevation and reaches 120–160 m at low sun — largely
cast shadow, not less grass (`[[agriwebb-shadow-distance-pilot]]`, which invalidated R005).
Predicting TSDM from that reflectance does not remove the artefact; it relabels it in kg DM/ha.
Any shelterbelt-distance analysis on this model's pixel output needs the same solar-geometry
control the shadow pilot used.

## 7. Relationship of the paper to the actual CIBO product

The supplied paper is the right methodological reference — Cibo Labs co-authors, DEA Sentinel-2
surface reflectance, random forest on raw bands — but it is not a description of the table in
Snowflake. The paper models **20 m** pixels against **field measurements** (destructive cuts,
C-Dax, rising plate meter) on **ten farms**. `CIBO_HISTORICAL_TSDM_80X80_V3` is an operational
**80 m** national product delivered as **paddock zonal statistics** on a gap-filled 5-day grid.
The fractional-cover decomposition in §5 points at the Guerschman fractional-cover lineage (a
co-author) rather than at the paper's SPECTRA-FOR specifically. Treat the paper as the recipe for
*how to regress S2 reflectance onto pasture biomass*, not as documentation of the numbers being
reproduced.

## 9. Results

**Selected model: `bands_plus_indices` + `hgb`** — ten Sentinel-2 bands plus 13 vegetation indices, a
histogram gradient-boosted regressor. Trained on 34,138 scenes over 395
paddocks and 90 farms.

| | R² | RMSE | MAE | bias |
|---|---|---|---|---|
| **farm held out** (the number to use) | **+0.434** | 673 | 511 | +2.0 |
| farm held out, paddock-month means | +0.469 | 652 | 495 | -11.7 |
| random split (paper protocol) | +0.484 | 648 | 490 | -1.4 |

Bias is **+2.0 kg DM/ha** on 34,138 held-out scenes — the
model is essentially unbiased even where it is imprecise, which matters for averaging predictions
over an area or a season.

The grid search independently reproduced the paper's reported optimum:
**150 trees, unlimited depth**.

### Feature-set ablation — the most useful result here

| feature set | by-farm R² | RMSE | MAE | random R² | monthly R² |
|---|---|---|---|---|---|
| `bands_plus_indices` / hgb | +0.434 | 673 | 511 | +0.484 | +0.469 |
| `bands_plus_indices` / rf | +0.426 | 677 | 516 | +0.483 | +0.460 |
| `paper_10band` / hgb | +0.418 | 682 | 520 | +0.458 | +0.454 |
| `paper_10band` / rf | +0.407 | 688 | 525 | +0.444 | +0.445 |
| `indices_only` / hgb | +0.410 | 686 | 524 | +0.454 | +0.447 |
| `indices_only` / rf | +0.408 | 688 | 525 | +0.461 | +0.443 |
| `no_swir` / hgb | +0.273 | 762 | 589 | +0.317 | +0.298 |
| `ssd_4band_superdove` / hgb | +0.200 | 800 | 624 | +0.235 | +0.215 |
| `evi_ndvi_grndvi` / hgb | +0.178 | 810 | 635 | +0.198 | +0.187 |
| `evi_only` / hgb | +0.124 | 837 | 660 | +0.135 | +0.126 |
| `evi_only` / rf | -0.281 | 1012 | 788 | -0.266 | -0.111 |

Read the middle of that table rather than the top. Adding indices to the ten bands buys little
(+0.418 → +0.434), but **removing the SWIR pair costs a third of the
skill** (+0.418 → +0.273), and dropping to four
visible/near-infrared bands costs more than half (+0.200).

**This contradicts the source paper, and the reason is instructive.** Ogungbuyi et al. found their
synthetic SuperDove (4 VNIR bands) *outperformed* all ten Sentinel-2 bands — R² 0.58 vs 0.53 — and
concluded accuracy "depends on the relevance of the bands to land use management" rather than band
count. We find the opposite, decisively. Their own paper explains why: their farms were irrigated
Tasmanian dairy pasture, "green all year round due to regular irrigation. Hence, the volume of
senesced vegetation was low, making short-wave infrared bands insensitive." Our 395 paddocks are
mostly dryland grazing in NSW and Queensland, where senesced matter is a large and variable share
of standing dry matter — and CIBO models it explicitly as `DRY_TSDM`. **So the paper's
SuperDove conclusion is specific to green irrigated pasture and does not transfer to Australian
dryland grazing.** For the shelterbelts work this is the operative finding: a 3 m daily SuperDove
feed would be a poor trade for losing SWIR.

### EVI alone is not sufficient

`evi_only` reaches R² +0.124 (gradient boosting) and is *worse than
predicting the mean* with a random forest (-0.281). Adding NDVI and
GRNDVI only reaches +0.178. Greenness indices are structurally
blind to senesced biomass, which is a third of the median paddock's TSDM. See
`evi_calibration.py` for the binned curve and its spread.

### Does it travel? Leave-one-state-out

| held-out state | n | R² (farm held out) | R² (whole state held out) | RMSE | bias |
|---|---|---|---|---|---|
| New South Wales | 23,642 | +0.461 | +0.360 | 730 | +40 |
| Victoria | 4,791 | +0.410 | +0.350 | 703 | -66 |
| Tasmania | 1,787 | +0.352 | +0.333 | 758 | +71 |
| South Australia | 582 | +0.244 | +0.287 | 789 | -120 |
| Queensland | 3,336 | +0.261 | +0.136 | 676 | -289 |

Holding out a whole state costs roughly 0.10 R² against merely holding out a farm — that is the
price of extrapolating to a new region. **Queensland is the warning**: R² falls to
+0.136 with a bias of
-289 kg DM/ha when no Queensland farm is in
training, i.e. the model systematically *under*-predicts subtropical pasture it has never seen.
Apply it outside the fitted regions with a local check, not on faith.

### Compositional variant: a null

Fitting `GREEN_TSDM` and `DRY_TSDM` separately and summing them gives
R² +0.436 against
+0.434 for predicting the total directly — no
material difference. Mirroring CIBO's internal decomposition does not help; reported because it
was pre-specified, not because it worked.

## 10. Is per-pixel output defensible? (measured, not assumed)

`validate_scale.py`, on 150 paddock-scenes over 25 real
paddocks that have a CIBO label. Three quantities compared:

| comparison | r | RMSE | bias |
|---|---|---|---|
| mean of f(pixels) **vs** f(mean reflectance) | **0.919** | 243 | +16 |
| f(mean reflectance) **vs** CIBO — *the trained operation* | 0.808 | 534 | -12 |
| mean of f(pixels) **vs** CIBO | 0.664 | 666 | +3 |

**Verdict: per-pixel prediction averages back up acceptably, but is not free.** Averaging
per-pixel predictions tracks the trained operation at r = 0.92,
with a median relative gap of **+4.0%** (IQR
-5.3% to +11.4%) — so the non-linearity cost is
a few percent, not a factor. But agreement with CIBO degrades from r = 0.81
to r = 0.66 when you go via pixels, so **if you want a paddock number,
average the reflectance and predict once — do not predict per pixel and average.**

**Within-paddock spread**: the per-pixel predictions have a median SD of
**314 kg DM/ha, or 20%
of the paddock mean**. That is the quantity a shelterbelt-distance analysis actually consumes. It
is of a plausible magnitude for real within-paddock heterogeneity, but **nothing in the training
data can confirm how much of it is real**: CIBO's label is an 80 m zonal mean, so no pixel-level
truth exists to check it against. Treat within-paddock pattern as a relative index, and remember
that canopy-adjacent pixels also carry the cast-shadow artefact from
`[[agriwebb-shadow-distance-pilot]]`.

## 11. The EVI → biomass calibration, answered

`evi_calibration.py`, 34,137 rows over 90 farms, farm-held-out, random forest:

| target | EVI alone | all ten bands |
|---|---|---|
| **total TSDM** | R² = **-0.284** (RMSE 1013) | R² = +0.406 (RMSE 689) |
| green TSDM | R² = +0.206 | R² = +0.623 |
| **dry (senesced) TSDM** | R² = **-0.041** | R² = +0.495 |

This is the mechanism, measured. EVI carries **some** signal for green biomass
(R² 0.21) and **none whatsoever** for senesced
biomass (R² -0.041 — worse than predicting the
mean). Since CIBO's total is exactly green + dry, an EVI-only calibration is missing one of the two
terms entirely, and lands at R² -0.284 on the total.

`evi_tsdm_calibration_curve.csv` holds the binned empirical curve if a crude lookup is genuinely
wanted. **Read its p10/p90 columns before using it**: at EVI 0.275 the middle 80% of paddocks span
723–2,816 kg DM/ha. The curve's median rises monotonically with EVI (1,135 → 2,682 kg DM/ha from
EVI 0.075 to 0.875), so EVI orders paddocks sensibly — it just cannot put a number on one.

**Recommendation for the shelterbelts work:** use the ten-band model, not an EVI calibration.
`classifications/sentinel_nci.py` already loads exactly these ten bands in this order, so the
integration is `predict_tsdm_from_dataset(ds)` — one line, no band mapping. (And see
[[shelterbelts-evi-unscaled]]: that repo's EVI is computed on raw DNs without the /10000 rescale,
so it is not even on the same scale as the EVI used here.)

## 12. Artefacts

| file | what it is |
|---|---|
| `output/experiment/models/cibo_emulator_mean_tsdm.joblib` | **the model**, with band order / scaling / score metadata |
| `output/experiment/data/biomass_model_results.json` | every model × feature set, both splits, LOSO, per-state |
| `output/experiment/data/biomass_training_table.parquet` | the 34,138-row training table |
| `output/experiment/data/biomass_oof_mean_tsdm.parquet` | held-out predictions per scene, for your own error analysis |
| `output/experiment/data/biomass_scale_validation.{json,parquet}` | the pixel-vs-paddock measurement behind §10 |
| `output/experiment/data/evi_tsdm_calibration_curve.csv` | binned EVI → TSDM with p10/p90 spread |
| `output/experiment/data/evi_calibration_summary.json` | EVI vs ten-band, split by green/dry component |
| `output/experiment/data/biomass_training_paddocks.gpkg` | the 489 selected paddocks |
| `output/experiment/figures/fig1_heldout_scatter.png` | predicted vs CIBO, per scene and per paddock-month |
| `output/experiment/figures/fig2_split_protocol.png` | how much a random split flatters each model |
| `output/experiment/figures/fig4_by_state.png` | per-state, farm-held-out vs whole-state-held-out |
| `output/experiment/figures/fig5_scale_validation.png` | mean-of-pixels vs predict-from-mean |
| `output/experiment/figures/fig6_evi_calibration.png` | the EVI curve with its spread, and the green/dry split |

There is no `fig3_feature_importance.png`: the selected model is a histogram gradient booster,
which exposes no `feature_importances_`. The ablation table in §9 answers the same question more
directly anyway — it measures what happens when bands are actually removed, rather than how often
a split used them.

Scripts live in `src/agriwebb/biomass/`; PBS wrappers in `pbs_scripts/` (`extract_s2_biomass*.pbs`,
`train_biomass_model.pbs`, `biomass_post_training.pbs`).
