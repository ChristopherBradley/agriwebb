#!/usr/bin/env python3
"""Exploration 2026-09-09: baseline mortality rates for our 37 MOB-qualifying beta farms from the DB
owner's MONTHLY_FARM_DEATH_RATES_MORTALITY_STUDY_MOB (2023-2025), by species x age class x sex x breed x region,
per-farm heterogeneity and seasonality; plus beta-farm coverage of AW_ACTIVE_FARMS_THI / _THI_SEVERITY.
Join key: beta_records ENCRYPTED_FARM_ID (upper-cased) == his FARM_ID. Ran on the login node in ~1 min.
Log: output/data-scoping/explore_baseline_rates_and_thi.log"""
import pandas as pd, numpy as np
RAW = '/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/'
S = RAW + 'sustainability/'

# --- beta farm IDs ---
br = pd.read_csv(RAW + 'beta_records_2026-08-26.csv', nrows=5)
fcol = ['ENCRYPTED_FARM_ID']
print("beta_records farm cols:", fcol)
br = pd.read_csv(RAW + 'beta_records_2026-08-26.csv', usecols=[fcol[0]])
beta = set(br[fcol[0]].astype(str).str.upper())
print("beta farms:", len(beta))
qual = set(pd.read_csv(S + 'mob_mortality_study_qualifying_farms_2026-09-07.csv')['FARM_ID'].astype(str).str.upper())
beta_qual = beta & qual
print("beta ∩ MOB-qualifying:", len(beta_qual))

# --- colleague's farm-month MOB death-rate table ---
m = pd.read_csv(S + 'monthly_farm_death_rates_mortality_study_mob_2026-09-07.csv')
m['FARM_ID'] = m['FARM_ID'].astype(str).str.upper()
print("\nMOB rate table rows:", len(m), "farms:", m.FARM_ID.nunique(), "months:", m.CALENDAR_MONTH.min(), "->", m.CALENDAR_MONTH.max())
print("AGE_CLASS labels:", sorted(m.AGE_CLASS.dropna().astype(str).unique()))
print("SPECIES:", m.SPECIES.value_counts().to_dict())
print("SEX:", m.SEX.value_counts().to_dict())
print("BREED top 15:", m.BREED.value_counts().head(15).to_dict())

b = m[m.FARM_ID.isin(beta)].copy()
print("\n=== OUR BETA FARMS in his table:", b.FARM_ID.nunique(), "farms,", len(b), "rows")
print("beta ∩ qualifying present:", b[b.FARM_ID.isin(qual)].FARM_ID.nunique())
print("Regions (OVERALL_REGION):", b.groupby('OVERALL_REGION').FARM_ID.nunique().to_dict())
print("States (GEO_STATE):", b.groupby('GEO_STATE').FARM_ID.nunique().to_dict())

def rate_table(df, keys):
    g = df.groupby(keys, dropna=False).agg(deaths=('DEATH_COUNT','sum'), animal_days=('TOTAL_ANIMAL_DAYS','sum'), farms=('FARM_ID','nunique')).reset_index()
    g['head_years'] = g.animal_days/365.25
    g['annual_mortality_pct'] = 100*g.deaths/g.head_years
    g['deaths_per_1000_animal_days'] = 1000*g.deaths/g.animal_days
    return g.sort_values('animal_days', ascending=False)

pd.set_option('display.width', 200); pd.set_option('display.max_rows', 200)
print("\n--- Overall (beta farms, all species) ---")
print(rate_table(b, ['SPECIES']).to_string(index=False))
print("\n--- Species x Age class ---")
print(rate_table(b, ['SPECIES','AGE_CLASS']).to_string(index=False))
print("\n--- Species x Sex ---")
print(rate_table(b, ['SPECIES','SEX']).to_string(index=False))
print("\n--- Species x Breed (top 12 by exposure) ---")
print(rate_table(b, ['SPECIES','BREED']).head(12).to_string(index=False))
print("\n--- Species x Region ---")
print(rate_table(b, ['SPECIES','OVERALL_REGION']).to_string(index=False))

# per-farm annual rate distribution (how heterogeneous is baseline across farms?)
f = rate_table(b, ['FARM_ID','SPECIES'])
f = f[f.head_years > 50]
print("\n--- per-farm annual mortality % distribution (farms with >50 head-years) ---")
print(f.groupby('SPECIES').annual_mortality_pct.describe(percentiles=[.1,.25,.5,.75,.9]).round(2).to_string())

# Share of deaths and exposure by calendar month (seasonality)
b['mon'] = pd.to_datetime(b.CALENDAR_MONTH).dt.month
print("\n--- seasonality: deaths/1000 animal-days by calendar month, by species ---")
sm = b.groupby(['SPECIES','mon']).agg(d=('DEATH_COUNT','sum'), ad=('TOTAL_ANIMAL_DAYS','sum')).reset_index()
sm['rate'] = 1000*sm.d/sm.ad
print(sm.pivot(index='mon', columns='SPECIES', values='rate').round(3).to_string())

# --- THI severity view ---
s = pd.read_csv(S + 'aw_active_farms_thi_severity_2026-09-07.csv')
s['FARM_ID'] = s['FARM_ID'].astype(str).str.upper()
print("\n=== THI SEVERITY: rows", len(s), "farms", s.FARM_ID.nunique(), "dates", s.DATE.min(), "->", s.DATE.max())
print("beta farms present:", len(beta & set(s.FARM_ID)))
print("MAJOR_AGG:", s.MAJOR_AGG.value_counts().to_dict())
print("SEVERITY:\n", s.groupby(['SEVERITY_LEVEL','SEVERITY_LABEL']).size().to_string())
print("RECOVERY_FAILED:", s.RECOVERY_FAILED.value_counts().to_dict())
print("THI range by label:\n", s.groupby('SEVERITY_LABEL')[['MAX_TEMP_THI','MIN_TEMP_THI']].agg(['min','max']).round(1).to_string())
sb = s[s.FARM_ID.isin(beta)]
print("beta-farm severity-day share:\n", (sb.SEVERITY_LABEL.value_counts(normalize=True)*100).round(2).to_string())

# THI daily (big file): just count beta farms via chunked FARM_ID column
farms_thi = set()
for ch in pd.read_csv(S + 'aw_active_farms_thi_2026-09-07.csv', usecols=['FARM_ID','DATE'], chunksize=2_000_000):
    farms_thi |= set(ch.FARM_ID.astype(str).str.upper())
    dmin = ch.DATE.min() if 'dmin' not in dir() else min(dmin, ch.DATE.min()); dmax = ch.DATE.max() if 'dmax' not in dir() else max(dmax, ch.DATE.max())
print("\n=== THI DAILY: farms", len(farms_thi), "beta farms present:", len(beta & farms_thi), "beta∩qual present:", len(beta_qual & farms_thi), "dates", dmin, "->", dmax)
