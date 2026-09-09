#!/usr/bin/env python3
"""Exploration 2026-09-09: are recorded deaths enriched on heat-stress days? Joins pair-deduplicated
DEATH_RECORD_MOB (beta farms) to the DB owner's farm-level daily AW_ACTIVE_FARMS_THI and compares the share
of death head on hot days with the share of farm-days that are hot, within farm-months that had >=1
death. Also lagged (1-3 day) checks for a discovery-delay shift. Farm-level THI, no animal-day
denominator, not species-split. Ran on the login node in ~1 min. Log: output/data-scoping/explore_deaths_on_hot_days.log"""
import pandas as pd, numpy as np, re
RAW = '/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/'; S = RAW + 'sustainability/'
pd.set_option('display.width', 220)

br = pd.read_csv(RAW + 'beta_records_2026-08-26.csv', usecols=['FARM_ID','ENCRYPTED_FARM_ID']).drop_duplicates()
uuid2hex = dict(zip(br.FARM_ID.astype(str), br.ENCRYPTED_FARM_ID.astype(str).str.upper()))
beta = set(uuid2hex.values())

d = pd.read_csv(RAW + 'death_records_mob_2026-09-07.csv')
print("mob death rows", len(d)); d = d.drop_duplicates(subset=['RECORD_ID','ID_MOB']); print("pair-dedup rows", len(d), "head", int(d.HEAD_COUNT.sum()))
fid = d.FARM_ID.astype(str)
if fid.str.contains('-').mean() > 0.5:
    d['FARM_HEX'] = fid.map(uuid2hex)
else:
    d['FARM_HEX'] = fid.str.upper()
print("farm id style:", 'uuid' if fid.str.contains('-').mean()>0.5 else 'hex', "| mapped:", d.FARM_HEX.notna().mean().round(3))
d['DATE'] = pd.to_datetime(d.OBSERVATION_DATE, errors='coerce', utc=True).dt.tz_convert(None).dt.normalize()
d = d.dropna(subset=['DATE','FARM_HEX'])
print("death date range", d.DATE.min().date(), "->", d.DATE.max().date())

# THI daily for beta farms
parts = []
for ch in pd.read_csv(S + 'aw_active_farms_thi_2026-09-07.csv', chunksize=2_000_000):
    ch['FARM_ID'] = ch.FARM_ID.astype(str).str.upper()
    parts.append(ch[ch.FARM_ID.isin(beta)])
t = pd.concat(parts); t['DATE'] = pd.to_datetime(t.DATE)
print("THI beta rows", len(t), "farms", t.FARM_ID.nunique())
t = t.sort_values(['FARM_ID','DATE'])
# 3-day heatwave flags: THI>=79 on this and previous 2 days
for thr in (72, 79, 86):
    f = (t.MAX_TEMP_THI >= thr).astype(int)
    t[f'hw3_{thr}'] = (f.groupby(t.FARM_ID).rolling(3, min_periods=3).sum().reset_index(level=0, drop=True) == 3)
t['mon'] = t.DATE.dt.month

# join deaths to farm-day THI
dj = d.merge(t, left_on=['FARM_HEX','DATE'], right_on=['FARM_ID','DATE'], how='left', suffixes=('','_thi'))
print("\ndeath records with a THI farm-day match:", dj.MAX_TEMP_THI.notna().mean().round(3), "| head matched:", int(dj.loc[dj.MAX_TEMP_THI.notna(),'HEAD_COUNT'].sum()))
dj = dj[dj.MAX_TEMP_THI.notna()].copy(); dj['mon'] = dj.DATE.dt.month

# restrict farm-days to farm-months that had >=1 recorded death (active reporting), to make the comparison fair
dj['fm'] = dj.FARM_HEX + '_' + dj.DATE.dt.to_period('M').astype(str)
t['fm'] = t.FARM_ID + '_' + t.DATE.dt.to_period('M').astype(str)
ta = t[t.fm.isin(set(dj.fm))]
print("farm-days in active-reporting farm-months:", len(ta))

def enrich(deaths, days, label):
    rows = []
    for name, cond_d, cond_t in [
        ('THI>=68 (any stress)', deaths.MAX_TEMP_THI>=68, days.MAX_TEMP_THI>=68),
        ('THI>=72 (his mild)',   deaths.MAX_TEMP_THI>=72, days.MAX_TEMP_THI>=72),
        ('THI>=79 (his mod-severe)', deaths.MAX_TEMP_THI>=79, days.MAX_TEMP_THI>=79),
        ('THI>=86 (his significant all)', deaths.MAX_TEMP_THI>=86, days.MAX_TEMP_THI>=86),
        ('Tmax>=35C', deaths.MAX_TEMP>=35, days.MAX_TEMP>=35),
        ('Tmax>=40C', deaths.MAX_TEMP>=40, days.MAX_TEMP>=40),
        ('3-day heatwave THI>=79', deaths.hw3_79==True, days.hw3_79==True),
        ('3-day heatwave THI>=86', deaths.hw3_86==True, days.hw3_86==True),
        ('Tmin<=0C (frost)', deaths.MIN_TEMP<=0, days.MIN_TEMP<=0),
    ]:
        rec = int(cond_d.sum()); head = int(deaths.loc[cond_d,'HEAD_COUNT'].sum())
        sh_head = head/deaths.HEAD_COUNT.sum(); sh_days = cond_t.mean()
        rows.append(dict(condition=name, death_records=rec, death_head=head, pct_of_death_head=round(100*sh_head,1), pct_of_farm_days=round(100*sh_days,1), enrichment=round(sh_head/sh_days,2) if sh_days>0 else np.nan))
    print(f"\n--- {label}: {len(deaths)} death records, {int(deaths.HEAD_COUNT.sum())} head, {len(days)} farm-days ---")
    print(pd.DataFrame(rows).to_string(index=False))

enrich(dj, ta, "ALL YEAR, all beta farms with THI")
summer = [12,1,2]
enrich(dj[dj.mon.isin(summer)], ta[ta.mon.isin(summer)], "SUMMER ONLY (Dec-Feb)")
# same-day-arrival deaths are the coin-flip ones; we can't exclude here without occupancy, note it.

# deaths per farm-day by THI band, summer, pooled (crude rate on the day-count, not animal-days)
dj_s = dj[dj.mon.isin(summer)]; ta_s = ta[ta.mon.isin(summer)]
bins = [-np.inf, 68, 72, 79, 86, np.inf]; labels = ['<68','68-72','72-79','79-86','>=86']
hd = dj_s.groupby(pd.cut(dj_s.MAX_TEMP_THI, bins, labels=labels), observed=False).HEAD_COUNT.sum()
nd = ta_s.groupby(pd.cut(ta_s.MAX_TEMP_THI, bins, labels=labels), observed=False).size()
out = pd.DataFrame({'death_head': hd, 'farm_days': nd}); out['head_per_1000_farm_days'] = (1000*out.death_head/out.farm_days).round(1)
print("\n--- summer death head per 1,000 farm-days by THI band (crude, farm-level, no animal-day denominator) ---")
print(out.to_string())

# how concentrated are hot-day deaths across farms?
hot = dj[dj.MAX_TEMP_THI>=79]
print("\nTHI>=79 death head by farm (top 8 of", hot.FARM_HEX.nunique(), "farms):")
print(hot.groupby('FARM_HEX').HEAD_COUNT.sum().sort_values(ascending=False).head(8).to_string())
print("\ntotal death head on THI>=79 days:", int(hot.HEAD_COUNT.sum()), "records:", len(hot))

# ---- LAGGED: is the deficit on hot days followed by a surplus on the next days (discovery delay)? ----
t = t.sort_values(['FARM_ID','DATE'])
for lag in (1,2,3):
    t[f'hot79_lag{lag}'] = t.groupby('FARM_ID').MAX_TEMP_THI.shift(lag) >= 79
t['hot79_any_prev3'] = t[['hot79_lag1','hot79_lag2','hot79_lag3']].any(axis=1)
t['hot79_today_or_prev3'] = t.hot79_any_prev3 | (t.MAX_TEMP_THI>=79)
t['hot79_prev3_not_today'] = t.hot79_any_prev3 & ~(t.MAX_TEMP_THI>=79)
dj2 = d.merge(t, left_on=['FARM_HEX','DATE'], right_on=['FARM_ID','DATE'], how='inner'); dj2['mon']=dj2.DATE.dt.month
dj2['fm'] = dj2.FARM_HEX + '_' + dj2.DATE.dt.to_period('M').astype(str)
ta2 = t[t.fm.isin(set(dj2.fm))]
def enrich2(deaths, days, label):
    rows=[]
    for name in ['hot79_lag1','hot79_lag2','hot79_lag3','hot79_prev3_not_today','hot79_today_or_prev3']:
        cd = deaths[name]==True; ct = days[name]==True
        head = int(deaths.loc[cd,'HEAD_COUNT'].sum()); sh_h = head/deaths.HEAD_COUNT.sum(); sh_d = ct.mean()
        rows.append(dict(condition=name, death_records=int(cd.sum()), death_head=head, pct_death_head=round(100*sh_h,1), pct_farm_days=round(100*sh_d,1), enrichment=round(sh_h/sh_d,2)))
    print(f"\n--- LAGGED HEAT, {label} ---"); print(pd.DataFrame(rows).to_string(index=False))
enrich2(dj2, ta2, "all year")
enrich2(dj2[dj2.mon.isin([12,1,2])], ta2[ta2.mon.isin([12,1,2])], "summer")
# weekday pattern on hot vs not-hot days (is it a recording-day effect?)
dj2['wd'] = dj2.DATE.dt.dayofweek
