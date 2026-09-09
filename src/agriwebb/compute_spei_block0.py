#!/usr/bin/env python3
"""
Block 0 follow-up: fits SPEI-3/6 per property from output/experiment/data/
farm_monthly_climate_balance.parquet (built by compute_climate_balance_block0.py).

IMPORTANT CALIBRATION-BASELINE CAVEAT: standard SPEI methodology (Vicente-Serrano et al. 2010)
calibrates its per-calendar-month distribution against a multi-decade climatology. This project's
per-paddock climate pull only goes back to when each property was onboarded to AgriWebb -- the
longest available property series here is ~63 months (2021-01 to 2026-03), not 30 years. SPEI
computed here is therefore a within-sample water-balance anomaly relative to each property's own
short observed window, not a true climatological drought index. This is a real limitation, not an
implementation bug -- flag it wherever this SPEI is used (B0.3, B1's anchor spec, R013's
randomization inference), see output/EXPERIMENT_PLAN.md and EXPERIMENT_TRACKER.md.

Properties with an interior gap in their monthly series are excluded (7/110, per
b0_gap_diagnostic) rather than interpolated -- a rainfall gap up to 12 months long is not safely
fillable, and climate_indices.indices.spei() requires a contiguous (year, month) grid from
January of the property's first year.

Distribution: Pearson Type III (climate_indices' WMO-recommended default for SPEI, more robust
than log-logistic/gamma at short series lengths per the package's own guidance).
"""
import numpy as np
import pandas as pd
from climate_indices import compute, indices

IN = "output/experiment/data/farm_monthly_climate_balance.parquet"
OUT = "output/experiment/data/farm_monthly_spei.parquet"
MIN_SPAN_MONTHS = 24  # need at least 2 years of monthly data for any distribution fit to be meaningful


def main():
    df = pd.read_parquet(IN)
    df["ym"] = df["year"] * 12 + df["month"]

    results = []
    excluded_gap, excluded_short = [], []
    for farm_id, g in df.groupby("FARM_ID"):
        g = g.sort_values("ym")
        first_year, first_month = int(g["year"].iloc[0]), int(g["month"].iloc[0])
        last_year, last_month = int(g["year"].iloc[-1]), int(g["month"].iloc[-1])
        span = (last_year * 12 + last_month) - (first_year * 12 + first_month) + 1

        # Full Jan(first_year)..Dec(last_year) grid so the array is a clean multiple of 12,
        # as climate_indices.indices.spei requires for periodicity=monthly.
        full_index = pd.period_range(f"{first_year}-01", f"{last_year}-12", freq="M")
        periods = pd.to_datetime(dict(year=g["year"], month=g["month"], day=1)).dt.to_period("M")
        gi = g.set_index(pd.PeriodIndex(periods))
        aligned = gi.reindex(full_index)

        n_interior_gaps = aligned["sum_rain_mm"].isna().sum() - (
            # months before the property's first record / after its last record are edge padding,
            # not interior gaps -- don't count those against it
            full_index.get_loc(pd.Period(f"{first_year}-{first_month:02d}", freq="M"))
            + (len(full_index) - 1 - full_index.get_loc(pd.Period(f"{last_year}-{last_month:02d}", freq="M")))
        )
        if n_interior_gaps > 0:
            excluded_gap.append(farm_id)
            continue
        if span < MIN_SPAN_MONTHS:
            excluded_short.append(farm_id)
            continue

        precip = aligned["sum_rain_mm"].to_numpy(dtype=float)
        pet = aligned["sum_pet_mm"].to_numpy(dtype=float)

        out = pd.DataFrame({
            "FARM_ID": farm_id,
            "year": [p.year for p in full_index],
            "month": [p.month for p in full_index],
            "balance_mm": precip - pet,
        })
        for scale in (3, 6):
            spei = indices.spei(
                precips_mm=precip, pet_mm=pet, scale=scale,
                distribution=indices.Distribution.pearson,
                periodicity=compute.Periodicity.monthly,
                data_start_year=first_year,
                calibration_year_initial=first_year,
                calibration_year_final=last_year,
            )
            out[f"spei_{scale}"] = spei
        # drop the edge-padding rows (before first record / after last record), keep NaN interior none
        out = out[~aligned["sum_rain_mm"].isna().to_numpy()]
        results.append(out)

    print(f"Fit SPEI for {len(results)} properties; excluded {len(excluded_gap)} for interior gaps, "
          f"{len(excluded_short)} for span < {MIN_SPAN_MONTHS} months")

    spei_all = pd.concat(results, ignore_index=True)
    spei_all.to_parquet(OUT, index=False)
    print(f"Wrote {len(spei_all):,} farm-months of SPEI-3/6 -> {OUT}")
    print(spei_all[["spei_3", "spei_6"]].describe())
    print("\nNaN counts (should be 0 or small, from scale look-back at each series' own start):")
    print(spei_all[["spei_3", "spei_6"]].isna().sum())


if __name__ == "__main__":
    main()
