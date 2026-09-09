#!/usr/bin/env python3
"""
Revision 3, Block 1' robustness follow-up, per the independent review of R024-R029
(agriwebb-revision3-directional-shelter memory / EXPERIMENT_TRACKER.md). The review agreed with the
GATE verdict but flagged two cheap, non-blocking gaps between what was pre-registered and what
`run_c1prime_directional_battery.py` actually ran:

1. `EXPERIMENT_PLAN.md`'s Block 1' text pre-registers "NRM-region/state clustering" (carried over from
   original Block 1's own Risk: property-level clustering understates uncertainty given only ~2-3
   effective independent drought episodes nationally). The first run instead used
   `ENCRYPTED_FARM_ID` (property, ~94 clusters) -- inherited unchanged from `run_b04_contamination_battery.py`'s
   default, not re-checked against Block 1's own pre-registration. This script reruns R024/R025/R028
   with an approximate-state cluster variable instead.

   STATE_APPROX is derived from LAT/LON using straight-line approximations of Australia's (mostly
   genuinely straight) inland state borders -- exact at the WA/NT/SA/QLD borders (129E, 138E, 141E,
   26S are the real administrative lines), approximate only in the NSW/VIC/SA tri-border area (the
   Murray river is the real, curved NSW/VIC border; a flat -34.5S cut is used here instead). This is
   used ONLY as a coarser-than-property grouping for cluster-robust SEs, not as a geographic claim --
   a few paddocks near that one approximate boundary being clustered in the "wrong" state has no
   bearing on the point of the exercise (checking whether inference survives more conservative,
   fewer, larger clusters).

2. `PLANT_COMPOSITION_SPAN` (`output/experiment/data/plant_composition_span_beta.parquet`) is already
   local (756 rows) and was never used, despite original Block 1's own R010 pre-declaring
   pasture-type x drought as a control. Adds a paddock-level plant-diversity proxy
   (n_distinct_plant_types, aggregated across each paddock's full recorded span) as a
   `:drought` interaction control -- NOT a bare main effect, which paddock FE would absorb entirely
   (zero within-paddock variation in a static paddock-level count) -- to R028's BARE/GREEN/NON_GREEN
   refit, to see whether the contamination signature survives.

Output: output/experiment/data/block1_prime_robustness_v2.json
"""
import json

import numpy as np
import pandas as pd
import pyfixest as pf

from run_c1prime_directional_battery import build_panel

PLANT_COMPOSITION = "output/experiment/data/plant_composition_span_beta.parquet"
OUT_JSON = "output/experiment/data/block1_prime_robustness_v2.json"


def assign_state_approx(lat, lon):
    """Approximate AU state from lat/lon -- see module docstring. Vectorized via np.select."""
    conditions = [
        (lon < 129),                                  # WA
        (lon >= 129) & (lon < 138) & (lat > -26),      # NT
        (lon >= 129) & (lon < 141) & (lat <= -26),     # SA
        (lon >= 138) & (lon < 141) & (lat > -29),      # QLD (west of 141, north of -29)
        (lon >= 141) & (lat > -29),                    # QLD (east of 141)
        (lon >= 141) & (lat <= -29) & (lat > -34.5),   # NSW
        (lon >= 141) & (lat <= -34.5) & (lat > -39),   # VIC
        (lat <= -39),                                  # TAS
    ]
    choices = ["WA", "NT", "SA", "QLD", "QLD", "NSW", "VIC", "TAS"]
    return np.select(conditions, choices, default="OTHER")


def add_plant_diversity(panel):
    pc = pd.read_parquet(PLANT_COMPOSITION)
    pc["PADDOCK_ID"] = pc["PADDOCK_ID"].str.lower()
    diversity = pc.groupby("PADDOCK_ID")["PLANT_NAME"].nunique().rename("n_plant_types").reset_index()
    panel = panel.merge(
        diversity.rename(columns={"PADDOCK_ID": "ENCRYPTED_PADDOCK_ID"}),
        on="ENCRYPTED_PADDOCK_ID", how="left")
    panel["n_plant_types"] = panel["n_plant_types"].fillna(0)
    return panel


def fit(df, formula, term, cluster, label):
    out = {"label": label, "n_obs": int(len(df)), "n_paddocks": int(df["ENCRYPTED_PADDOCK_ID"].nunique()),
           "n_clusters": int(df[cluster].nunique()), "cluster_var": cluster}
    try:
        mp = pf.fepois(formula, data=df, vcov={"CRV1": cluster})
        out["ppml"] = {"coef": float(mp.coef()[term]), "se": float(mp.se()[term]), "p": float(mp.pvalue()[term])}
    except Exception as e:
        out["ppml"] = {"error": str(e)}
    return out


def main():
    panel, has_tree_source = build_panel()
    # LAT/LON aren't in build_panel()'s output (it's a paddock-month panel, not paddock-level) --
    # merge them in from beta_records directly.
    beta = pd.read_csv("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_records_2026-08-26.csv")
    beta["ENCRYPTED_PADDOCK_ID"] = beta["ENCRYPTED_PADDOCK_ID"].str.lower()
    latlon = beta.drop_duplicates("ENCRYPTED_PADDOCK_ID").set_index("ENCRYPTED_PADDOCK_ID")[["LATITUDE", "LONGITUDE"]]
    panel = panel.join(latlon, on="ENCRYPTED_PADDOCK_ID")
    panel["state_approx"] = assign_state_approx(panel["LATITUDE"], panel["LONGITUDE"])
    print("State cluster sizes (paddock-months):")
    print(panel["state_approx"].value_counts())
    print(f"\nn_clusters (state_approx): {panel['state_approx'].nunique()} "
          f"vs n_clusters (property): {panel['ENCRYPTED_FARM_ID'].nunique()}")

    panel = add_plant_diversity(panel)

    results = {}

    # Re-run R024/R025 with state-level clustering (same spec, just the cluster variable changes)
    for exposure, tag in [("pct_shadow_free_sheltered", "R024_state_cluster"),
                          ("pct_shadow_prone_sheltered", "R025_state_cluster")]:
        formula = f"tsdm ~ {exposure} + drought + {exposure}:drought | ENCRYPTED_PADDOCK_ID + period"
        term = f"{exposure}:drought"
        results[tag] = fit(panel, formula, term, "state_approx", f"{tag}: {exposure}, state-approx clustering")
        print(f"\n{tag}:", json.dumps(results[tag], indent=2))

    # Re-run R028 (BARE/GREEN/NON_GREEN) with state clustering AND pasture-diversity:drought control
    res_028 = {}
    for dv, label in [("mean_bare", "BARE"), ("mean_green", "GREEN"), ("mean_nongreen", "NON_GREEN")]:
        sub = panel.dropna(subset=[dv])
        formula = (f"{dv} ~ pct_shadow_free_sheltered + drought + pct_shadow_free_sheltered:drought "
                   f"+ n_plant_types:drought | ENCRYPTED_PADDOCK_ID + period")
        term = "pct_shadow_free_sheltered:drought"
        r = fit(sub, formula, term, "state_approx",
                f"R028 robustness: {label}, state clustering + pasture-diversity:drought control")
        print(f"\nR028 robustness ({label}):", json.dumps(r, indent=2))
        res_028[label] = r
    results["R028_robustness"] = res_028

    with open(OUT_JSON, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nWrote {OUT_JSON}")


if __name__ == "__main__":
    main()
