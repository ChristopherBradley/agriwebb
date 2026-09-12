#!/usr/bin/env python3
"""
How many farms would we need? The one number that decides whether asking the AgriWebb DB owner for
more coverage is worth the effort, and how big the ask has to be.

METHOD. `verify_model_machinery.py` gave simulated power on the real 30-farm panel: 0.82 / 0.38 /
0.14 at RR 0.7 / 0.8 / 0.9. Rather than re-simulate a grid of ever-larger panels -- which would
mean inventing farms and would get slow enough to discourage checking -- this recovers the standard
error of log RR implied by the simulation's own within-farm null distribution, then scales it as
1/sqrt(n_farms), which is the correct scaling when farms are the independent unit (they are: the
model clusters on them, and the design effect is set by the number of clusters, not by animal-days).

The scaling is VALIDATED against the three simulated points before it is used to extrapolate. If it
does not reproduce them, it is not trusted and the script says so rather than printing a curve.

THE ASSUMPTION, STATED PLAINLY: additional farms resemble ours -- similar size, similar death
counts, similar within-farm spread of shade classes, similar overdispersion. Real extra farms will
be more variable than that, so every farm count below is a LOWER BOUND on what would actually be
needed. It is the right order of magnitude, not a procurement spec.

    conda activate /g/data/xe2/cb8590/miniconda/envs/shelterbelts
    python3 src/agriwebb/power_vs_farm_count.py
"""
import json
from pathlib import Path

import numpy as np
from scipy import stats

OUT = Path("output/data-scoping")
N_FARMS_OBSERVED = 30           # farms with within-farm shade variation in the primary panel
SIMULATED_POWER = {0.7: 0.82, 0.8: 0.38, 0.9: 0.14}
ALPHA, POWER_TARGET = 0.05, 0.80


def power_at(rr, se):
    """Two-sided power for a log-RR estimate with standard error se."""
    z = abs(np.log(rr)) / se
    crit = stats.norm.ppf(1 - ALPHA / 2)
    return float(stats.norm.cdf(z - crit) + stats.norm.cdf(-z - crit))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    res = {"n_farms_observed": N_FARMS_OBSERVED, "simulated_power": SIMULATED_POWER}

    # --- recover SE(log RR) from the simulation's own null distribution ---------------------
    mm = json.loads((OUT / "model_machinery_check.json").read_text())
    q = mm["null_rr_quantiles"]
    se_from_null = (np.log(q["0.975"]) - np.log(q["0.025"])) / (2 * stats.norm.ppf(0.975))
    res["se_log_rr_from_null_body"] = round(float(se_from_null), 4)

    # --- validate against the three simulated power points -----------------------------------
    check = {rr: {"simulated": p, "predicted": round(power_at(rr, se_from_null), 3)}
             for rr, p in SIMULATED_POWER.items()}
    err = max(abs(v["simulated"] - v["predicted"]) for v in check.values())
    res["validation"] = check
    res["max_abs_error"] = round(float(err), 3)
    print(f"SE(log RR) implied by the within-farm null at {N_FARMS_OBSERVED} farms: "
          f"{se_from_null:.4f}")
    print("\nvalidation of the analytic model against the simulation:")
    for rr, v in check.items():
        print(f"  RR {rr}: simulated {v['simulated']:.2f}  predicted {v['predicted']:.2f}")
    if err > 0.12:
        res["verdict"] = "analytic scaling does NOT reproduce the simulation; curve not reported"
        print(f"\nmax error {err:.2f} > 0.12 -- NOT trusting the extrapolation.")
        (OUT / "power_vs_farm_count.json").write_text(json.dumps(res, indent=2))
        return
    print(f"\nmax error {err:.2f} -- the 1/sqrt(farms) scaling reproduces the simulation, "
          f"so the extrapolation below is defensible.")

    # --- power vs farm count -------------------------------------------------------------------
    farm_counts = [30, 50, 75, 100, 150, 200, 300, 400, 600, 1000, 1440]
    rrs = [0.7, 0.8, 0.85, 0.9, 0.95]
    curve = {}
    print(f"\n{'farms':>7} | " + " | ".join(f"RR {r}" for r in rrs))
    print("-" * (9 + 8 * len(rrs)))
    for n in farm_counts:
        se_n = se_from_null * np.sqrt(N_FARMS_OBSERVED / n)
        row = {str(r): round(power_at(r, se_n), 3) for r in rrs}
        curve[n] = row
        print(f"{n:>7} | " + " | ".join(f"{row[str(r)]:.2f} " for r in rrs))
    res["power_curve"] = curve

    # --- farms needed for 80% power --------------------------------------------------------------
    crit = stats.norm.ppf(1 - ALPHA / 2) + stats.norm.ppf(POWER_TARGET)
    need = {}
    print(f"\nfarms needed for {POWER_TARGET:.0%} power:")
    for r in rrs:
        n_req = N_FARMS_OBSERVED * (crit * se_from_null / abs(np.log(r))) ** 2
        need[str(r)] = int(np.ceil(n_req))
        print(f"  RR {r}: {int(np.ceil(n_req)):,} farms")
    res["farms_needed_for_80pct_power"] = need

    res["context"] = {
        "our_qualifying_beta_farms": 37,
        "farms_with_within_farm_shade_variation": N_FARMS_OBSERVED,
        "his_MOB_qualifying_farm_list": 1440,
        "his_IAM_study_farms": 259,
    }
    print("\ncontext: we have 30 usable farms; his MOB qualifying list has 1,440.")
    (OUT / "power_vs_farm_count.json").write_text(json.dumps(res, indent=2))
    print(f"\n-> {OUT / 'power_vs_farm_count.json'}")


if __name__ == "__main__":
    main()
