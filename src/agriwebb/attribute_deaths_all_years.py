#!/usr/bin/env python3
"""
Same as attribute_deaths_to_paddocks_corrected.py + attribute_deaths_iam_and_overlap.py, but with
the 2021-2026 year filter removed entirely. That filter was a representativeness choice for the
archived shelter-vs-tree-cover regression (avoid an early, non-random slice of farms skewing a
panel model) -- it has no bearing on whether a death can be attributed to a paddock, which is all
this pipeline is being used for now. Geometry is still required to plot a polygon, but a paddock
lacking a WKT boundary still counts as "attributed" -- it just lands in the point-layer fallback,
same as build_deaths_gpkg.py's original design.

    python3 attribute_deaths_all_years.py
"""
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely import wkt

RAW = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb")
DERIVED = Path("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb")
DATE = "2026-08-26"


def load_spans():
    load = pd.read_csv(
        RAW / f"paddock_load_histories_{DATE}.csv",
        dtype={
            "FARM_ID": "string", "PADDOCK_ID": "string", "LIVESTOCK_ID": "string",
            "LIVESTOCK_TYPE": "category", "HEAD_COUNT": "float64", "DAY_COUNT": "float64",
        },
    )
    for c in ("START_DATE", "END_DATE"):
        load[c] = pd.to_datetime(load[c].str.slice(0, 19))
    load["S"] = load["START_DATE"].dt.normalize()
    load["E"] = load["END_DATE"].dt.normalize().fillna(pd.Timestamp("2099-01-01"))
    return load


def attribute(deaths, spans, id_col, livestock_type):
    L = spans[spans["LIVESTOCK_TYPE"] == livestock_type][["LIVESTOCK_ID", "PADDOCK_ID", "S", "E"]]
    d = deaths.copy()
    d["D"] = d["OBSERVATION_DATE"].dt.normalize()
    m = d.merge(L, left_on=id_col, right_on="LIVESTOCK_ID", how="left")
    hit = m[(m["D"] >= m["S"]) & (m["D"] <= m["E"])]
    return hit.drop_duplicates(subset=["RECORD_ID"])


def per_paddock(hit):
    if "HEAD_COUNT" not in hit.columns:
        hit = hit.copy()
        hit["HEAD_COUNT"] = 1  # DEATH_RECORD_IAM: one record IS one animal
    return (hit.groupby("PADDOCK_ID")
               .agg(deaths_head=("HEAD_COUNT", "sum"),
                    death_records=("RECORD_ID", "nunique"),
                    farm_id=("FARM_ID", "first")))


def main():
    DERIVED.mkdir(parents=True, exist_ok=True)

    mob_raw = pd.read_csv(RAW / f"death_records_mob_{DATE}.csv", parse_dates=["OBSERVATION_DATE"])
    iam_raw = pd.read_csv(RAW / f"death_records_iam_{DATE}.csv", parse_dates=["OBSERVATION_DATE"])
    mob = mob_raw.drop_duplicates(subset=["RECORD_ID"])
    iam = iam_raw.drop_duplicates(subset=["RECORD_ID"])

    print("loading paddock_load_histories (2.66M rows)...", flush=True)
    spans = load_spans()

    hit_mob = attribute(mob, spans, "ID_MOB", "mob")
    hit_iam = attribute(iam, spans, "ID_IAM", "iam")
    print(f"\nmob: attributed {len(hit_mob)}/{len(mob)} ({len(hit_mob)/len(mob):.1%}), "
          f"{hit_mob['PADDOCK_ID'].nunique()} paddocks, ALL YEARS, geometry not required")
    print(f"iam: attributed {len(hit_iam)}/{len(iam)} ({len(hit_iam)/len(iam):.1%}), "
          f"{hit_iam['PADDOCK_ID'].nunique()} paddocks, ALL YEARS, geometry not required")

    mob_pp = per_paddock(hit_mob).rename(
        columns={"deaths_head": "deaths_head_mob", "death_records": "death_records_mob"})
    iam_pp = per_paddock(hit_iam).rename(
        columns={"deaths_head": "deaths_head_iam", "death_records": "death_records_iam"})

    # exposure: ALL years, no restriction, matching the death-side change
    ex = spans.copy()
    ex["animal_days"] = ex["HEAD_COUNT"] * ex["DAY_COUNT"].clip(lower=0)
    exposure = ex.groupby("PADDOCK_ID").agg(animal_days=("animal_days", "sum"))

    out = exposure.join(mob_pp[["deaths_head_mob", "death_records_mob"]], how="left")
    out = out.join(iam_pp[["deaths_head_iam", "death_records_iam"]], how="left")
    for c in ("deaths_head_mob", "death_records_mob", "deaths_head_iam", "death_records_iam"):
        out[c] = out[c].fillna(0).astype(int)
    out["deaths_head"] = out["deaths_head_mob"] + out["deaths_head_iam"]
    out["death_records"] = out["death_records_mob"] + out["death_records_iam"]
    out["deaths_per_1000_animal_days"] = (
        out["deaths_head"] / out["animal_days"].where(out["animal_days"] > 0) * 1000)
    out_path = DERIVED / f"deaths_per_paddock_{DATE}_allyears_SENSITIVE.csv"
    out.to_csv(out_path)
    print(f"\nper-paddock (mob+iam combined, all years, all occupancy paddocks): "
          f"{len(out)} paddocks -> {out_path}")
    print(f"  with >=1 attributed death (mob or iam): {(out['deaths_head'] > 0).sum()}")
    print(f"  with >=1 mob death: {(out['deaths_head_mob'] > 0).sum()}")
    print(f"  with >=1 iam death: {(out['deaths_head_iam'] > 0).sum()}")

    # paddock-universe breakdown against paddocks.gpkg
    total_gpkg = gpd.read_file(RAW / "paddocks.gpkg", layer="PADDOCK_ID", ignore_geometry=True)
    total_all = len(total_gpkg)
    occupancy_paddocks = set(spans["PADDOCK_ID"].unique())

    mob_set = set(mob_pp.index)
    iam_set = set(iam_pp.index)
    both = mob_set & iam_set
    iam_only = iam_set - mob_set
    union = mob_set | iam_set
    zero = occupancy_paddocks - union
    no_join = total_all - len(occupancy_paddocks)

    print("\n=== ALL-YEARS paddock breakdown ===")
    print(f"total beta paddocks (paddocks.gpkg): {total_all}")
    print(f"never in PADDOCK_LOAD_HISTORIES: {no_join}")
    print(f"occupancy universe: {len(occupancy_paddocks)}")
    print(f"mob-attributed: {len(mob_set)}")
    print(f"iam-attributed: {len(iam_set)}")
    print(f"both: {len(both)}")
    print(f"iam only: {len(iam_only)}")
    print(f"union: {len(union)}")
    print(f"zero (occupancy but no death either stream): {len(zero)}")
    print(f"check: {len(mob_set)} + {len(iam_only)} + {len(zero)} + {no_join} = "
          f"{len(mob_set) + len(iam_only) + len(zero) + no_join} (should be {total_all})")

    # rebuild gpkg
    beta = pd.read_csv(RAW / f"beta_records_{DATE}.csv")
    geo = (beta.dropna(subset=["ENCRYPTED_PADDOCK_ID"])
                .drop_duplicates(subset=["ENCRYPTED_PADDOCK_ID"])
                [["ENCRYPTED_PADDOCK_ID", "PADDOCK_ID", "TITLE", "PASTURE_STATE", "CROP_TYPE",
                  "LATITUDE", "LONGITUDE", "WKT"]])
    df = out.reset_index().merge(geo, left_on="PADDOCK_ID", right_on="ENCRYPTED_PADDOCK_ID",
                                  how="left", suffixes=("", "_raw"))
    df = df.rename(columns={"PADDOCK_ID_raw": "PADDOCK_UUID"})

    has_wkt = df["WKT"].notna()
    polys = df[has_wkt].copy()
    gdf = gpd.GeoDataFrame(polys.drop(columns=["WKT"]),
                           geometry=polys["WKT"].apply(wkt.loads), crs="EPSG:4326")
    gdf["area_ha"] = gdf.to_crs("EPSG:3577").area / 10_000

    out_gpkg = DERIVED / f"deaths_{DATE}_allyears_SENSITIVE.gpkg"
    gdf.to_file(out_gpkg, driver="GPKG", layer="paddock_deaths")
    print(f"\n{len(gdf)} polygons -> {out_gpkg}")

    nogeom = df[~has_wkt].dropna(subset=["LATITUDE", "LONGITUDE"])
    if len(nogeom):
        pts = gpd.GeoDataFrame(nogeom.drop(columns=["WKT"]),
                               geometry=gpd.points_from_xy(nogeom["LONGITUDE"], nogeom["LATITUDE"]),
                               crs="EPSG:4326")
        pts.to_file(out_gpkg, driver="GPKG", layer="paddock_deaths_no_boundary")
        print(f"{len(pts)} points -> layer paddock_deaths_no_boundary")

    out_min1 = DERIVED / f"deaths_{DATE}_allyears_min1death_SENSITIVE.gpkg"
    gdf_f = gdf[gdf["deaths_head"] > 0].copy()
    gdf_f.to_file(out_min1, driver="GPKG", layer="paddock_deaths")
    print(f"\nfiltered (deaths_head>0): {len(gdf)} -> {len(gdf_f)} polygons -> {out_min1}")
    if len(nogeom):
        pts_f = pts[pts["deaths_head"] > 0].copy()
        pts_f.to_file(out_min1, driver="GPKG", layer="paddock_deaths_no_boundary")
        print(f"filtered: {len(pts)} -> {len(pts_f)} points")


if __name__ == "__main__":
    main()
