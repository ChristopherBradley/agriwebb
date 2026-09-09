# Experiment Log — Revision 3 (directional shelter exposure)

- Started: 2026-09-02T19:50:00+10:00
- Track: B (spatial / GIScience — no ML/DL component; no GPU work in this revision)
- Plan: output/EXPERIMENT_PLAN.md (Revision 3 addendum)
- Tracker: output/EXPERIMENT_TRACKER.md (Revision 3 section, R020-R029)
- Environment: conda env `/g/data/xe2/cb8590/miniconda/envs/shelterbelts` (rasterio/geopandas/rioxarray), gadi login node for cheap/interactive steps, PBS (`normal` queue, project `xe2`) for anything memory/CPU-heavy, following this project's established smoke-test-first practice.

## Step 0: GPU check
Not applicable — Track B, no ML/DL component anywhere in this revision (directional raster zonal
extraction + PPML econometric regression, both CPU-bound). `LOCAL_GPU=none` recorded for
completeness; no fallback needed since nothing routes to GPU.

## Step 0.1: Track classification
Track B (spatial/GIScience). Deviating from the skill's default B4 routing (`spatial-analysis` skill
for method execution): this project's existing pipeline (Block 0/1, shadow-distance pilot) already
implements its own bespoke PPML/paddock-FE estimator and custom per-pixel geometric diagnostics
rather than generic PySAL/ESDA calls — continuing that established, already-reviewed pattern for
consistency rather than switching frameworks mid-project. Will invoke `spatial-analysis` if a generic
diagnostic (e.g. Moran's I on residuals) turns out to be warranted later.
