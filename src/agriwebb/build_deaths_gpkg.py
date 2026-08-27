#!/usr/bin/env python3
"""
Build a QGIS-viewable geopackage of paddock boundaries carrying mortality rate and exposure,
so the spatial distribution can be eyeballed before any tree-cover comparison is run.

THE ID TRAP THIS SCRIPT EXISTS TO ABSORB. There are TWO paddock identifiers in this data and
they do not interoperate:
  - `PADDOCK_ID`            raw UUID  (cd1b7691-75de-...)  -- what paddocks.gpkg is keyed on
  - `ENCRYPTED_PADDOCK_ID`  64-hex    (3f6e0a026b73...)    -- what the livestock views expose
Deaths and occupancy spans are only ever available against the ENCRYPTED id, so `paddocks.gpkg`
will silently join to ZERO death rows. `beta_records_<date>.csv` carries both columns and is the
only bridge between them; it also carries WKT directly, which is what this script uses.

Geometry comes from beta_records rather than paddocks.gpkg for that reason. ~150 of the ~7,200
paddocks have no WKT recorded; those are written to a second point layer from LATITUDE/LONGITUDE
rather than dropped, so the sample never shrinks without it being visible on the map.

    python3 build_deaths_gpkg.py --date 2026-08-26
"""
import argparse
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely import wkt

REPO = Path(__file__).resolve().parents[2]
RAW = REPO / "data" / "raw" / "agriwebb"
DERIVED = REPO / "data" / "derived" / "agriwebb"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--date", default="2026-08-26")
    args = p.parse_args()

    deaths = pd.read_csv(DERIVED / f"deaths_per_paddock_{args.date}_SENSITIVE.csv")
    beta = pd.read_csv(RAW / f"beta_records_{args.date}.csv")

    # One row per paddock: a paddock can appear repeatedly in beta_records, and the crop/pasture
    # columns are the paddock's CURRENT state, so any of its rows carries the same geometry.
    geo = (beta.dropna(subset=["ENCRYPTED_PADDOCK_ID"])
                .drop_duplicates(subset=["ENCRYPTED_PADDOCK_ID"])
                [["ENCRYPTED_PADDOCK_ID", "PADDOCK_ID", "TITLE", "PASTURE_STATE", "CROP_TYPE",
                  "LATITUDE", "LONGITUDE", "WKT"]])

    df = deaths.merge(geo, left_on="PADDOCK_ID", right_on="ENCRYPTED_PADDOCK_ID",
                      how="left", suffixes=("", "_raw"))
    # Keep the raw UUID under a name that says what it is -- it is the key back to paddocks.gpkg.
    df = df.rename(columns={"PADDOCK_ID_raw": "PADDOCK_UUID"})

    species_csv = RAW / f"paddock_species_{args.date}.csv"
    if species_csv.exists():
        sp = pd.read_csv(species_csv)
        # A paddock can carry several species; label it by whichever contributed most head-days.
        top = (sp.sort_values("HEAD_DAYS", ascending=False)
                 .drop_duplicates(subset=["PADDOCK_ID"])[["PADDOCK_ID", "SPECIES"]]
                 .rename(columns={"SPECIES": "MAIN_SPECIES"}))
        allsp = (sp.groupby("PADDOCK_ID")["SPECIES"]
                   .apply(lambda s: "|".join(sorted(set(s.dropna())))).rename("ALL_SPECIES"))
        df = df.merge(top, on="PADDOCK_ID", how="left").merge(allsp, on="PADDOCK_ID", how="left")
        print(f"species attached for {df['MAIN_SPECIES'].notna().sum()} paddocks")
    else:
        print(f"NOTE: {species_csv.name} not found -- writing without species")

    has_wkt = df["WKT"].notna()
    polys = df[has_wkt].copy()
    gdf = gpd.GeoDataFrame(polys.drop(columns=["WKT"]),
                           geometry=polys["WKT"].apply(wkt.loads), crs="EPSG:4326")
    # Area lets rate be read against paddock size, an obvious confounder with tree cover.
    gdf["area_ha"] = gdf.to_crs("EPSG:3577").area / 10_000

    out = DERIVED / f"deaths_{args.date}_SENSITIVE.gpkg"
    gdf.to_file(out, driver="GPKG", layer="paddock_deaths")
    print(f"{len(gdf)} paddock polygons -> {out}")

    nogeom = df[~has_wkt].dropna(subset=["LATITUDE", "LONGITUDE"])
    if len(nogeom):
        pts = gpd.GeoDataFrame(nogeom.drop(columns=["WKT"]),
                               geometry=gpd.points_from_xy(nogeom["LONGITUDE"], nogeom["LATITUDE"]),
                               crs="EPSG:4326")
        pts.to_file(out, driver="GPKG", layer="paddock_deaths_no_boundary")
        print(f"{len(pts)} paddocks without a boundary -> layer 'paddock_deaths_no_boundary'")

    with_deaths = gdf[gdf["deaths_head"] > 0]
    print(f"\npaddocks with >=1 attributed death: {len(with_deaths)}")
    print(f"median area: {gdf['area_ha'].median():.0f} ha")
    print("deaths_per_1000_animal_days:")
    print(with_deaths["deaths_per_1000_animal_days"].describe())


if __name__ == "__main__":
    main()
