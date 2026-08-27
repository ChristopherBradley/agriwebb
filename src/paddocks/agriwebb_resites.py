#!/usr/bin/env python3
"""
Re-point the AgriWebb sites at SAM-segmented tiles, so the negative class stops carrying polygon
provenance as a feature.

THE PROBLEM THIS FIXES, measured 2026-08-25. Every crop positive in the 4-class model is a SAM
segmentation and every grazing negative is a farmer-drawn AgriWebb boundary. Scored on AgriWebb
paddocks with farmer-recorded *crop* events, the model calls **39.4 %** of them Grazing, against
**1.3 %** of held-out NVT crop paddocks. It is not paddock size (no monotone trend) and it is not
the known forage-oats label ambiguity (canola, the least ambiguous label, is worst at 52 %). The
class has learnt where the polygon came from. See `GRAZING_CLASS.md` §4.

WHAT CHANGES, AND WHAT MUST NOT. Only the `aoi_stub` changes — from the one-polygon file this
paddock was given, to the 3 km SAM tile it sits inside. `TrialCode`, `lon`, `lat`, `Year`, `crop`
and every label column stay byte-identical, so the re-extracted rows join to the SAME labels and
the SAME keep sets, and the retrained arms differ from the old ones in exactly one thing: the
geometry the median was taken over.

RUN THE EXTRACTOR **WITHOUT** `--no-upgrade` THIS TIME. The whole point is to treat an AgriWebb
point the way a trial point is treated: `contains`, else nearest, with the road-verge upgrade
rule live. Passing `--no-upgrade` here would reintroduce an asymmetry — a different matching rule
for the two classes — which is the same kind of bug being fixed.

THE HOLDOUT MUST BE RE-POINTED TOO. If only the negatives move to SAM geometry, the AgriWebb crop
holdout becomes mismatched against both classes rather than one, and the 39.4 % it reports would
be uninterpretable. Both are re-pointed here, from the same tile lattice.

    python3 agriwebb_resites.py --sites $D/agriwebb/neg/agriwebb_neg_sites_SENSITIVE.csv \
        --out $D/agriwebb/neg/resites_SENSITIVE.csv --half-m 1500
"""
import argparse
import os

import numpy as np
import pandas as pd

ALBERS = "EPSG:3577"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sites", required=True, help="the original sites csv")
    ap.add_argument("--out", required=True)
    ap.add_argument("--half-m", type=float, default=1500.0,
                    help="must match the lattice `agriwebb_sites.py tiles` used, or the stub "
                         "names will not exist on disk")
    ap.add_argument("--polydir", help="if given, drop rows whose tile has no <stub>_filt.gpkg "
                                      "and report how many, rather than letting the extractor "
                                      "skip them silently one at a time")
    args = ap.parse_args()

    from pyproj import Transformer

    s = pd.read_csv(args.sites)
    fwd = Transformer.from_crs("EPSG:4326", ALBERS, always_xy=True)
    x, y = fwd.transform(s.lon.values, s.lat.values)
    edge = 2 * args.half_m
    tx = np.floor(x / edge).astype(int)
    ty = np.floor(y / edge).astype(int)
    old = s.aoi_stub.copy()
    s["aoi_stub"] = [f"awt_{int(yr)}_{a}_{b}" for yr, a, b in zip(s.Year, tx, ty)]
    print(f"{len(s)} rows re-pointed from {old.nunique()} per-paddock stubs "
          f"to {s.aoi_stub.nunique()} tile stubs")

    if args.polydir:
        have = {f[:-len("_filt.gpkg")] for f in os.listdir(args.polydir)
                if f.endswith("_filt.gpkg")}
        ok = s.aoi_stub.isin(have)
        missing = sorted(set(s.aoi_stub[~ok]))
        print(f"tiles segmented: {s.aoi_stub[ok].nunique()} of {s.aoi_stub.nunique()}; "
              f"dropping {int((~ok).sum())} rows in {len(missing)} unsegmented tiles")
        s = s[ok]

    s.to_csv(args.out, index=False)
    print(f"{len(s)} rows -> {args.out}")
    if "crop" in s.columns:
        print(s.groupby("crop").size().to_string())


if __name__ == "__main__":
    main()
