#!/usr/bin/env python3
"""
Step 3 of the pre-registration (design notes Section 8): fix the model, and show it works --
WITHOUT looking at the answer.

This project has paid three times for designing after seeing the estimate
(`agriwebb-biomass-block0-gated`). So the pre-registered model is fitted here only to data whose
shelter exposure has been PERMUTED WITHIN FARM, which is exactly the null the design is tested
against: it destroys any real shade-death relationship while keeping every farm's size, season,
stocking, overdispersion and clustering intact. Three things come out of it and none of them is
the real estimate:

  A  CONVERGENCE   does a negative-binomial rate model with ~40 farm dummies, an offset, Fourier
                   seasonality and cluster-robust SEs actually fit this panel, and how long does
                   it take? (If it does not, the pre-registration has to change before, not
                   after, the real fit.)
  B  CALIBRATION   under a true null, does the pre-registered test reject at 5%? If the
                   cluster-robust CI is too narrow at 37 farms -- which is exactly the regime
                   where cluster-robust inference is known to under-cover -- the design needs a
                   wild cluster bootstrap instead, and that is a decision to take now.
  C  POWER         inject a KNOWN shelter effect (RR 0.7 / 0.8 / 0.9 for `ample` vs `none`) into
                   the permuted panel by thinning the observed deaths, refit, and count
                   rejections. This is STATS_LEARNING_GUIDE task 8 run on the real panel rather
                   than on an analytic formula, so it carries the real overdispersion and the
                   real clustering.

The real fit is deliberately not run here. It belongs to deploy-experiment, after
experiment-design has locked the plan.

    conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
    python3 src/agriwebb/verify_model_machinery.py [--draws 200]
"""
import argparse
import json
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

DERIVED = Path("/scratch/xe2/cb8590/agriwebb-data/derived/agriwebb")
OUT = Path("output/data-scoping")

# THE PRE-REGISTERED PRIMARY SPECIFICATION -------------------------------------------------
# outcome  deaths_head_arm1  (base exclusions + drop deaths <=1 day after arrival)
# offset   log(animal_days)
# family   NegativeBinomial, dispersion estimated from the data
# exposure C(shade_class) with "none" as the reference; RR reported for limited and ample
# controls farm fixed effects, year fixed effects, 2-harmonic Fourier seasonality,
#          log_area, log_stocking
# SEs      cluster-robust at the farm
OUTCOME = "deaths_head_arm1"
CONTROLS = " + C(farm) + C(year) + sin1 + cos1 + sin2 + cos2 + log_area + log_stocking"
# Three pre-specified exposure codings. Which one is PRIMARY is a power question, and power is not
# the estimate -- choosing on power while still blind to the answer is legitimate, and is the
# reason this runs before deploy-experiment rather than after.
CODINGS = {
    "three": (f"{OUTCOME} ~ C(shade_class, Treatment(reference='none')){CONTROLS}",
              "C(shade_class, Treatment(reference='none'))[T.ample]"),
    "binary": (f"{OUTCOME} ~ shade_any{CONTROLS}", "shade_any"),
    "continuous": (f"{OUTCOME} ~ log_shade_per_head{CONTROLS}", "log_shade_per_head"),
}
FORMULA, TERM_AMPLE = CODINGS["three"]


def fit_once(df, alpha=None):
    """NB rate model with cluster-robust SEs at the farm. Returns (result, alpha) or (None, None)
    if it fails to converge. alpha is estimated once on the real panel and reused across draws --
    re-estimating it on every permutation would cost an order of magnitude in runtime and is not
    what varies between draws."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            if alpha is None:
                p = smf.glm(FORMULA, data=df, family=sm.families.Poisson(),
                            offset=np.log(df["animal_days"])).fit()
                mu = p.mu
                y = df[OUTCOME].to_numpy(float)
                # method-of-moments dispersion for nbinom2: var = mu + alpha*mu^2
                aux = ((y - mu) ** 2 - y) / mu
                alpha = max(float(np.asarray(sm.OLS(aux, mu).fit().params).ravel()[0]), 1e-4)
            m = smf.glm(FORMULA, data=df,
                        family=sm.families.NegativeBinomial(alpha=alpha),
                        offset=np.log(df["animal_days"]))
            r = m.fit(cov_type="cluster", cov_kwds={"groups": df["farm"]})
            return r, alpha
        except Exception as e:  # noqa: BLE001 - a failure here is a finding, not a crash
            print(f"    fit failed: {type(e).__name__}: {e}", flush=True)
            return None, alpha


def _recode(out):
    """Keep the alternate coding columns consistent with a permuted shade_class."""
    out["shade_any"] = (out["shade_class"] != "none").astype(float)
    return out


def permute_within_farm(df, rng):
    """Shuffle shade_class among the PADDOCKS of each farm, carrying every paddock's whole time
    series with it. Shuffling rows would break the within-paddock correlation the real design has
    to live with and would make the null look easier than it is."""
    out = df.copy()
    pad = df[["farm", "PADDOCK_ID", "shade_class"]].drop_duplicates("PADDOCK_ID")
    new = []
    for farm, sub in pad.groupby("farm", sort=False):
        v = sub["shade_class"].to_numpy().copy()
        rng.shuffle(v)
        new.append(pd.DataFrame({"PADDOCK_ID": sub["PADDOCK_ID"].to_numpy(), "_perm": v}))
    lut = pd.concat(new, ignore_index=True).set_index("PADDOCK_ID")["_perm"]
    out["shade_class"] = out["PADDOCK_ID"].map(lut)
    # the continuous coding must be permuted the same way, at paddock level
    plut = (df[["farm", "PADDOCK_ID", "log_shade_per_head"]].drop_duplicates("PADDOCK_ID")
            .set_index("PADDOCK_ID")["log_shade_per_head"])
    perm_pad = pd.concat(new, ignore_index=True)
    order = df[["farm", "PADDOCK_ID"]].drop_duplicates("PADDOCK_ID")
    vals = []
    for farm, sub in order.groupby("farm", sort=False):
        v = plut.reindex(sub["PADDOCK_ID"]).to_numpy().copy()
        rng.shuffle(v)
        vals.append(pd.DataFrame({"PADDOCK_ID": sub["PADDOCK_ID"].to_numpy(), "_p": v}))
    clut = pd.concat(vals, ignore_index=True).set_index("PADDOCK_ID")["_p"]
    out["log_shade_per_head"] = out["PADDOCK_ID"].map(clut)
    return _recode(out)


def thin_for_effect(df, rr, rng):
    """Impose a KNOWN rate ratio on the (permuted) panel by binomially thinning deaths in the
    treated classes. Thinning a Poisson/NB count by p yields the same family with mean p*mu, so
    this injects exactly RR=p without touching the offset or the clustering."""
    out = df.copy()
    if TERM_AMPLE == "log_shade_per_head":
        # RR per SD of the exposure, so the injected effect is on the same footing as the
        # class contrast (none -> ample is roughly 2 SD of log shade-per-head here)
        z = out["log_shade_per_head"]
        z = (z - z.mean()) / max(float(z.std()), 1e-9)
        p = np.clip(rr ** (z / 2.0 + 1.0), 1e-6, 1.0)
    else:
        p = np.where(out["shade_class"] == "ample", rr,
                     np.where(out["shade_class"] == "limited", (1 + rr) / 2, 1.0))
    y = out[OUTCOME].to_numpy(float)
    out[OUTCOME] = rng.binomial(y.astype(int), np.asarray(p, float)).astype(float)
    return out


def main():
    global FORMULA, TERM_AMPLE
    ap = argparse.ArgumentParser()
    ap.add_argument("--draws", type=int, default=200)
    ap.add_argument("--coding", choices=tuple(CODINGS), default="three",
                    help="exposure coding to check; the best-powered one becomes primary")
    ap.add_argument("--panel", default=str(DERIVED / "paddock_month_panel_SENSITIVE.parquet"))
    args = ap.parse_args()
    FORMULA, TERM_AMPLE = CODINGS[args.coding]
    print(f"coding: {args.coding}\n  formula: {FORMULA}\n  term: {TERM_AMPLE}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20260909)
    res = {"coding": args.coding, "formula": FORMULA, "term": TERM_AMPLE,
           "outcome": OUTCOME, "draws": args.draws}

    panel = pd.read_parquet(args.panel)
    df = panel[panel["analysis_ready"] & (panel["species"] == "sheep")].copy()
    df["shade_class"] = df["shade_class"].astype(str)
    df = df[df["shade_class"].isin(["none", "limited", "ample"])]
    df = df[df["animal_days"] > 0]
    # farms with no within-farm variation contribute nothing under farm FE -- drop them
    # explicitly so the reported farm count is the count the estimate actually uses
    nv = df.groupby("farm")["shade_class"].nunique()
    df = df[df["farm"].isin(nv[nv >= 2].index)]
    # alternate codings, derived from the SAME per-head ratio so the three are comparable
    df["shade_any"] = (df["shade_class"] != "none").astype(float)
    df["log_shade_per_head"] = np.log1p(df["shade_m2_per_head"].clip(lower=0).fillna(0))
    print(f"panel for the primary spec: {len(df):,} paddock-months, "
          f"{df.PADDOCK_ID.nunique():,} paddocks, {df.farm.nunique()} farms, "
          f"{df[OUTCOME].sum():,.0f} deaths, {df.animal_days.sum():,.0f} animal-days", flush=True)
    print(f"  shade class counts: {df.shade_class.value_counts().to_dict()}", flush=True)
    print(f"  deaths by shade class: "
          f"{df.groupby('shade_class')[OUTCOME].sum().round(0).to_dict()}", flush=True)
    res["n_paddock_months"] = int(len(df))
    res["n_paddocks"] = int(df.PADDOCK_ID.nunique())
    res["n_farms"] = int(df.farm.nunique())
    res["n_deaths"] = float(df[OUTCOME].sum())
    res["deaths_by_shade_class"] = df.groupby("shade_class")[OUTCOME].sum().to_dict()

    # ---- A: convergence, on ONE permuted panel (never the real exposure) ---------------------
    print("\nA  convergence check (permuted exposure)", flush=True)
    t0 = time.time()
    d0 = permute_within_farm(df, rng)
    r0, alpha = fit_once(d0)
    dt = time.time() - t0
    if r0 is None:
        res["converged"] = False
        (OUT / f"model_machinery_check_{args.coding}.json").write_text(
            json.dumps(res, indent=2, default=float))
        print("MODEL DID NOT CONVERGE -- the pre-registration must change before any real fit.")
        return
    res["converged"] = True
    res["seconds_per_fit"] = round(dt, 1)
    res["nb_alpha"] = round(float(alpha), 3)
    print(f"  converged in {dt:.1f}s; NB alpha (overdispersion) = {alpha:.3f} "
          f"[Stage 1's cross-section was 4.18]", flush=True)
    print(f"  {int(r0.df_model)} parameters, {int(r0.nobs):,} observations", flush=True)
    res["n_params"] = int(r0.df_model)

    # ---- B: calibration under the null ---------------------------------------------------------
    print(f"\nB  null calibration, {args.draws} within-farm permutations", flush=True)
    null_rr, null_p = [], []
    for i in range(args.draws):
        d = permute_within_farm(df, rng)
        r, _ = fit_once(d, alpha)
        if r is None or TERM_AMPLE not in r.params.index:
            continue
        null_rr.append(float(np.exp(r.params[TERM_AMPLE])))
        null_p.append(float(r.pvalues[TERM_AMPLE]))
        if (i + 1) % 25 == 0:
            print(f"    {i + 1}/{args.draws} draws, "
                  f"rejection rate so far {np.mean(np.array(null_p) < 0.05):.3f}", flush=True)
    null_rr, null_p = np.array(null_rr), np.array(null_p)
    res["null_draws_completed"] = int(len(null_rr))
    res["null_rejection_rate_at_0.05"] = round(float((null_p < 0.05).mean()), 3)
    res["null_rr_quantiles"] = {q: round(float(np.quantile(null_rr, q)), 3)
                                for q in (0.025, 0.25, 0.5, 0.75, 0.975)}
    print(f"  rejection rate under the null: {res['null_rejection_rate_at_0.05']:.3f} "
          f"(nominal 0.05)")
    print(f"  null RR distribution: {res['null_rr_quantiles']}")
    if res["null_rejection_rate_at_0.05"] > 0.10:
        print("  ** cluster-robust SEs are ANTI-CONSERVATIVE at this farm count -- the "
              "pre-registration should use a wild cluster bootstrap or a permutation p-value **")
        res["inference_warning"] = "cluster_robust_anticonservative"
    elif res["null_rejection_rate_at_0.05"] < 0.02:
        print("  ** cluster-robust SEs are conservative here; the power numbers below are a "
              "lower bound **")
        res["inference_warning"] = "cluster_robust_conservative"

    # ---- C: power against known effects ----------------------------------------------------------
    print("\nC  power against injected effects (permuted exposure + thinning)", flush=True)
    power = {}
    n_pow = max(args.draws // 2, 50)
    for rr_true in (0.7, 0.8, 0.9):
        hits, ests = 0, []
        for _ in range(n_pow):
            d = thin_for_effect(permute_within_farm(df, rng), rr_true, rng)
            r, _ = fit_once(d, alpha)
            if r is None or TERM_AMPLE not in r.params.index:
                continue
            ests.append(float(np.exp(r.params[TERM_AMPLE])))
            hits += int(r.pvalues[TERM_AMPLE] < 0.05
                        and r.params[TERM_AMPLE] < 0)
        power[rr_true] = {
            "draws": len(ests),
            "power": round(hits / max(len(ests), 1), 3),
            "median_estimated_RR": round(float(np.median(ests)), 3) if ests else None,
        }
        print(f"  true RR {rr_true}: power {power[rr_true]['power']:.2f}, "
              f"median estimate {power[rr_true]['median_estimated_RR']}")
    res["power"] = power

    out_json = OUT / f"model_machinery_check_{args.coding}.json"
    out_json.write_text(json.dumps(res, indent=2, default=float))
    if args.coding == "three":  # keep the original filename for the primary coding
        (OUT / "model_machinery_check.json").write_text(json.dumps(res, indent=2, default=float))
    print(f"\n-> {out_json}")
    print("\nNOTE: the real shelter estimate is deliberately NOT fitted here. It is run by "
          "deploy-experiment after experiment-design locks the plan.")


if __name__ == "__main__":
    main()
