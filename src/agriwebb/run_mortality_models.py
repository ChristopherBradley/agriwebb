#!/usr/bin/env python3
"""
Blocks B1-B5: does canopy cover predict livestock mortality rate within a property? (R004-R032)

MODELLING NOTES THAT MATTER.

* Count model, not a rate regression. The outcome is `deaths_head` with `offset=log(animal_days)`,
  which is the same thing as modelling the rate but keeps the mean-variance link honest: a paddock
  with 22 animal-days and a paddock with 3 M animal-days do not deserve equal weight, and dividing
  first would give them exactly that.

* Two-step negative binomial rather than joint MLE. With ~120 property dummies, NB2 MLE is fragile.
  alpha is instead estimated by the Cameron-Trivedi auxiliary regression on a Poisson fit, then held
  fixed in a GLM that takes cluster-robust standard errors. This is the standard two-step and it
  converges reliably here.

* Properties with zero total deaths are dropped from FE models. Their fixed effect diverges to
  -inf (they are perfectly predicted), which is a property of conditional likelihood, not a bug.
  The count dropped is reported so the reader can see the effective sample.

* Coefficients are reported as rate ratios per +10 PERCENTAGE POINTS of canopy cover
  (`cover_pp10`), because cover is right-skewed with a median near 3% -- a "per unit of fraction"
  coefficient would describe a change no paddock in the sample actually spans.
"""
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

warnings.filterwarnings("ignore")
DATA = Path("output/experiment/data")
FIG = Path("output/experiment/figures")
COV = "cover_pp10"


# ---------------------------------------------------------------- helpers
def estimate_alpha(y, mu):
    """Cameron & Trivedi auxiliary OLS for the NB2 dispersion parameter."""
    y = np.asarray(y, dtype=float); mu = np.asarray(mu, dtype=float)
    ok = mu > 0
    z = ((y[ok] - mu[ok]) ** 2 - y[ok]) / mu[ok]
    a = np.asarray(sm.OLS(z, mu[ok]).fit().params).ravel()[0]
    return float(max(a, 1e-6))


# Every column any specification might reference. Rows missing one are dropped BEFORE fitting so
# that the cluster-robust `groups` vector cannot silently misalign with the model's own row set --
# statsmodels drops NaN rows internally but does not filter cov_kwds to match.
MODEL_COLS = [COV, "log_area", "species", "log_stocking", "log_par", "LATITUDE", "LONGITUDE",
              "animal_days", "deaths_head", "deaths_head_clean", "property", "cover_pp10_bar",
              "cluster_1km", "cluster_3km", "cluster_8km", "cover_q"]


def drop_dead_groups(df, group):
    """Drop groups with no deaths at all -- their FE is not identified."""
    tot = df.groupby(group)["_y"].transform("sum")
    keep = tot > 0
    return df[keep], int((~keep).sum()), int(df.loc[~keep, group].nunique())


def fit(df, rhs, family="nb", group="property", outcome="deaths_head", fe=True, label=""):
    """Fit one count model and return a tidy row for the given exposure coefficient."""
    d = df.copy()
    d = d.dropna(subset=[c for c in MODEL_COLS if c in d.columns])
    if len(d) < 30:
        return None
    d["_y"] = d[outcome]
    d["_off"] = np.log(d["animal_days"].clip(lower=1))
    n_drop = n_grp_drop = 0
    if fe:
        d, n_drop, n_grp_drop = drop_dead_groups(d, group)
        rhs = rhs + f" + C({group})"
    f = f"_y ~ {rhs}"
    cov_kw = {"groups": d[group]}

    pois = smf.glm(f, data=d, family=sm.families.Poisson(), offset=d["_off"]).fit()
    if family == "poisson":
        m = smf.glm(f, data=d, family=sm.families.Poisson(), offset=d["_off"]).fit(
            cov_type="cluster", cov_kwds=cov_kw)
        alpha = np.nan
    elif family == "quasipoisson":
        m = smf.glm(f, data=d, family=sm.families.Poisson(), offset=d["_off"]).fit(
            scale="X2", cov_type="cluster", cov_kwds=cov_kw)
        alpha = float(m.scale)
    else:
        alpha = estimate_alpha(d["_y"].values, pois.fittedvalues.values)
        m = smf.glm(f, data=d, family=sm.families.NegativeBinomial(alpha=alpha),
                    offset=d["_off"]).fit(cov_type="cluster", cov_kwds=cov_kw)

    if COV not in m.params.index:
        return None
    b, se = m.params[COV], m.bse[COV]
    return {
        "label": label, "family": family, "fe": fe, "rhs": rhs,
        "n": int(m.nobs), "n_groups": int(d[group].nunique()),
        "n_dropped_obs": n_drop, "n_dropped_groups": n_grp_drop,
        "coef": float(b), "se": float(se),
        "RR": float(np.exp(b)), "RR_lo": float(np.exp(b - 1.96 * se)),
        "RR_hi": float(np.exp(b + 1.96 * se)),
        "p": float(m.pvalues[COV]), "alpha": alpha,
        "aic": float(m.aic) if np.isfinite(m.aic) else np.nan,
    }, m, d


def row(res):
    return None if res is None else res[0]


# ---------------------------------------------------------------- main
def main():
    FIG.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(DATA / "analysis_table.parquet")
    A = df[df["in_analysis"]].copy()
    results, extra = [], {}

    BASE = f"{COV} + log_area + C(species)"

    # ---------------- B1 / M1: main anchor (R004-R006)
    for rid, fam in (("R004", "poisson"), ("R005", "nb"), ("R006", "quasipoisson")):
        r = fit(A, BASE, family=fam, label=f"{rid} main anchor ({fam}) + property FE")
        if r: results.append({"run": rid, **r[0]})
    primary = fit(A, BASE, family="nb", label="primary")
    extra["primary_alpha"] = primary[0]["alpha"]

    # ---------------- B2 / M2: within vs between (R007-R010)
    r = fit(A, BASE, family="nb", fe=False, label="R007 pooled, NO property FE")
    results.append({"run": "R007", **r[0]})
    results.append({"run": "R008", **fit(A, BASE, family="nb", label="R008 property FE (=R005)")[0]})

    # R009 GEE Poisson, exchangeable working correlation -- the population-averaged analogue of a
    # random intercept (statsmodels has no NB mixed model; GEE gives robust SEs with the same
    # clustering and is the standard substitute).
    Ag = A.sort_values("property").copy()
    Ag["_off"] = np.log(Ag["animal_days"].clip(lower=1))
    gee = smf.gee(f"deaths_head ~ {BASE}", groups="property", data=Ag,
                  family=sm.families.Poisson(), offset=Ag["_off"],
                  cov_struct=sm.cov_struct.Exchangeable()).fit()
    results.append({"run": "R009", "label": "R009 GEE Poisson exchangeable (RE analogue)",
                    "family": "gee-poisson", "fe": False, "rhs": BASE, "n": int(gee.nobs),
                    "n_groups": int(Ag["property"].nunique()), "n_dropped_obs": 0,
                    "n_dropped_groups": 0, "coef": float(gee.params[COV]),
                    "se": float(gee.bse[COV]), "RR": float(np.exp(gee.params[COV])),
                    "RR_lo": float(np.exp(gee.params[COV] - 1.96 * gee.bse[COV])),
                    "RR_hi": float(np.exp(gee.params[COV] + 1.96 * gee.bse[COV])),
                    "p": float(gee.pvalues[COV]), "alpha": np.nan, "aic": np.nan})

    # R010 Mundlak: paddock cover AND property-mean cover together.
    #   coef on cover_pp10          = WITHIN-property effect
    #   coef on cover_pp10_bar      = (between - within) contrast
    A["cover_pp10_bar"] = A.groupby("property")[COV].transform("mean")
    A["cover_pp10_dev"] = A[COV] - A["cover_pp10_bar"]
    mund = fit(A, f"{COV} + cover_pp10_bar + log_area + C(species)", family="nb",
               fe=False, label="R010 Mundlak")
    results.append({"run": "R010", **mund[0]})
    mm = mund[1]
    extra["mundlak"] = {
        "within_RR": float(np.exp(mm.params[COV])),
        "within_ci": [float(np.exp(mm.params[COV] - 1.96 * mm.bse[COV])),
                      float(np.exp(mm.params[COV] + 1.96 * mm.bse[COV]))],
        "between_minus_within_RR": float(np.exp(mm.params["cover_pp10_bar"])),
        "between_p": float(mm.pvalues["cover_pp10_bar"]),
    }
    wv = A.groupby("property")[COV].std().fillna(0)
    extra["within_property_cover_variation"] = {
        "properties_total": int(A["property"].nunique()),
        "properties_with_sd_gt_0.5pp": int((wv > 0.05).sum()),
        "median_within_property_sd_pp": float(wv.median() * 10),
    }

    # ---------------- B3 / M3: confound ablation + dose-response (R011-R018)
    steps = [
        ("R011", "S0 cover only",              COV,                                        False),
        ("R012", "S1 + log(area)",              f"{COV} + log_area",                        False),
        ("R013", "S2 + species",                f"{COV} + log_area + C(species)",           False),
        ("R014", "S3 + stocking intensity",     f"{COV} + log_area + C(species) + log_stocking", False),
        ("R015", "S4 + perimeter/area",         f"{COV} + log_area + C(species) + log_stocking + log_par", False),
        # S5 SUBSTITUTION: the plan called for record-span length, but paddock_load_histories is not
        # synced to gadi and span is only defined for paddocks that recorded a death -- using it
        # would condition on the outcome. Geographic position is substituted: it is the confounder
        # that step was really guarding against (treed districts differ climatically), it is
        # computable, and it is what property FE absorbs at S6.
        ("R016", "S5 + geographic position",    f"{COV} + log_area + C(species) + log_stocking + log_par + LATITUDE + LONGITUDE", False),
        ("R017", "S6 + property FE",            f"{COV} + log_area + C(species) + log_stocking + log_par", True),
    ]
    for rid, lab, rhs, use_fe in steps:
        r = fit(A, rhs, family="nb", fe=use_fe, label=f"{rid} {lab}")
        if r: results.append({"run": rid, **r[0]})

    # R018 dose-response: quintiles and a natural cubic spline
    A["cover_q"] = pd.qcut(A[COV], 5, labels=False, duplicates="drop")
    dq = A.copy(); dq["_y"] = dq["deaths_head"]
    dq, _, _ = drop_dead_groups(dq, "property")
    dq["_off"] = np.log(dq["animal_days"].clip(lower=1))
    aq = estimate_alpha(dq["_y"].values,
                        smf.glm("_y ~ C(cover_q) + log_area + C(species) + C(property)", data=dq,
                                family=sm.families.Poisson(), offset=dq["_off"]).fit().fittedvalues.values)
    mq = smf.glm("_y ~ C(cover_q) + log_area + C(species) + C(property)", data=dq,
                 family=sm.families.NegativeBinomial(alpha=aq), offset=dq["_off"]).fit(
                 cov_type="cluster", cov_kwds={"groups": dq["property"]})
    qs = []
    for i in range(1, int(dq["cover_q"].max()) + 1):
        k = f"C(cover_q)[T.{i}]"
        if k in mq.params.index:
            qs.append({"quintile": i + 1, "RR": float(np.exp(mq.params[k])),
                       "lo": float(np.exp(mq.params[k] - 1.96 * mq.bse[k])),
                       "hi": float(np.exp(mq.params[k] + 1.96 * mq.bse[k])),
                       "median_cover_pp": float(A.loc[A.cover_q == i, COV].median() * 10)})
    ms = smf.glm(f"_y ~ cr({COV}, df=4) + log_area + C(species) + C(property)", data=dq,
                 family=sm.families.NegativeBinomial(alpha=aq), offset=dq["_off"]).fit(
                 cov_type="cluster", cov_kwds={"groups": dq["property"]})
    ml = smf.glm(f"_y ~ {COV} + log_area + C(species) + C(property)", data=dq,
                 family=sm.families.NegativeBinomial(alpha=aq), offset=dq["_off"]).fit(
                 cov_type="cluster", cov_kwds={"groups": dq["property"]})
    extra["dose_response"] = {"quintiles": qs, "ref_quintile_median_cover_pp":
                              float(A.loc[A.cover_q == 0, COV].median() * 10),
                              "aic_linear": float(ml.aic), "aic_spline": float(ms.aic),
                              "d_aic_spline_minus_linear": float(ms.aic - ml.aic)}

    # ---------------- B4 / M4: spatial validity (R019-R024)
    import libpysal
    from esda.moran import Moran
    mor = {}
    for tag, mres, ddf in (("no_FE", fit(A, BASE, family="nb", fe=False, label="")[1], A),
                           ("with_FE", primary[1], primary[2])):
        pts = np.c_[ddf["LONGITUDE"].values, ddf["LATITUDE"].values]
        w = libpysal.weights.KNN(pts, k=8)
        w.transform = "r"
        mi = Moran(mres.resid_deviance, w, permutations=999)
        mor[tag] = {"I": float(mi.I), "EI": float(mi.EI), "p_sim": float(mi.p_sim), "n": int(len(pts))}
    extra["R019_residual_moran"] = mor

    # R020 leave-one-property-out
    loo = []
    props = sorted(A["property"].unique())
    for p in props:
        r = fit(A[A["property"] != p], BASE, family="nb", label="")
        if r: loo.append(r[0]["RR"])
    extra["R020_leave_one_property_out"] = {
        "n_refits": len(loo), "RR_min": float(np.min(loo)), "RR_max": float(np.max(loo)),
        "RR_median": float(np.median(loo)),
        "sign_flips": int(sum((np.array(loo) - 1) * (primary[0]["RR"] - 1) < 0))}

    # R021 spatial block CV -- coefficient stability across held-out property blocks
    rng = np.random.default_rng(0)
    perm = rng.permutation(props)
    folds = np.array_split(perm, 5)
    cv = []
    for i, f_ in enumerate(folds):
        r = fit(A[~A["property"].isin(f_)], BASE, family="nb", label="")
        if r: cv.append({"fold": i, "n_train": r[0]["n"], "RR": r[0]["RR"],
                         "lo": r[0]["RR_lo"], "hi": r[0]["RR_hi"]})
    extra["R021_spatial_block_cv"] = cv

    # R022/R023 threshold x extent sweep (MAUP)
    sweep = []
    for ext, pref in (("interior", "in"), ("interior+100m buffer", None)):
        for t in (1, 2, 3, 5):
            d = A.copy()
            if pref:
                d[COV] = d[f"in_cover_{t}m"] * 10
            else:
                # union of interior and ring, weighted by their pixel counts
                num = d[f"in_cover_{t}m"] * d["in_px_total"] + d[f"buf_cover_{t}m"] * d["buf_px_total"]
                den = d["in_px_total"] + d["buf_px_total"]
                d[COV] = (num / den) * 10
            d = d[d[COV].notna()]
            r = fit(d, BASE, family="nb", label="")
            if r: sweep.append({"extent": ext, "threshold_m": t, "n": r[0]["n"],
                                "RR": r[0]["RR"], "lo": r[0]["RR_lo"], "hi": r[0]["RR_hi"],
                                "p": r[0]["p"]})
    extra["R022_R023_maup_sweep"] = sweep

    # R024 clustering-eps sensitivity
    eps_res = []
    for k in ("cluster_1km", "cluster_3km", "cluster_8km"):
        r = fit(A, BASE, family="nb", group=k, label="")
        if r: eps_res.append({"grouping": k, "n_groups": r[0]["n_groups"], "RR": r[0]["RR"],
                              "lo": r[0]["RR_lo"], "hi": r[0]["RR_hi"], "p": r[0]["p"]})
    extra["R024_cluster_eps"] = eps_res

    # ---------------- B5 / M5: negative controls + robustness (R025-R031)
    NC = df[df["is_confined"] & df["exp_ge_10000"] & df["cover"].notna()].copy()
    if len(NC) > 30 and NC["deaths_head"].sum() > 0:
        r = fit(NC, f"{COV} + log_area", family="nb", label="R025 NEGATIVE CONTROL confined paddocks")
        if r: results.append({"run": "R025", **r[0]})
    else:
        extra["R025_note"] = f"negative-control sample too small (n={len(NC)}, deaths={int(NC['deaths_head'].sum())})"

    for rid, thr in (("R026", 1_000), ("R027", 50_000)):
        d = df[df["is_grazing"] & (df["animal_days"] >= thr) & df["cover"].notna()]
        r = fit(d, BASE, family="nb", label=f"{rid} exposure >= {thr:,} animal-days")
        if r: results.append({"run": rid, **r[0]})

    r = fit(A, BASE, family="nb", outcome="deaths_head_clean",
            label="R028 bookkeeping-artefact records removed")
    if r: results.append({"run": "R028", **r[0]})

    # R029 zero-inflation. ZINB with ~120 FE dummies does not converge; fit without FE and
    # compare like-for-like against an NB also without FE, so the comparison is internally valid.
    from statsmodels.discrete.count_model import ZeroInflatedNegativeBinomialP
    dz = A.copy(); dz["_off"] = np.log(dz["animal_days"].clip(lower=1))
    X = sm.add_constant(pd.get_dummies(dz[[COV, "log_area", "species"]],
                                       columns=["species"], drop_first=True).astype(float))
    try:
        zinb = ZeroInflatedNegativeBinomialP(dz["deaths_head"], X, exog_infl=sm.add_constant(dz[[COV]]),
                                             offset=dz["_off"]).fit(disp=0, maxiter=200)
        nb_nofe = sm.NegativeBinomial(dz["deaths_head"], X, offset=dz["_off"]).fit(disp=0)
        extra["R029_zero_inflation"] = {
            "pct_zero_observed": float((dz["deaths_head"] == 0).mean()),
            "zinb_aic": float(zinb.aic), "nb_aic": float(nb_nofe.aic),
            "zinb_better": bool(zinb.aic < nb_nofe.aic),
            "zinb_cover_RR": float(np.exp(zinb.params[COV])),
            "nb_cover_RR": float(np.exp(nb_nofe.params[COV])),
            "note": "both without property FE (ZINB will not converge with 120 dummies)"}
    except Exception as e:
        extra["R029_zero_inflation"] = {"FAILED": str(e)}

    for rid, sp in (("R030", "Sheep"), ("R031", "Cattle")):
        d = A[(A["species_pure"] == sp)]
        if len(d) > 50:
            r = fit(d, f"{COV} + log_area", family="nb", label=f"{rid} {sp}-only paddocks")
            if r: results.append({"run": rid, **r[0]})

    # ---------------- write
    res = pd.DataFrame(results)
    res.to_csv(DATA / "regression_coefficients.csv", index=False)
    pd.DataFrame(extra["R022_R023_maup_sweep"]).to_csv(DATA / "maup_sweep.csv", index=False)
    pd.DataFrame(extra["dose_response"]["quintiles"]).to_csv(DATA / "dose_response.csv", index=False)
    (DATA / "metrics.json").write_text(json.dumps(extra, indent=2, default=str))
    print(res[["run", "label", "n", "n_groups", "RR", "RR_lo", "RR_hi", "p"]].to_string(index=False))
    print("\n" + json.dumps({k: v for k, v in extra.items()
                             if k not in ("R022_R023_maup_sweep",)}, indent=2, default=str))


if __name__ == "__main__":
    main()
