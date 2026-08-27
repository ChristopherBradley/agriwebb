#!/usr/bin/env python3
"""
Assemble the analysis table and run the Block 0 sanity gates (R003).

WHY PROPERTY CLUSTERS EXIST. `farm_id` in the geopackage is populated ONLY for the 2,333 paddocks
that recorded a death -- it was carried through the death join, not the paddock export. The raw
`beta_records_<date>.csv` that carries FARM_ID for every paddock is not synced to gadi. Fitting
farm fixed effects on the paddocks that have a farm id would mean selecting on the outcome, which
would bias everything downstream. So the grouping is recovered spatially: paddocks of one property
are contiguous, and DBSCAN on equal-area centroids reconstructs them. B0.3 validates that against
the 2,333 paddocks whose true farm IS known, and the run halts if it does not hold up.

Outputs
-------
output/experiment/data/analysis_table.parquet   one row per paddock, all covariates + flags
output/experiment/data/features.gpkg            same, with geometry, for QGIS
output/experiment/data/diagnostics.json         Block 0 gate results
"""
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN
from sklearn.metrics import (adjusted_rand_score, completeness_score,
                             homogeneity_score)

GPKG = "/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb/deaths_2026-08-26_SENSITIVE.gpkg"
MOB_CSV = ("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb/"
           "deaths_attributed_mob_2026-08-26_SENSITIVE.csv")
DATA = Path("output/experiment/data")
EQUAL_AREA = "EPSG:3577"
PIXEL_M = 1.1943285669558463          # CHM v2 nominal pixel size in EPSG:3857 units
HOMOGENEITY_GATE = 0.90               # pre-registered in EXPERIMENT_PLAN.md B0.3

# Conservative bookkeeping-artefact patterns. NOTE: the specific phrases quoted in
# LIVESTOCK_DEATHS.md ("Historic Culls cleanup", "THESE ANIMALS WHERE DUPLICATES", "Couldnt get
# them off the system") do NOT occur in the attributed CSV that is on gadi -- they came from a
# wider record set held locally. What follows matches only what is actually present here, so the
# excluded head count is much smaller than the 2,019 the scoping doc reports. R028 is therefore a
# weaker test than planned, and the result section says so.
BOOKKEEPING = r"reconcil|fixing up numbers|miscount|missing/misc"


def property_clusters(gdf, eps_m):
    xy = np.c_[gdf.geometry.centroid.x, gdf.geometry.centroid.y]
    return DBSCAN(eps=eps_m, min_samples=1).fit_predict(xy)


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    diag = {}

    g = gpd.read_file(GPKG, layer="paddock_deaths")
    diag["n_paddocks_total"] = int(len(g))

    # ---- B0.5 coverage: the only paddocks outside tile coverage should be the non-Australian ones
    ga = g.to_crs(EQUAL_AREA)
    aus = g["LONGITUDE"] > 110
    diag["n_non_australian"] = int((~aus).sum())
    diag["deaths_non_australian"] = int(g.loc[~aus, "deaths_head"].sum())

    g = g[aus].reset_index(drop=True)
    ga = ga[aus.values].reset_index(drop=True)
    diag["n_australian"] = int(len(g))

    # ---- B0.3 property clusters + validation against the 2,333 known farm ids
    clu = {}
    for eps in (1000, 3000, 8000):
        lab = property_clusters(ga, eps)
        g[f"cluster_{eps//1000}km"] = lab
        known = g["farm_id"].notna().values
        clu[f"eps_{eps}m"] = {
            "n_clusters": int(len(set(lab))),
            "ARI": float(adjusted_rand_score(g["farm_id"][known], lab[known])),
            "homogeneity": float(homogeneity_score(g["farm_id"][known], lab[known])),
            "completeness": float(completeness_score(g["farm_id"][known], lab[known])),
        }
    g["property"] = g["cluster_3km"]
    diag["B0_3_property_clusters"] = clu
    diag["B0_3_gate"] = {
        "metric": "homogeneity at eps=3000m", "value": clu["eps_3000m"]["homogeneity"],
        "threshold": HOMOGENEITY_GATE,
        "PASS": bool(clu["eps_3000m"]["homogeneity"] >= HOMOGENEITY_GATE),
    }

    # ---- B0.4 the offset must reproduce the published rate
    r = np.where(g["animal_days"] > 0, 1000 * g["deaths_head"] / g["animal_days"].replace(0, np.nan), 0)
    ok = np.allclose(np.nan_to_num(r), np.nan_to_num(g["deaths_per_1000_animal_days"].values), atol=1e-6)
    diag["B0_4_offset_identity"] = {"PASS": bool(ok)}

    # ---- canopy metrics from the extractor
    for tag, pref in (("canopy_height_v2_interior", "in"), ("canopy_height_v2_buf100m", "buf")):
        f = DATA / f"cover_{tag}.csv"
        if not f.exists():
            raise SystemExit(f"missing {f} -- run extract_zonal_layer.py first")
        c = pd.read_csv(f).rename(columns=lambda x: x if x == "PADDOCK_ID" else f"{pref}_{x}")
        g = g.merge(c, on="PADDOCK_ID", how="left")

    # ---- B0.1 / B0.2 area agreement. Pixel ground area shrinks by cos^2(lat) relative to its
    # EPSG:3857 nominal size; without that correction this check fails by ~35% at -35 deg.
    px_area = PIXEL_M**2 * np.cos(np.radians(g["LATITUDE"]))**2
    g["est_ha_from_px"] = g["in_px_total"] * px_area / 1e4
    ratio = (g["est_ha_from_px"] / g["area_ha"]).replace([np.inf, -np.inf], np.nan)
    diag["B0_1_area_agreement"] = {
        "median_ratio": float(ratio.median()), "p05": float(ratio.quantile(0.05)),
        "p95": float(ratio.quantile(0.95)),
        "PASS": bool(abs(ratio.median() - 1) < 0.02),
    }
    multi = g["in_px_total"].notna() & (ratio.sub(1).abs() > 0.05)
    diag["B0_2_paddocks_off_by_gt5pct"] = int(multi.sum())

    # ---- bookkeeping-artefact-excluded death counts (R028)
    mob = pd.read_csv(MOB_CSV)
    txt = mob["FATE_DETAILS"].fillna("").str.lower()
    art = txt.str.contains(BOOKKEEPING, regex=True, na=False)
    diag["R028_bookkeeping"] = {
        "records": int(art.sum()), "head": int(mob.loc[art, "HEAD_COUNT"].sum()),
        "note": "far smaller than LIVESTOCK_DEATHS.md's 2,019 head -- see BOOKKEEPING comment",
    }
    clean = (mob.loc[~art].groupby("PADDOCK_ID")["HEAD_COUNT"].sum()
             .rename("deaths_head_clean").reset_index())
    g = g.merge(clean, on="PADDOCK_ID", how="left")
    g["deaths_head_clean"] = g["deaths_head_clean"].fillna(0).astype(int)

    # ---- covariates
    g["log_area"] = np.log(g["area_ha"].clip(lower=1e-3))
    g["stocking"] = g["animal_days"] / g["area_ha"].clip(lower=1e-3)
    g["log_stocking"] = np.log1p(g["stocking"])
    per = ga.geometry.length.values          # equal-area metres
    g["perim_area_ratio"] = per / (g["area_ha"].values * 1e4).clip(min=1.0)
    g["log_par"] = np.log(g["perim_area_ratio"].clip(lower=1e-9))
    g["species"] = g["MAIN_SPECIES"].fillna("Unknown")
    g["species_pure"] = np.where(g["ALL_SPECIES"].fillna("") == g["species"], g["species"], "Mixed")
    g["cover"] = g["in_cover_2m"]            # primary exposure
    g["cover_buf"] = g["buf_cover_2m"]
    g["cover_pp10"] = g["cover"] * 10        # so a coefficient reads as "per +10 percentage points"

    # ---- analysis sample flags
    g["is_grazing"] = g["PASTURE_STATE"].eq("Grazing")
    g["is_confined"] = g["PASTURE_STATE"].isin(["Yard", "Feedlot", "Laneway", "Pen"])
    for thr in (1_000, 10_000, 50_000):
        g[f"exp_ge_{thr}"] = g["animal_days"] >= thr
    g["in_analysis"] = g["is_grazing"] & g["exp_ge_10000"] & g["cover"].notna()
    diag["analysis_sample"] = {
        "n": int(g["in_analysis"].sum()),
        "n_properties": int(g.loc[g["in_analysis"], "property"].nunique()),
        "deaths_head": int(g.loc[g["in_analysis"], "deaths_head"].sum()),
        "animal_days": int(g.loc[g["in_analysis"], "animal_days"].sum()),
        "pct_zero_death": float((g.loc[g["in_analysis"], "deaths_head"] == 0).mean()),
    }
    diag["negative_control_sample_n"] = int((g["is_confined"] & g["exp_ge_10000"]
                                             & g["cover"].notna()).sum())

    g.drop(columns="geometry").to_parquet(DATA / "analysis_table.parquet", index=False)
    g.to_file(DATA / "features.gpkg", driver="GPKG", layer="paddocks")
    (DATA / "diagnostics.json").write_text(json.dumps(diag, indent=2))
    print(json.dumps(diag, indent=2))
    if not diag["B0_3_gate"]["PASS"]:
        raise SystemExit("B0.3 GATE FAILED -- halt per EXPERIMENT_PLAN.md Risks")


if __name__ == "__main__":
    main()
