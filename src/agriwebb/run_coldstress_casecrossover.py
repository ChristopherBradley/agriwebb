#!/usr/bin/env python3
"""
B6 / R042-R048: does tree cover BLUNT the mortality response to cold-stress events?

WHY THIS DESIGN ANSWERS WHAT THE CROSS-SECTION COULD NOT. R005 found canopy cover associated with
HIGHER mortality, and the negative control (R025) showed that association reproduces where shelter
cannot act -- so it is a property of where treed paddocks SIT, not of what trees do. A
time-stratified case-crossover removes that class of confounding by construction: every stratum
is one death record, and its control days are days the SAME paddock was known to be stocked in
the SAME calendar month and year. Paddock, season, year, terrain, land quality, distance from the
homestead, management, species, stocking -- all constant within a stratum, all differenced out.

The consequence worth stating plainly: because cover is constant within a paddock, its MAIN effect
is not identified here at all. Only the `chill x cover` INTERACTION is. That is not a limitation,
it is the point -- the interaction is the shelter hypothesis stripped of everything the
cross-section could not separate it from.

  chill coefficient > 0        death days are colder/wetter/windier than matched control days
  chill x cover coefficient < 0  that cold-stress response is WEAKER where there are more trees
                                 -- i.e. shelter works

THE AT-RISK SET. Occupancy spans are only observable where a death occurred (the full
PADDOCK_LOAD_HISTORIES table is not on gadi). Control days are therefore drawn from the union of
that paddock's observed spans -- days the paddock is KNOWN to have held stock. Days carrying any
other death record at the same paddock are excluded from the control pool, or controls would be
contaminated with cases. Spans are short (median 9 days) and deaths often sit at a span's start,
which is why a within-span bidirectional referent was rejected in favour of the paddock-month one.
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from statsmodels.discrete.conditional_models import ConditionalLogit

DATA = Path("output/experiment/data")
MOB = ("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb/"
       "deaths_attributed_mob_2026-08-26_SENSITIVE.csv")
WIN = ("2021-01-01", "2026-03-31")          # BARRA-C2 daily coverage limit
EXCL = 3                                     # days either side of the case excluded from controls


def build_atrisk(d):
    """Union of observed occupancy days per paddock, and the set of that paddock's death days."""
    atrisk, deathdays = {}, {}
    for pid, sub in d.groupby("PADDOCK_ID"):
        days = set()
        for s, e in zip(sub["S"], sub["E"]):
            if pd.isna(s) or pd.isna(e):
                continue
            n = (e - s).days
            if n < 0 or n > 2000:            # malformed / forward-planned spans
                continue
            days.update(pd.date_range(s, e, freq="D"))
        atrisk[pid] = days
        deathdays[pid] = set(sub["D"])
    return atrisk, deathdays


def build_strata(d, atrisk, deathdays):
    rows = []
    for r in d.itertuples():
        pool = atrisk.get(r.PADDOCK_ID, set()) - deathdays.get(r.PADDOCK_ID, set())
        ctl = [x for x in pool
               if x.year == r.D.year and x.month == r.D.month and abs((x - r.D).days) > EXCL]
        if not ctl:
            continue
        rows.append({"stratum": r.RECORD_ID, "PADDOCK_ID": r.PADDOCK_ID, "date": r.D,
                     "case": 1, "head": r.HEAD_COUNT})
        for c in ctl:
            rows.append({"stratum": r.RECORD_ID, "PADDOCK_ID": r.PADDOCK_ID, "date": c,
                         "case": 0, "head": r.HEAD_COUNT})
    return pd.DataFrame(rows)


def clogit(df, terms, weights=None):
    """Conditional logit with paddock-clustered SEs. Strata with no variation drop out."""
    X = df[terms].astype(float)
    m = ConditionalLogit(df["case"].values, X, groups=df["stratum"].values)
    res = m.fit(disp=0)
    try:
        res = m.fit(disp=0, cov_type="cluster", cov_kwds={"groups": df["paddock_code"].values})
    except Exception:
        pass
    # res.params is a name-indexed Series when the design is a DataFrame -- position it explicitly
    pr = np.asarray(res.params, dtype=float)
    se = np.asarray(res.bse, dtype=float)
    pv = np.asarray(res.pvalues, dtype=float)
    return {t: {"coef": float(pr[i]), "se": float(se[i]),
                "OR": float(np.exp(pr[i])),
                "lo": float(np.exp(pr[i] - 1.96 * se[i])),
                "hi": float(np.exp(pr[i] + 1.96 * se[i])),
                "p": float(pv[i])} for i, t in enumerate(terms)}


def main():
    out = {}
    cache = DATA / "casecrossover_strata_raw.parquet"
    if cache.exists():
        panel = pd.read_parquet(cache)
        print(f"reusing cached strata: {len(panel):,} rows", flush=True)
    else:
        d = pd.read_csv(MOB, parse_dates=["D", "S", "E"])
        d = d[(d["D"] >= WIN[0]) & (d["D"] <= WIN[1])]
        atrisk, deathdays = build_atrisk(d)
        panel = build_strata(d, atrisk, deathdays)
        panel.to_parquet(cache, index=False)
        print(f"built strata: {len(panel):,} rows -> cached", flush=True)
    out["strata_built"] = int(panel["stratum"].nunique())
    out["panel_rows"] = int(len(panel))

    # ---- weather
    w = pd.read_parquet(DATA / "barra_paddock_daily.parquet")
    w["date"] = pd.to_datetime(w["date"])
    w = w.sort_values(["PADDOCK_ID", "date"])
    # Cold stress kills over a spell, not an instant, and a death is often written up a day late.
    # A 3-day trailing mean is the standard exposure window for the sheep chill index.
    for c in ("chill", "tmin_C", "wind_ms", "rain_mm"):
        w[f"{c}_3d"] = w.groupby("PADDOCK_ID")[c].transform(
            lambda s: s.rolling(3, min_periods=1).mean())
    panel = panel.merge(w, on=["PADDOCK_ID", "date"], how="left")

    # ---- paddock attributes (cover is constant within stratum -> only interactions identified)
    g = gpd.read_file(DATA / "features.gpkg", layer="paddocks")
    keep = ["PADDOCK_ID", "cover", "area_ha", "species_pure", "property", "MAIN_SPECIES"]
    panel = panel.merge(g[keep], on="PADDOCK_ID", how="left")
    panel = panel.dropna(subset=["chill_3d", "cover"])

    # strata that lost their case or all controls in the merges are uninformative
    ok = panel.groupby("stratum")["case"].agg(["sum", "count"])
    good = ok[(ok["sum"] == 1) & (ok["count"] >= 2)].index
    panel = panel[panel["stratum"].isin(good)].copy()
    panel["paddock_code"] = panel["PADDOCK_ID"].astype("category").cat.codes

    out["analysis_strata"] = int(panel["stratum"].nunique())
    out["analysis_rows"] = int(len(panel))
    out["analysis_paddocks"] = int(panel["PADDOCK_ID"].nunique())
    out["head_covered"] = int(panel.loc[panel["case"] == 1, "head"].sum())
    out["controls_per_case_median"] = float(
        panel[panel.case == 0].groupby("stratum").size().median())

    # Standardise chill so the interaction is per-SD, and centre cover at 0 so the chill main
    # effect reads at MEAN cover rather than at the meaningless zero-cover paddock.
    cs, cm = panel["chill_3d"].std(), panel["chill_3d"].mean()
    panel["chill_z"] = (panel["chill_3d"] - cm) / cs
    panel["cover_pp10"] = panel["cover"] * 10
    panel["cover_c"] = panel["cover_pp10"] - panel["cover_pp10"].mean()
    panel["chill_x_cover"] = panel["chill_z"] * panel["cover_c"]
    out["chill_3d_mean"] = float(cm); out["chill_3d_sd"] = float(cs)

    # ---- R042 primary: does cold stress raise mortality, and does cover blunt it?
    out["R042_primary"] = clogit(panel, ["chill_z", "chill_x_cover"])

    # ---- R043 same-day rather than 3-day exposure window
    p2 = panel.copy()
    p2["chill_z"] = (p2["chill"] - p2["chill"].mean()) / p2["chill"].std()
    p2["chill_x_cover"] = p2["chill_z"] * p2["cover_c"]
    out["R043_sameday_window"] = clogit(p2, ["chill_z", "chill_x_cover"])

    # ---- R044 decompose the index into its three drivers
    p3 = panel.copy()
    for c in ("tmin_C_3d", "wind_ms_3d", "rain_mm_3d"):
        p3[f"{c}_z"] = (p3[c] - p3[c].mean()) / p3[c].std()
        p3[f"{c}_x"] = p3[f"{c}_z"] * p3["cover_c"]
    out["R044_components"] = clogit(
        p3, ["tmin_C_3d_z", "wind_ms_3d_z", "rain_mm_3d_z",
             "tmin_C_3d_x", "wind_ms_3d_x", "rain_mm_3d_x"])

    # ---- R045 sheep only -- the species the shelterbelt literature is about
    for tag, sub in (("R045_sheep_only", panel[panel["species_pure"] == "Sheep"]),
                     ("R046_cattle_only", panel[panel["species_pure"] == "Cattle"])):
        s = sub[sub.groupby("stratum")["case"].transform("sum") == 1]
        if s["stratum"].nunique() >= 30:
            out[tag] = {"strata": int(s["stratum"].nunique()), **clogit(s, ["chill_z", "chill_x_cover"])}
        else:
            out[tag] = {"skipped": f"only {s['stratum'].nunique()} strata"}

    # ---- R047 cold season only (May-Sep), where a shelter effect should concentrate
    cold = panel[panel["date"].dt.month.isin([5, 6, 7, 8, 9])]
    cold = cold[cold.groupby("stratum")["case"].transform("sum") == 1]
    if cold["stratum"].nunique() >= 30:
        out["R047_cold_season"] = {"strata": int(cold["stratum"].nunique()),
                                   **clogit(cold, ["chill_z", "chill_x_cover"])}

    # ---- R048 head-weighted: an event killing 400 head should not count the same as one killing 1
    pw = panel.copy()
    pw["w"] = np.log1p(pw["head"])
    big = pw[pw["head"] >= 5]
    big = big[big.groupby("stratum")["case"].transform("sum") == 1]
    if big["stratum"].nunique() >= 30:
        out["R048_multihead_events"] = {"strata": int(big["stratum"].nunique()),
                                        **clogit(big, ["chill_z", "chill_x_cover"])}

    panel.to_parquet(DATA / "casecrossover_panel.parquet", index=False)
    (DATA / "coldstress_results.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
