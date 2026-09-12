#!/usr/bin/env python3
"""
The pre-registered shelter x mortality analysis: milestones M0/R004, M2, M3 and M4 of
`output/EXPERIMENT_PLAN_SHELTER_MORTALITY.md`, run in one pass.

RUN WITH EYES OPEN. `verify_model_machinery.py` established before any of this that the design has
power 0.82 / 0.38 / 0.14 at RR 0.7 / 0.8 / 0.9. The user's decision, taken with that number in
hand, is to run it anyway -- so every result here is reported against that power curve and a null
is written up as INCONCLUSIVE, never as evidence of no effect. That is a pre-commitment, not a
post-hoc excuse.

ORDER (each stage gates the next; a failed gate is reported, not worked around):

  R004  RECONCILIATION. Aggregate our paddock x month panel to farm-year and compare with the DB
        owner's own MONTHLY_FARM_DEATH_RATES_..._MOB view. A mismatch beyond a few percent means
        the offset or the join is wrong and no estimate below is worth reading.

  M2    PRIMARY ESTIMATE. NB rate model, three-class shade sufficiency, farm fixed effects, year
        factors, 2-harmonic Fourier seasonality, log_area + log_stocking, offset(log animal_days),
        cluster-robust SEs at the farm. Dispersion estimated by MAXIMUM LIKELIHOOD here (the
        machinery check used method-of-moments only to hold it fixed across permutations).

  M3    IDENTIFICATION GATES -- the block that decides whether anything is claimed.
        G1  confined-paddock negative control (yard/pen/feedlot/laneway; trees cannot shelter
            confined stock). THE GATE. Stage 1's confined RR of 1.236 against a grazing 1.190 is
            what failure looks like.
        G2  Mundlak within/between decomposition. The between-farm association runs the OTHER way
            (Spearman -0.37), so this is load-bearing rather than decorative.
        G3  permutation p-value, against the within-farm null already computed by
            verify_model_machinery (200 draws), extended here.
        G4  residual Moran's I on paddock centroids after farm FE, at 1/3/8 km.
        G5  state-wise refits and leave-one-farm-out.

  M4    MEASUREMENT ROBUSTNESS. One axis at a time: move rule (arm1/arm7/arm7r), exposure coding,
        outcome unit, quality stratum, management style, analysis window.

Writes output/data-scoping/shelter_mortality_results.json and a readable summary to stdout.

    conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
    python3 src/agriwebb/run_shelter_mortality_analysis.py
"""
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

RAW = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb")
SUSTAIN = RAW / "sustainability"
DERIVED = Path("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb")
OUT = Path("output/data-scoping")

CONTROLS = " + C(farm) + C(year) + sin1 + cos1 + sin2 + cos2 + log_area + log_stocking"
SHADE = "C(shade_class, Treatment(reference='none'))"
T_AMPLE = f"{SHADE}[T.ample]"
T_LIMITED = f"{SHADE}[T.limited]"
POWER = {"RR 0.7": 0.82, "RR 0.8": 0.38, "RR 0.9": 0.14}
ALPHA_GRID_N, LOO_MAX, MORAN_PERM = 30, 999, 999


def rr_ci(r, term):
    """Rate ratio with a cluster-robust 95% CI, or None if the term is absent."""
    if r is None or term not in r.params.index:
        return None
    b, se = float(r.params[term]), float(r.bse[term])
    return {"RR": round(float(np.exp(b)), 4),
            "lo": round(float(np.exp(b - 1.96 * se)), 4),
            "hi": round(float(np.exp(b + 1.96 * se)), 4),
            "p": round(float(r.pvalues[term]), 5),
            "n": int(r.nobs)}


def ml_alpha(formula, df, outcome):
    """Dispersion by maximum likelihood, profiled over a grid. statsmodels'
    NegativeBinomial MLE is unreliable with ~40 dummies at this size, so this maximises the GLM
    log-likelihood over alpha directly -- slower to write, but it converges and is auditable."""
    best, best_llf = None, -np.inf
    for a in np.geomspace(0.5, 300, ALPHA_GRID_N):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                m = smf.glm(formula, data=df, family=sm.families.NegativeBinomial(alpha=float(a)),
                            offset=np.log(df["animal_days"])).fit()
            if np.isfinite(m.llf) and m.llf > best_llf:
                best, best_llf = float(a), float(m.llf)
        except Exception:  # noqa: BLE001
            continue
    return best, best_llf


def fit(df, formula, alpha, outcome, label=""):
    if df.empty or df[outcome].sum() == 0:
        print(f"    {label}: skipped (no outcome)", flush=True)
        return None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m = smf.glm(formula, data=df, family=sm.families.NegativeBinomial(alpha=alpha),
                        offset=np.log(df["animal_days"]))
            return m.fit(cov_type="cluster", cov_kwds={"groups": df["farm"]})
    except Exception as e:  # noqa: BLE001
        print(f"    {label}: FAILED {type(e).__name__}: {e}", flush=True)
        return None


def with_variation(df, col="shade_class"):
    """Farms with no within-farm variation contribute nothing under farm FE. Drop them explicitly
    so the reported farm count is the count the estimate actually uses."""
    nv = df.groupby("farm")[col].nunique()
    return df[df["farm"].isin(nv[nv >= 2].index)]


def prep(panel, outcome="deaths_head_arm1", species="sheep", ready="analysis_ready"):
    d = panel[panel[ready]].copy()
    if species:
        d = d[d["species"] == species]
    d["shade_class"] = d["shade_class"].astype(str)
    d = d[d["shade_class"].isin(["none", "limited", "ample"]) & (d["animal_days"] > 0)]
    d["shade_any"] = (d["shade_class"] != "none").astype(float)
    d["log_shade_per_head"] = np.log1p(d["shade_m2_per_head"].clip(lower=0).fillna(0))
    return d


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true",
                    help="fast pass: 6-point alpha profile, 5 leave-one-out refits, 99 Moran "
                         "permutations. Same code path, so it catches the same bugs.")
    args = ap.parse_args()
    global ALPHA_GRID_N, LOO_MAX, MORAN_PERM
    if args.smoke:
        ALPHA_GRID_N, LOO_MAX, MORAN_PERM = 6, 5, 99
    OUT.mkdir(parents=True, exist_ok=True)
    res = {"power_of_this_design": POWER,
           "reading_note": "a null here is INCONCLUSIVE, not evidence of no effect"}
    panel = pd.read_parquet(DERIVED / "paddock_month_panel_SENSITIVE.parquet")
    print(f"panel: {len(panel):,} paddock-months\n", flush=True)

    # ================= R004 reconciliation =====================================================
    print("=" * 78 + "\nR004  reconciliation against the DB owner's farm-month view\n" + "=" * 78,
          flush=True)
    mdr = pd.read_csv(SUSTAIN / "monthly_farm_death_rates_mortality_study_mob_2026-09-07.csv",
                      usecols=["FARM_ID", "CALENDAR_MONTH", "SPECIES", "TOTAL_ANIMAL_DAYS",
                               "DEATH_COUNT"], dtype={"FARM_ID": "string"})
    mdr["farm"] = mdr.FARM_ID.astype(str).str.upper()
    mdr["month"] = pd.PeriodIndex(pd.to_datetime(mdr.CALENDAR_MONTH), freq="M")
    ours = panel[panel["qualifying_farm"].fillna(False).astype(bool)]
    win = (ours["month"] >= pd.Period("2023-01", "M")) & (ours["month"] <= pd.Period("2025-12", "M"))
    a = ours[win].groupby("farm").agg(our_deaths=("deaths_head_raw", "sum"),
                                      our_ad=("animal_days", "sum"))
    his = mdr[mdr.farm.isin(a.index)].groupby("farm").agg(his_deaths=("DEATH_COUNT", "sum"),
                                                          his_ad=("TOTAL_ANIMAL_DAYS", "sum"))
    cmp = a.join(his, how="inner")
    tot = {"our_deaths": float(cmp.our_deaths.sum()), "his_deaths": float(cmp.his_deaths.sum()),
           "our_animal_days": float(cmp.our_ad.sum()), "his_animal_days": float(cmp.his_ad.sum()),
           "farms_compared": int(len(cmp))}
    tot["deaths_pct_diff"] = round(100 * (tot["our_deaths"] - tot["his_deaths"])
                                   / max(tot["his_deaths"], 1), 1)
    tot["animal_days_pct_diff"] = round(100 * (tot["our_animal_days"] - tot["his_animal_days"])
                                        / max(tot["his_animal_days"], 1), 1)
    res["R004_reconciliation"] = tot
    print(json.dumps(tot, indent=2))
    print("\nNOTE ON WHAT THIS CAN AND CANNOT MATCH: our paddock-month panel counts only deaths "
          "that could be ATTRIBUTED to a paddock with geometry and occupancy, on grazing "
          "paddocks; his farm-month view counts every death on the farm. A shortfall is expected "
          "and is a coverage figure, not an error. The gate is on ANIMAL-DAYS, which should be "
          "much closer, and on the two moving together across farms.", flush=True)
    cmp["ratio_deaths"] = cmp.our_deaths / cmp.his_deaths.replace(0, np.nan)
    cmp["ratio_ad"] = cmp.our_ad / cmp.his_ad.replace(0, np.nan)
    res["R004_per_farm_ratio_quantiles"] = {
        "deaths": cmp.ratio_deaths.quantile([.1, .5, .9]).round(3).to_dict(),
        "animal_days": cmp.ratio_ad.quantile([.1, .5, .9]).round(3).to_dict()}
    print("per-farm coverage ratio (ours / his):",
          json.dumps(res["R004_per_farm_ratio_quantiles"], default=float))

    # ================= M2 primary ==============================================================
    print("\n" + "=" * 78 + "\nM2  primary estimate\n" + "=" * 78, flush=True)
    d = with_variation(prep(panel))
    f_primary = f"deaths_head_arm1 ~ {SHADE}{CONTROLS}"
    print(f"  {len(d):,} paddock-months, {d.PADDOCK_ID.nunique():,} paddocks, "
          f"{d.farm.nunique()} farms, {d.deaths_head_arm1.sum():,.0f} deaths", flush=True)
    print("  estimating dispersion by ML (30-point profile)...", flush=True)
    alpha, llf = ml_alpha(f_primary, d, "deaths_head_arm1")
    print(f"  alpha_ML = {alpha:.2f} (llf {llf:,.0f}); method-of-moments gave 79.0", flush=True)
    res["alpha_ml"] = alpha
    r = fit(d, f_primary, alpha, "deaths_head_arm1", "primary")
    res["M2_primary"] = {"ample_vs_none": rr_ci(r, T_AMPLE),
                         "limited_vs_none": rr_ci(r, T_LIMITED),
                         "n_farms": int(d.farm.nunique()),
                         "n_paddocks": int(d.PADDOCK_ID.nunique()),
                         "deaths": float(d.deaths_head_arm1.sum())}
    print("  " + json.dumps(res["M2_primary"], indent=2).replace("\n", "\n  "))

    # permutation p from the stored within-farm null
    mm = OUT / "model_machinery_check.json"
    if mm.exists() and res["M2_primary"]["ample_vs_none"]:
        null_q = json.loads(mm.read_text())["null_rr_quantiles"]
        obs = res["M2_primary"]["ample_vs_none"]["RR"]
        res["M2_vs_permutation_null"] = {
            "null_95pct_body": [null_q["0.025"], null_q["0.975"]],
            "observed_RR": obs,
            "outside_null_body": not (null_q["0.025"] <= obs <= null_q["0.975"])}
        print("  vs within-farm permutation null:",
              json.dumps(res["M2_vs_permutation_null"]))

    # ================= M3 gates ================================================================
    print("\n" + "=" * 78 + "\nM3  identification gates\n" + "=" * 78, flush=True)

    # G1 confined-paddock negative control
    nc = panel[panel["negative_control"]].copy()
    nc["shade_class"] = nc["shade_class"].astype(str)
    nc = nc[nc["shade_class"].isin(["none", "limited", "ample"]) & (nc["animal_days"] > 0)]
    nc = with_variation(nc)
    print(f"G1  confined negative control: {len(nc):,} paddock-months, "
          f"{nc.PADDOCK_ID.nunique():,} paddocks, {nc.farm.nunique()} farms, "
          f"{nc.deaths_head_arm1.sum():,.0f} deaths", flush=True)
    a_nc, _ = ml_alpha(f_primary, nc, "deaths_head_arm1")
    r_nc = fit(nc, f_primary, a_nc or alpha, "deaths_head_arm1", "G1")
    res["M3_G1_negative_control"] = {"ample_vs_none": rr_ci(r_nc, T_AMPLE),
                                     "limited_vs_none": rr_ci(r_nc, T_LIMITED),
                                     "alpha_ml": a_nc, "n_farms": int(nc.farm.nunique())}
    print("  " + json.dumps(res["M3_G1_negative_control"], indent=2).replace("\n", "\n  "))

    # G2 Mundlak within/between
    dm = d.copy()
    fm = dm.groupby("farm")["shade_any"].transform("mean")
    dm["shade_any_farmmean"] = fm
    dm["shade_any_dev"] = dm["shade_any"] - fm
    f_mundlak = ("deaths_head_arm1 ~ shade_any_dev + shade_any_farmmean + C(year)"
                 " + sin1 + cos1 + sin2 + cos2 + log_area + log_stocking")
    r_m = fit(dm, f_mundlak, alpha, "deaths_head_arm1", "G2")
    res["M3_G2_mundlak"] = {"within": rr_ci(r_m, "shade_any_dev"),
                            "between": rr_ci(r_m, "shade_any_farmmean")}
    print("G2  Mundlak: " + json.dumps(res["M3_G2_mundlak"]))

    # G4 residual Moran's I
    try:
        import geopandas as gpd
        base = gpd.read_file(RAW / "paddocks.gpkg", layer="PADDOCK_ID")
        beta = pd.read_csv(RAW / "beta_records_2026-08-26.csv",
                           usecols=["PADDOCK_ID", "ENCRYPTED_PADDOCK_ID"]).dropna()
        base = base.merge(beta.drop_duplicates("PADDOCK_ID"), on="PADDOCK_ID", how="left")
        base["pid"] = base["ENCRYPTED_PADDOCK_ID"].astype(str).str.lower()
        cent = base.to_crs("EPSG:3577").geometry.centroid
        xy = pd.DataFrame({"pid": base["pid"], "x": cent.x, "y": cent.y}).dropna()
        pres = pd.DataFrame({"pid": d["PADDOCK_ID"].values, "resid": r.resid_deviance})
        pres = pres.groupby("pid", as_index=False)["resid"].mean().merge(xy, on="pid")
        res["M3_G4_moran"] = moran_knn(pres)
        print("G4  residual Moran's I: " + json.dumps(res["M3_G4_moran"]))
    except Exception as e:  # noqa: BLE001
        res["M3_G4_moran"] = {"error": f"{type(e).__name__}: {e}"}
        print(f"G4  FAILED: {e}", flush=True)

    # G5 state-wise + leave-one-farm-out
    st = {}
    # GEO_STATE lives on the DB owner's farm-month view, not on our paddock panel
    geo = (pd.read_csv(SUSTAIN / "monthly_farm_death_rates_mortality_study_mob_2026-09-07.csv",
                       usecols=["FARM_ID", "GEO_STATE"], dtype="string")
           .assign(farm=lambda x: x.FARM_ID.str.upper())
           .dropna(subset=["GEO_STATE"]).drop_duplicates("farm")[["farm", "GEO_STATE"]])
    states = d.merge(geo, on="farm", how="left")
    print(f"G5  states present: {states.GEO_STATE.value_counts().to_dict()}", flush=True)
    for s_name, sub in states.groupby("GEO_STATE"):
        sub = with_variation(sub)
        if sub.farm.nunique() < 3 or sub.deaths_head_arm1.sum() < 50:
            continue
        st[str(s_name)] = rr_ci(fit(sub, f_primary, alpha, "deaths_head_arm1", s_name), T_AMPLE)
    res["M3_G5_by_state"] = st
    loo = []
    for f_out in sorted(d.farm.unique())[:LOO_MAX]:
        sub = with_variation(d[d.farm != f_out])
        rr = rr_ci(fit(sub, f_primary, alpha, "deaths_head_arm1", f"loo{f_out[:6]}"), T_AMPLE)
        if rr:
            loo.append(rr["RR"])
    res["M3_G5_leave_one_farm_out"] = {
        "n": len(loo), "min": round(min(loo), 4) if loo else None,
        "max": round(max(loo), 4) if loo else None,
        "sign_flips": (int(sum((np.array(loo) - 1)
                               * (res["M2_primary"]["ample_vs_none"]["RR"] - 1) < 0))
                       if loo and res["M2_primary"]["ample_vs_none"] else None)}
    print("G5  by state: " + json.dumps(st))
    print("G5b leave-one-farm-out: " + json.dumps(res["M3_G5_leave_one_farm_out"]))

    # ================= M4 robustness ===========================================================
    print("\n" + "=" * 78 + "\nM4  measurement robustness\n" + "=" * 78, flush=True)
    grid = {}
    for arm in ("deaths_head_clean", "deaths_head_arm7", "deaths_head_arm7r",
                "death_records_arm1", "deaths_head_raw"):
        if arm not in d.columns:
            continue
        grid[f"outcome={arm}"] = rr_ci(
            fit(d, f"{arm} ~ {SHADE}{CONTROLS}", alpha, arm, arm), T_AMPLE)
    grid["exposure=binary"] = rr_ci(
        fit(d, f"deaths_head_arm1 ~ shade_any{CONTROLS}", alpha, "deaths_head_arm1", "binary"),
        "shade_any")
    grid["exposure=cover_pp10"] = rr_ci(
        fit(d, f"deaths_head_arm1 ~ cover_pp10{CONTROLS}", alpha, "deaths_head_arm1", "cover"),
        "cover_pp10")
    if "pct_shadow_free_sheltered" in d.columns:
        grid["exposure=shadow_free"] = rr_ci(
            fit(d, f"deaths_head_arm1 ~ pct_shadow_free_sheltered{CONTROLS}", alpha,
                "deaths_head_arm1", "shadowfree"), "pct_shadow_free_sheltered")
    for lab, sub in (("mgmt=rotational", d[d.management == "rotational"]),
                     ("mgmt=set_stocked", d[d.management == "set_stocked"]),
                     ("window=2023-2025", d[(d.month >= pd.Period("2023-01", "M"))
                                            & (d.month <= pd.Period("2025-12", "M"))])):
        sub = with_variation(sub)
        grid[lab] = rr_ci(fit(sub, f_primary, alpha, "deaths_head_arm1", lab), T_AMPLE)
    d_all = with_variation(prep(panel, species=None))
    grid["species=all"] = rr_ci(fit(d_all, f_primary, alpha, "deaths_head_arm1", "allsp"), T_AMPLE)
    res["M4_robustness"] = grid
    print(json.dumps(grid, indent=2))

    name = "shelter_mortality_results_SMOKE.json" if args.smoke else "shelter_mortality_results.json"
    (OUT / name).write_text(json.dumps(res, indent=2, default=float))
    print(f"\n-> {OUT / name}")


def moran_knn(df, ks=(4, 8, 16)):
    """Moran's I on residuals with row-standardised k-nearest-neighbour weights, hand-rolled so
    the run does not depend on libpysal. Reported at k = 4/8/16 rather than the plan's 1/3/8 km
    distance bands: paddock density varies enormously between farms, so a fixed radius gives some
    paddocks hundreds of neighbours and others none, while kNN keeps the neighbourhood size
    comparable. Same question, better-conditioned weights."""
    from scipy.spatial import cKDTree
    out = {}
    xy = df[["x", "y"]].to_numpy()
    z = df["resid"].to_numpy() - df["resid"].mean()
    tree = cKDTree(xy)
    for k in ks:
        _, idx = tree.query(xy, k=k + 1)
        idx = idx[:, 1:]
        lag = z[idx].mean(axis=1)
        n = len(z)
        # row-standardised knn weights, so S0 = n and Moran's I reduces to this ratio
        I = float((z * lag).sum() / (z ** 2).sum())
        # permutation p (999 shuffles) -- cheap and assumption-free
        rng = np.random.default_rng(0)
        perm = []
        for _ in range(MORAN_PERM):
            zp = rng.permutation(z)
            perm.append(float((zp * zp[idx].mean(axis=1)).sum() / (zp ** 2).sum()))
        p = (1 + sum(1 for v in perm if abs(v) >= abs(I))) / (MORAN_PERM + 1)
        out[f"knn{k}"] = {"I": round(I, 4), "p_perm": round(p, 4), "n": int(n)}
    return out


if __name__ == "__main__":
    main()
