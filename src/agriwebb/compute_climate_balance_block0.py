#!/usr/bin/env python3
"""
Block 0 follow-up: builds the monthly property-level water-balance (P - PET) series that
EXPERIMENT_PLAN.md's "SILO SPEI-3/6 (already local)" claim (line 108) assumed already existed.
It didn't -- only raw daily SILO rainfall/temperature is local
(aw_paddocks_climate_2026-08-26.csv), with no PET/evap/radiation columns despite the schema-map
memory listing them (that memory describes the Snowflake view's full column list, not what this
particular local CSV pull actually selected). See [[verify-load-bearing-facts]].

PET method: Hargreaves (1985), temperature-only -- the only method the locally available columns
(MAX_TEMP, MIN_TEMP, no humidity/radiation/wind) support:
    PET = 0.0023 * Ra * (Tmean + 17.8) * sqrt(Tmax - Tmin)
Ra (extraterrestrial radiation, mm/day water-equivalent) from paddock latitude + day-of-year via
the standard FAO-56 formula. Latitude comes from beta_records_2026-08-26.csv (LATITUDE column).

Join key (verified against a 500k-row sample before running full file, since this project has
already been bitten twice by ID-encoding mismatches):
    aw_paddocks_climate.PADDOCK_ID / FARM_ID  ==  beta_records.ENCRYPTED_PADDOCK_ID / ENCRYPTED_FARM_ID
(both lowercase hex; NOT the plain-UUID PADDOCK_ID/FARM_ID columns in beta_records).

Aggregates to property (FARM_ID) x calendar-month, matching EXPERIMENT_PLAN's "per property" SPEI
framing (R013 placebo). Output is the water balance only -- SPEI-3/6 itself (distribution fit +
standardization) is a separate step once this output's completeness/gap structure is inspected.
"""
import numpy as np
import pandas as pd

CLIMATE_CSV = "/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb/aw_paddocks_climate_2026-08-26.csv"
BETA_RECORDS = "/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_records_2026-08-26.csv"
OUT = "output/experiment/data/farm_monthly_climate_balance.parquet"

CHUNKSIZE = 5_000_000


def extraterrestrial_radiation_mm(lat_deg, doy):
    """FAO-56 Ra in mm/day water-equivalent (Allen et al. 1998, eq. 21-25)."""
    lat_rad = np.radians(lat_deg)
    dr = 1 + 0.033 * np.cos(2 * np.pi * doy / 365)
    decl = 0.409 * np.sin(2 * np.pi * doy / 365 - 1.39)
    ws_arg = np.clip(-np.tan(lat_rad) * np.tan(decl), -1, 1)
    ws = np.arccos(ws_arg)
    ra_mj = (24 * 60 / np.pi) * 0.0820 * dr * (
        ws * np.sin(lat_rad) * np.sin(decl) + np.cos(lat_rad) * np.cos(decl) * np.sin(ws))
    return ra_mj * 0.408  # MJ/m2/day -> mm/day water-equivalent


def main():
    beta = pd.read_csv(BETA_RECORDS)
    padid_to_lat = dict(zip(beta["ENCRYPTED_PADDOCK_ID"].str.lower(), beta["LATITUDE"]))
    beta_padids = set(padid_to_lat.keys())
    print(f"{len(beta_padids)} beta paddock IDs with latitude loaded")

    # Per-(FARM_ID, DATE) partial sums, carried as (sum, n_paddocks) rather than an early mean --
    # a farm's paddock rows for one date are NOT guaranteed to land in a single chunk (the raw
    # file isn't sorted by farm), so an early per-chunk mean would still double-count farm-days
    # split across chunks once chunk results are combined. Only sum/count survive a correct merge.
    daily_parts = []
    total_rows = 0
    kept_rows = 0
    reader = pd.read_csv(CLIMATE_CSV, chunksize=CHUNKSIZE,
                          usecols=["FARM_ID", "PADDOCK_ID", "DATE", "DAILY_RAIN", "MAX_TEMP", "MIN_TEMP"])
    for i, chunk in enumerate(reader):
        total_rows += len(chunk)
        chunk = chunk[chunk["PADDOCK_ID"].isin(beta_padids)].copy()
        kept_rows += len(chunk)
        if chunk.empty:
            print(f"  chunk {i}: 0/{CHUNKSIZE:,} rows kept (running total {kept_rows:,}/{total_rows:,})")
            continue

        chunk["lat"] = chunk["PADDOCK_ID"].map(padid_to_lat)
        chunk["DATE"] = pd.to_datetime(chunk["DATE"])
        chunk["doy"] = chunk["DATE"].dt.dayofyear
        tmean = (chunk["MAX_TEMP"] + chunk["MIN_TEMP"]) / 2
        trange = np.clip(chunk["MAX_TEMP"] - chunk["MIN_TEMP"], 0, None)
        ra = extraterrestrial_radiation_mm(chunk["lat"], chunk["doy"])
        chunk["pet_mm"] = 0.0023 * ra * (tmean + 17.8) * np.sqrt(trange)

        d = chunk.groupby(["FARM_ID", "DATE"]).agg(
            sum_rain_mm=("DAILY_RAIN", "sum"),
            sum_pet_mm=("pet_mm", "sum"),
            n_paddocks=("DATE", "count"),
        ).reset_index()
        daily_parts.append(d)
        print(f"  chunk {i}: {len(chunk):,}/{CHUNKSIZE:,} rows kept (running total {kept_rows:,}/{total_rows:,})")

    print(f"\nTotal rows scanned: {total_rows:,}; kept (beta paddocks): {kept_rows:,}")

    daily_all = pd.concat(daily_parts, ignore_index=True)
    daily = daily_all.groupby(["FARM_ID", "DATE"]).agg(
        sum_rain_mm=("sum_rain_mm", "sum"),
        sum_pet_mm=("sum_pet_mm", "sum"),
        n_paddocks=("n_paddocks", "sum"),
    ).reset_index()
    # True farm-day value: mean across that farm's paddocks reporting that date, now correctly
    # merged across every chunk their rows happened to fall in.
    daily["rain_mm"] = daily["sum_rain_mm"] / daily["n_paddocks"]
    daily["pet_mm"] = daily["sum_pet_mm"] / daily["n_paddocks"]
    daily["year"] = daily["DATE"].dt.year
    daily["month"] = daily["DATE"].dt.month

    farm_monthly = daily.groupby(["FARM_ID", "year", "month"]).agg(
        sum_rain_mm=("rain_mm", "sum"),
        sum_pet_mm=("pet_mm", "sum"),
        n_days=("DATE", "count"),
    ).reset_index()
    farm_monthly["balance_mm"] = farm_monthly["sum_rain_mm"] - farm_monthly["sum_pet_mm"]
    farm_monthly = farm_monthly.sort_values(["FARM_ID", "year", "month"]).reset_index(drop=True)

    farm_monthly.to_parquet(OUT, index=False)
    print(f"\nWrote {len(farm_monthly):,} farm-months for {farm_monthly['FARM_ID'].nunique()} "
          f"properties -> {OUT}")
    ym_int = farm_monthly["year"] * 12 + farm_monthly["month"]
    first, last = farm_monthly.loc[ym_int.idxmin()], farm_monthly.loc[ym_int.idxmax()]
    print(f"Date range: {first['year']:.0f}-{first['month']:02.0f} to "
          f"{last['year']:.0f}-{last['month']:02.0f}")
    print("n_days per farm-month summary (should be <=31):")
    print(farm_monthly["n_days"].describe())
    print("n_paddocks per farm-day summary (paddocks/farm reporting on a given day):")
    print(daily["n_paddocks"].describe())


if __name__ == "__main__":
    main()
