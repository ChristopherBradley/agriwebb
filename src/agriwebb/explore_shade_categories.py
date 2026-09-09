#!/usr/bin/env python3
"""Exploration 2026-09-09: how would a binary/categorical shade exposure split the beta paddocks?
Joins paddocks.gpkg (UUID PADDOCK_ID -> beta_records ENCRYPTED_PADDOCK_ID) to
output/experiment/data/paddock_directional_shelter.parquet (pct_canopy) and to PADDOCK_LOAD_HISTORIES
for a crude mean-head-over-span stocking figure, giving canopy m2 per head. Ran on the login node in ~1 min.
Log: output/data-scoping/explore_shade_categories.log"""
import pandas as pd, numpy as np, geopandas as gpd, fiona
pd.set_option('display.width', 220)
G = '/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/paddocks.gpkg'
print("layers:", fiona.listlayers(G))
lay = [l for l in fiona.listlayers(G) if 'PADDOCK' in l.upper()][0]
g = gpd.read_file(G, layer=lay)
print("gpkg:", g.shape, "crs:", g.crs); print(list(g.columns)[:20])
idc = 'PADDOCK_ID' if 'PADDOCK_ID' in g.columns else [c for c in g.columns if 'PADDOCK' in c.upper()][0]
g['area_ha'] = g.to_crs(3577).geometry.area/1e4
p = pd.read_parquet('output/experiment/data/paddock_directional_shelter.parquet')
print("parquet id sample:", p.PADDOCK_ID.iloc[0], "| gpkg id sample:", g[idc].iloc[0])
br = pd.read_csv("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_records_2026-08-26.csv", usecols=["PADDOCK_ID","ENCRYPTED_PADDOCK_ID"]).drop_duplicates(); g["ENC"] = g[idc].map(dict(zip(br.PADDOCK_ID.astype(str), br.ENCRYPTED_PADDOCK_ID.astype(str).str.lower()))); p["PADDOCK_ID"] = p.PADDOCK_ID.str.lower(); m = g[["ENC","area_ha"]].merge(p, left_on="ENC", right_on="PADDOCK_ID", how="inner")
print("joined paddocks:", len(m))
m['canopy_ha'] = m.pct_canopy/100*m.area_ha
print("\npct_canopy bins (share of paddocks):")
print((pd.cut(m.pct_canopy, [-0.01,0.5,2,5,10,20,100], labels=['<=0.5%','0.5-2','2-5','5-10','10-20','>20']).value_counts(normalize=True).sort_index()*100).round(1).to_string())
print("\ncanopy_ha bins (share of paddocks):")
print((pd.cut(m.canopy_ha, [-0.01,0.05,0.25,1,5,20,1e9], labels=['<=0.05ha','0.05-0.25','0.25-1','1-5','5-20','>20ha']).value_counts(normalize=True).sort_index()*100).round(1).to_string())

# stocking: mean head while stocked, from load histories
lh = pd.read_parquet('output/experiment/data/paddock_load_histories_beta.parquet')
print("\nload histories:", lh.shape); print(list(lh.columns))
cols = {c.upper(): c for c in lh.columns}
pid = cols.get('PADDOCK_ID'); hc = cols.get('HEAD_COUNT'); s = cols.get('START_DATE') or cols.get('ENTRY_DATE') or cols.get('SOURCE_PADDOCK_ENTRY_DATE'); e = cols.get('END_DATE') or cols.get('EXIT_DATE') or cols.get('SOURCE_PADDOCK_EXIT_DATE')
print("using", pid, hc, s, e)
if pid and hc and s and e:
    lh[s] = pd.to_datetime(lh[s], errors='coerce', utc=True); lh[e] = pd.to_datetime(lh[e], errors='coerce', utc=True)
    lh['days'] = (lh[e]-lh[s]).dt.total_seconds()/86400
    lh = lh[(lh.days>0)&(lh.days<2000)&(lh[hc]>0)]
    # concurrent mobs in a paddock: approximate paddock head as sum over overlapping stays is hard; use stay-weighted mean mob head as a floor
    w = lh.groupby(pid).apply(lambda x: np.average(x[hc], weights=x.days)).rename('mean_mob_head')
    tot = lh.groupby(pid).apply(lambda x: (x[hc]*x.days).sum()).rename('head_days')
    span = lh.groupby(pid).agg(first=(s,'min'), last=(e,'max'))
    span['span_days'] = (span['last']-span['first']).dt.total_seconds()/86400
    st = pd.concat([w, tot, span.span_days], axis=1); st['mean_head_over_span'] = st.head_days/st.span_days
    st.index = st.index.astype(str).str.lower()
    m2 = m.merge(st, left_on='PADDOCK_ID', right_index=True, how='inner')
    print("paddocks with stocking:", len(m2))
    m2['m2_canopy_per_head'] = m2.canopy_ha*1e4/m2.mean_head_over_span.clip(lower=0.01)
    print("\nmean head over span (per paddock) quantiles:", m2.mean_head_over_span.quantile([.1,.25,.5,.75,.9]).round(1).to_dict())
    print("canopy m2 per head (mean-head-over-span) quantiles:", m2.m2_canopy_per_head.quantile([.1,.25,.5,.75,.9]).round(0).to_dict())
    print("\ncanopy m2/head categories (share of paddocks):")
    print((pd.cut(m2.m2_canopy_per_head, [-1, 1, 5, 20, 100, 1e12], labels=['<1 m2/head (none)','1-5','5-20','20-100','>100']).value_counts(normalize=True).sort_index()*100).round(1).to_string())
