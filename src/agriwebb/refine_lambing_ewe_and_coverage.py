#!/usr/bin/env python3
"""
R078-R082: Stage 4 next-step #1 -- chase the lambing-season finding on its own terms.

TWO QUESTIONS, BOTH FROM STAGE 4's OWN "NEXT STEPS" LIST.

  (a) Does restricting to sheep-only paddocks (the species where lambs are actually at risk)
      strengthen the true-monthly-exposure lambing-season protective effect (R069: RR 0.815,
      p=0.013)? No sex/ewe field exists anywhere in the schema pulled so far -- checked
      DEATH_RECORD_MOB, DEATH_RECORD_IAM, and PADDOCK_LOAD_HISTORIES column lists
      (`death_schema_probe.json`) and the ANIMAL_LOAD_PER_PADDOCK_DAILY raw header
      (FARM_ID, PADDOCK_ID, SPECIES, OBSERVATION_TIMESTAMP, HEAD) -- so "species + sex, if
      recorded" reduces to species alone. `species_pure` (from build_analysis_table.py) is the
      existing single-species-dominant label.

  (b) Why does ANIMAL_LOAD_PER_PADDOCK_DAILY only cover 53% of the analysis sample? Is the
      missing 47% missing at random with respect to cover (in which case the R069 result
      generalises fine), or is it a farm-adoption / temporal-window gap that could bias which
      paddocks get to show the effect?

Both questions are answered entirely from data already on gadi -- no new Snowflake pull, no Duo
push required.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from run_mortality_models import COV, fit

RAW = Path("/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb")
DATA = Path("output/experiment/data")
TODAY = "2026-08-26"
CHUNK = 500_000


def main():
    out = {}
    M = pd.read_parquet(DATA / "monthly_exposure_table.parquet")
    M["covered"] = (M["animal_days_lambing_true"] + M["animal_days_other_true"]) > 0

    # ================= (a) R078-R080: sheep-only, true monthly exposure =================
    S = M[M["species_pure"] == "Sheep"].copy()
    out["sheep_n_total"] = int(len(S))
    out["sheep_n_covered"] = int(S["covered"].sum())

    rows = []
    for rid, lab, outc, offcol in [
        ("R078", "sheep-only, lambing season, TRUE monthly exposure",
         "deaths_lambing_true", "animal_days_lambing_true"),
        ("R079", "sheep-only, other months, TRUE monthly exposure",
         "deaths_other_true", "animal_days_other_true"),
    ]:
        d2 = S[S[offcol] > 0].copy()
        d2["animal_days"] = d2[offcol]
        r = fit(d2, f"{COV} + log_area", family="nb", outcome=outc, label=lab)
        if r:
            rows.append({"run": rid, "label": lab, "n": r[0]["n"], "RR": r[0]["RR"],
                        "lo": r[0]["RR_lo"], "hi": r[0]["RR_hi"], "p": r[0]["p"]})
        else:
            rows.append({"run": rid, "label": lab, "skipped": True, "n_available": len(d2)})
    out["R078_R079_sheep_only_true_exposure"] = rows
    print("R078-R079:", json.dumps(rows, indent=2), flush=True)

    # formal interaction, sheep-only, true exposure, matched subset (both seasons present)
    matched_all = M[(M["animal_days_lambing_true"] > 0) & (M["animal_days_other_true"] > 0)].copy()
    matched_sheep = S[(S["animal_days_lambing_true"] > 0) & (S["animal_days_other_true"] > 0)].copy()

    def interaction(df, label, extra_rhs=""):
        long = pd.concat([
            df.assign(deaths=df["deaths_lambing_true"], season=1,
                      animal_days=df["animal_days_lambing_true"]),
            df.assign(deaths=df["deaths_other_true"], season=0,
                      animal_days=df["animal_days_other_true"]),
        ], ignore_index=True)
        rhs = f"{COV} * season + log_area" + extra_rhs
        ri = fit(long, rhs, family="nb", outcome="deaths", label=label)
        if not ri:
            return None
        m = ri[1]
        k = [c for c in m.params.index if ":" in c and COV in c]
        if not k:
            return None
        b, se = m.params[k[0]], m.bse[k[0]]
        return {"term": k[0], "ratio_lambing_vs_other": float(np.exp(b)),
                "ci": [float(np.exp(b - 1.96 * se)), float(np.exp(b + 1.96 * se))],
                "p": float(m.pvalues[k[0]]), "n": int(len(long))}

    out["R069b_all_species_interaction_true_exposure_reproduced"] = interaction(
        matched_all, "all species, true-exposure interaction (reproduces STAGE4 text figure)",
        extra_rhs=" + C(species)")
    out["R080_sheep_only_interaction_true_exposure"] = interaction(
        matched_sheep, "sheep-only, true-exposure interaction")
    print("R069b reproduced:", out["R069b_all_species_interaction_true_exposure_reproduced"],
          flush=True)
    print("R080 sheep-only interaction:", out["R080_sheep_only_interaction_true_exposure"],
          flush=True)

    # ================= (b) coverage-gap investigation =================
    cov_gap = {}

    # (b1) is coverage related to the covariate that matters -- cover_pp10 -- or to species/size?
    from scipy import stats
    for var in ["cover_pp10", "log_area", "animal_days", "deaths_head"]:
        a = M.loc[M["covered"], var].dropna()
        b = M.loc[~M["covered"], var].dropna()
        t, p = stats.mannwhitneyu(a, b, alternative="two-sided")
        cov_gap[f"{var}_covered_median"] = float(a.median())
        cov_gap[f"{var}_uncovered_median"] = float(b.median())
        cov_gap[f"{var}_mannwhitney_p"] = float(p)

    cov_gap["coverage_by_species_pure"] = (
        M.groupby("species_pure")["covered"].agg(["mean", "count"]).to_dict(orient="index"))

    # (b2) property-level: is coverage a per-farm on/off switch, or scattered within farms?
    prop = M.groupby("property")["covered"].agg(["mean", "count"])
    cov_gap["n_properties"] = int(len(prop))
    cov_gap["properties_fully_covered"] = int((prop["mean"] == 1.0).sum())
    cov_gap["properties_fully_uncovered"] = int((prop["mean"] == 0.0).sum())
    cov_gap["properties_mixed"] = int(((prop["mean"] > 0) & (prop["mean"] < 1.0)).sum())

    # (b3) is "uncovered" mostly paddocks with genuinely little/no occupancy (not a real gap),
    # or paddocks that WERE occupied (per PADDOCK_LOAD_HISTORIES) but ANIMAL_LOAD_PER_PADDOCK_DAILY
    # simply never has a row for them (a real per-farm data gap)?
    atrisk = pd.read_pickle(DATA / "real_atrisk_days.pkl")
    occ_days = atrisk.map(len).rename("real_atrisk_days")
    occ_first = atrisk.map(lambda d: d[0] if len(d) else pd.NaT).rename("occ_first")
    occ_last = atrisk.map(lambda d: d[-1] if len(d) else pd.NaT).rename("occ_last")
    M2 = M.merge(occ_days, left_on="PADDOCK_ID", right_index=True, how="left")
    M2 = M2.merge(occ_first, left_on="PADDOCK_ID", right_index=True, how="left")
    M2 = M2.merge(occ_last, left_on="PADDOCK_ID", right_index=True, how="left")
    M2["real_atrisk_days"] = M2["real_atrisk_days"].fillna(0)

    has_occ = M2["real_atrisk_days"] > 0
    cov_gap["uncovered_with_real_occupancy"] = int((has_occ & ~M2["covered"]).sum())
    cov_gap["uncovered_no_real_occupancy"] = int((~has_occ & ~M2["covered"]).sum())
    cov_gap["covered_median_occ_days"] = float(M2.loc[M2["covered"], "real_atrisk_days"].median())
    cov_gap["uncovered_median_occ_days"] = float(M2.loc[~M2["covered"], "real_atrisk_days"].median())
    # among paddocks that DO have real occupancy, what fraction still lack animal_load coverage?
    cov_gap["coverage_rate_among_occupied_paddocks"] = float(M2.loc[has_occ, "covered"].mean())

    # (b4) temporal window: does ANIMAL_LOAD_PER_PADDOCK_DAILY only span part of the occupancy
    # history? Scan the raw national file (chunked -- 2 GB, local disk, no new pull) for the
    # global min/max OBSERVATION_TIMESTAMP, and compare per-paddock first/last covered date
    # against that paddock's full occupancy window.
    al_path = RAW / f"animal_load_per_paddock_daily_{TODAY}.csv"
    gmin, gmax = None, None
    beta_pids = set(M["PADDOCK_ID"])
    per_paddock_al_range = {}
    for chunk in pd.read_csv(al_path, chunksize=CHUNK,
                             usecols=["PADDOCK_ID", "OBSERVATION_TIMESTAMP"]):
        ts = pd.to_datetime(chunk["OBSERVATION_TIMESTAMP"].str.slice(0, 19))
        cmin, cmax = ts.min(), ts.max()
        gmin = cmin if gmin is None else min(gmin, cmin)
        gmax = cmax if gmax is None else max(gmax, cmax)
        sub = chunk[chunk["PADDOCK_ID"].isin(beta_pids)].copy()
        if len(sub):
            sub["ts"] = pd.to_datetime(sub["OBSERVATION_TIMESTAMP"].str.slice(0, 19))
            g = sub.groupby("PADDOCK_ID")["ts"].agg(["min", "max"])
            for pid, row in g.iterrows():
                if pid in per_paddock_al_range:
                    lo, hi = per_paddock_al_range[pid]
                    per_paddock_al_range[pid] = (min(lo, row["min"]), max(hi, row["max"]))
                else:
                    per_paddock_al_range[pid] = (row["min"], row["max"])
    cov_gap["animal_load_table_global_date_range"] = [str(gmin), str(gmax)]

    al_range_df = pd.DataFrame(
        [(pid, lo, hi) for pid, (lo, hi) in per_paddock_al_range.items()],
        columns=["PADDOCK_ID", "al_first", "al_last"])
    M3 = M2.merge(al_range_df, on="PADDOCK_ID", how="left")
    covered_with_range = M3[M3["covered"] & M3["al_first"].notna()]
    cov_gap["covered_paddocks_al_first_median"] = str(covered_with_range["al_first"].median())
    cov_gap["covered_paddocks_al_last_median"] = str(covered_with_range["al_last"].median())
    # for uncovered-but-occupied paddocks, does their occupancy window fall entirely BEFORE the
    # animal_load table's global start (i.e. they predate the table, rather than being dropped)?
    uncovered_occupied = M3[has_occ.values & ~M3["covered"]]
    predates = (uncovered_occupied["occ_last"] < gmin).mean() if len(uncovered_occupied) else None
    cov_gap["uncovered_occupied_paddocks_whose_occupancy_ends_before_table_starts"] = (
        float(predates) if predates is not None else None)
    cov_gap["uncovered_occupied_median_occ_first"] = str(uncovered_occupied["occ_first"].median())
    cov_gap["uncovered_occupied_median_occ_last"] = str(uncovered_occupied["occ_last"].median())

    out["coverage_gap"] = cov_gap
    (DATA / "lambing_ewe_coverage_results.json").write_text(
        json.dumps(out, indent=2, default=str))
    print("\ncoverage gap:", json.dumps(cov_gap, indent=2, default=str))
    print("\nwrote", DATA / "lambing_ewe_coverage_results.json")


if __name__ == "__main__":
    main()
