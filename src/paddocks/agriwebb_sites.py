#!/usr/bin/env python3
"""
Turn AgriWebb's farmer-drawn paddocks into pseudo-trials that `extract_paddock.py` can run on.

WHY AN ADAPTER AND NOT A SECOND EXTRACTOR. The negatives' features must be computed by the same
code, over the same bands, with the same erosion and the same tree mask as the crop paddocks,
or a fourth class becomes separable on extraction artefacts and the model looks like it learnt
"not a crop" when it learnt "came from the other script". `extract_paddock.py` is point-driven
against a per-AOI polygon file, so each AgriWebb paddock is handed back its own representative
point (guaranteed interior, unlike a centroid) in a one-polygon `<stub>_filt.gpkg`. One polygon
per file makes the `contains` match unambiguous — a farm's paddocks can share edges, and with a
whole farm in one file the first containing polygon is not guaranteed to be the intended one.
Run the extractor with `--no-upgrade`: these are exact boundaries, not SAM segmentations, so
there is no road-verge sliver to rescue and the upgrade rule could only do harm.

WHAT MAKES A NEGATIVE USEFUL. Sampling grazing paddocks at random lands most of the sample in
Tasmania and the western Victorian high-rainfall zone, which are not cropping country: the model
would learn a climate, not a land use. The failure that matters is a pasture paddock sitting
between two wheat paddocks. So candidates are stratified by NLUM's crop probability in the
SURROUNDING ~25 km, the same `hard`/`easy` device `nlum_negatives.py` uses, and the sample is
weighted to `hard`. NLUM is used only to stratify — never as the label. The label comes from
AgriWebb's dated, farmer-entered records.

YEARS ARE NOT FREE. `BETA_PADDOCKS_HISTORY` only begins 2021-09, so a paddock can only be
asserted as grazing for years its own dated snapshots cover. A paddock is emitted for the years
in [earliest_snapshot, latest_snapshot] clipped to --year-min/--year-max, and for no others.
The claim being made per row is "every dated snapshot of this paddock says Grazing, it has never
appeared in a seed or harvest record, and this year lies inside the snapshot span".

    python3 agriwebb_sites.py negatives --gpkg .../agriwebb_grazing_candidates.gpkg \
        --nlum-dir .../NLUM_v7_... --outdir $D/agriwebb/neg --n 550
    python3 agriwebb_sites.py crops --gpkg .../agriwebb_crop_candidates.gpkg \
        --outdir $D/agriwebb/val

Outputs carry farm coordinates, so sites files are written `*_SENSITIVE.csv`.
"""
import argparse
import os

import numpy as np
import pandas as pd

ALBERS = "EPSG:3577"
# Australia, generously. The beta cohort contains at least one South African farm
# (lon 26.65) which no Sentinel-2 ARD read at NCI would ever return data for.
AUS = dict(lon_min=112.0, lon_max=154.0, lat_min=-44.0, lat_max=-9.0)
CROP_SURF = ["NLUM_v7_probSurf_2021_331_5_W_CER.tif",
             "NLUM_v7_probSurf_2021_334_10_W_OILSEEDS.tif",
             "NLUM_v7_probSurf_2021_338_8_W_LEGUMES.tif"]


def nlum_context(gdf, nlum_dir, nbr_km=25.0, cell_km=3.0):
    """Local and neighbourhood winter-crop probability at each polygon's point.

    Coarsened to `cell_km` first and box-filtered to `nbr_km`, matching `nlum_negatives.py`,
    so "hard" means the same thing in both negative sources.
    """
    import rasterio
    from rasterio.warp import calculate_default_transform, reproject, Resampling
    from scipy.ndimage import uniform_filter

    edge = cell_km * 1000
    with rasterio.open(os.path.join(nlum_dir, CROP_SURF[0])) as s:
        tr, W, H = calculate_default_transform(s.crs, ALBERS, s.width, s.height,
                                               *s.bounds, resolution=edge)
    c = np.zeros((H, W), np.float32)
    for f in CROP_SURF:
        with rasterio.open(os.path.join(nlum_dir, f)) as s:
            a = s.read(1).astype(np.float32)
            a = np.where(a == s.nodata, 0.0, a) / 1e4
            out = np.zeros((H, W), np.float32)
            reproject(a, out, src_transform=s.transform, src_crs=s.crs,
                      dst_transform=tr, dst_crs=ALBERS, resampling=Resampling.average)
        c += out
    k = max(3, int(round(nbr_km * 1000 / edge)) | 1)
    nbr = uniform_filter(c, size=k, mode="constant")

    pts = gdf.geometry.representative_point().to_crs(ALBERS)
    col = np.floor((pts.x.values - tr.c) / tr.a).astype(int)
    row = np.floor((pts.y.values - tr.f) / tr.e).astype(int)
    ok = (col >= 0) & (col < W) & (row >= 0) & (row < H)
    loc = np.full(len(gdf), np.nan, np.float32)
    nb = np.full(len(gdf), np.nan, np.float32)
    loc[ok] = c[row[ok], col[ok]]
    nb[ok] = nbr[row[ok], col[ok]]
    return loc, nb


def write_stub_polys(gdf, outdir, stub_col):
    """One `<stub>_filt.gpkg` per paddock, in the CRS/layout extract_paddock.py expects."""
    os.makedirs(outdir, exist_ok=True)
    for stub, g in gdf.groupby(stub_col):
        g[["geometry"]].to_file(os.path.join(outdir, f"{stub}_filt.gpkg"),
                                layer="paddocks", driver="GPKG")
    return gdf[stub_col].nunique()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["negatives", "crops", "tiles"])
    ap.add_argument("--gpkg")
    ap.add_argument("--sites-csv", help="tiles mode: the negatives sites csv")
    ap.add_argument("--nlum-dir")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--min-ha", type=float, default=10.0,
                    help="below this the paddock-median is a handful of pixels after erosion, "
                         "and the crop side of the training set has a 57 ha median")
    ap.add_argument("--max-ha", type=float, default=1000.0)
    ap.add_argument("--confidence", nargs="*", default=["high", "medium", "low"],
                    help="grazing_confidence tiers to draw from. `low` means 'only ever "
                         "recorded once', NOT 'less likely grazing' — the evidence (Grazing "
                         "now, never in any seed or harvest record, no grain crop named) is "
                         "the same, there is just no second dated snapshot. It is included "
                         "because excluding it leaves 79 usable hard negatives nationally; "
                         "the weaker claim is handled by the year rule, which gives a "
                         "single-snapshot paddock exactly one year, its own.")
    ap.add_argument("--n-hard", type=int, default=520,
                    help="hard is the stratum that matters — inside the NLUM cropping mask a "
                         "non-crop paddock IS pasture in cropping country — so it is taken "
                         "exhaustively up to this cap rather than to a fraction")
    ap.add_argument("--n-easy", type=int, default=260,
                    help="rangeland/high-rainfall grazing. A minority, as a control: a model "
                         "that cannot reject these has no hope on the hard ones")
    ap.add_argument("--nbr-crop-min", type=float, default=0.10,
                    help="neighbourhood winter-crop probability that makes a paddock `hard`. "
                         "0.10 is the 10th percentile of the NVT sites the crop positives "
                         "come from, so a hard negative sits in country at least as croppy "
                         "as the bottom decile of where the positives were grown")
    ap.add_argument("--per-farm-max", type=int, default=25,
                    help="cap paddocks per farm. 114 farms supply 6,848 paddocks and the "
                         "largest farm alone has 367; without a cap the negative class is a "
                         "handful of properties and GroupKFold on farm has almost nothing "
                         "left to hold out")
    ap.add_argument("--year-min", type=int, default=2021)
    ap.add_argument("--year-max", type=int, default=2024)
    ap.add_argument("--max-years", type=int, default=3,
                    help="paddock-years per paddock, taken from the most recent covered years")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--half-m", type=float, default=1500.0,
                    help="tiles mode: AOI half-width. 1500 is the production tile and is not "
                         "a free knob — samgeo's fixed 512 px window makes tile size a "
                         "segmentation hyperparameter (TILE_SIZE_BENCHMARK.md)")
    args = ap.parse_args()

    if args.mode == "tiles":
        # AOIs for SEGMENTING the ground the negatives sit on, so the Grazing class can be
        # rebuilt on SAM polygons instead of farmer-drawn ones.
        #
        # WHY THIS EXISTS. Measured 2026-08-25: the 4-class model calls 39.4 % of known-cropped
        # AgriWebb paddocks `Grazing`, against 1.3 % of held-out NVT crop paddocks — and the
        # rate does not track paddock size, and is HIGHEST (52 %) on canola, the least
        # ambiguous label there is. Every crop positive is a SAM segmentation and every grazing
        # negative is a farmer-drawn boundary, so the class carries polygon provenance as a
        # feature and part of the reported separability is that, not land use. The fix is to
        # give both classes the same geometry source. This mode emits the tiles to segment.
        #
        # The tile grid is snapped to a 3 km lattice in Albers, so two paddocks in the same
        # neighbourhood share a tile instead of generating two overlapping AOIs.
        import numpy as np
        from pyproj import Transformer
        sites = pd.read_csv(args.sites_csv)
        fwd = Transformer.from_crs("EPSG:4326", ALBERS, always_xy=True)
        rev = Transformer.from_crs(ALBERS, "EPSG:4326", always_xy=True)
        x, y = fwd.transform(sites.lon.values, sites.lat.values)
        edge = 2 * args.half_m
        sites["tx"] = np.floor(x / edge).astype(int)
        sites["ty"] = np.floor(y / edge).astype(int)
        rows = []
        for (tx, ty, yr), g in sites.groupby(["tx", "ty", "Year"]):
            cx, cy = (tx + 0.5) * edge, (ty + 0.5) * edge
            lon, lat = rev.transform(cx, cy)
            rows.append({"stub": f"awt_{yr}_{tx}_{ty}", "lat": round(lat, 6),
                         "lon": round(lon, 6), "half_m": int(args.half_m),
                         "start": f"{yr}-01-01", "end": f"{yr}-12-31",
                         "year": int(yr), "n_trials": len(g)})
        A = pd.DataFrame(rows).sort_values(["year", "stub"])
        A.to_csv(args.outdir if args.outdir.endswith(".csv")
                 else os.path.join(args.outdir, "aois_grazing_seg.csv"), index=False)
        print(f"{len(sites)} paddock-years -> {len(A)} tile-years "
              f"({sites.groupby(['tx', 'ty']).ngroups} distinct tiles)")
        print(A.groupby("year").size().to_string())
        return

    import geopandas as gpd

    os.makedirs(args.outdir, exist_ok=True)
    G = gpd.read_file(args.gpkg)
    print(f"{len(G)} candidates in {os.path.basename(args.gpkg)}")

    G["area_ha"] = G.to_crs(ALBERS).area / 1e4
    pt = G.geometry.representative_point()
    G["lon"], G["lat"] = pt.x.round(6), pt.y.round(6)
    n0 = len(G)
    G = G[(G.lon.between(AUS["lon_min"], AUS["lon_max"])) &
          (G.lat.between(AUS["lat_min"], AUS["lat_max"]))]
    print(f"inside Australia: {n0} -> {len(G)}")
    n0 = len(G)
    G = G[G.area_ha.between(args.min_ha, args.max_ha)]
    print(f"{args.min_ha:g}-{args.max_ha:g} ha: {n0} -> {len(G)}")

    if args.mode == "crops":
        # The 145 Wheat/Barley/Canola events the QGIS review held out as an INDEPENDENT
        # validation set. Every event keeps its own recorded date; nothing is sampled and
        # nothing is dropped for balance, because this set is never trained on.
        G = G[G.crop_group.notna()].copy()
        G["year"] = pd.to_datetime(G.event_date, errors="coerce", utc=True).dt.year
        G = G[G.year.between(2017, 2024)]
        G["stub"] = "awc_" + G.PADDOCK_ID.str.replace("-", "").str[:12]
        G["TrialCode"] = G.stub + "_" + G.year.astype(int).astype(str)
        G = G.drop_duplicates("TrialCode")
        n = write_stub_polys(G, os.path.join(args.outdir, "polys"), "stub")
        sites = pd.DataFrame({
            "TrialCode": G.TrialCode.values, "aoi_stub": G.stub.values,
            "lon": G.lon.values, "lat": G.lat.values,
            "sow": [f"{int(y)}-04-30" for y in G.year],
            "harv": [f"{int(y)}-11-16" for y in G.year],
            "Year": G.year.astype(int).values, "crop": G.crop_group.values,
            "crop_raw": G.crop_raw_text.values, "farm": G.PADDOCK_ID.values,
            "area_ha": G.area_ha.round(1).values,
        })
        out = os.path.join(args.outdir, "agriwebb_val_sites_SENSITIVE.csv")
        sites.to_csv(out, index=False)
        print(f"\n{len(sites)} validation paddock-years, {n} polygons -> {out}")
        print(sites.groupby("crop").agg(n=("TrialCode", "size"),
                                        median_ha=("area_ha", "median")).to_string())
        return

    # ---- negatives ----
    n0 = len(G)
    G = G[G.grazing_confidence.isin(args.confidence)]
    print(f"confidence {args.confidence}: {n0} -> {len(G)}")

    G["e_year"] = pd.to_datetime(G.earliest_area_date, errors="coerce", utc=True).dt.year
    G["l_year"] = pd.to_datetime(G.latest_area_date, errors="coerce", utc=True).dt.year
    G = G[G.e_year.notna() & G.l_year.notna()]
    G["y0"] = G.e_year.clip(lower=args.year_min).astype(int)
    G["y1"] = G.l_year.clip(upper=args.year_max).astype(int)
    n0 = len(G)
    G = G[G.y1 >= G.y0]
    print(f"dated snapshot span overlaps {args.year_min}-{args.year_max}: {n0} -> {len(G)}")

    if args.nlum_dir:
        loc, nbr = nlum_context(G, args.nlum_dir)
        G["crop_prob"], G["nbr_crop_prob"] = loc, nbr
    else:
        G["crop_prob"], G["nbr_crop_prob"] = np.nan, np.nan
    G["stratum"] = np.where(G.nbr_crop_prob >= args.nbr_crop_min, "hard", "easy")
    print(f"\nstratum: " + ", ".join(f"{k} {v}" for k, v in
                                     G.stratum.value_counts().items()))
    print(G.groupby("stratum")[["crop_prob", "nbr_crop_prob", "area_ha"]]
          .median().round(3).to_string())

    rng = np.random.default_rng(args.seed)
    # Cap per farm WITHIN each stratum, so a single 367-paddock property cannot dominate a
    # stratum and then dominate the class. Hard negatives come from only ~25 farms nationally,
    # so the cap is what stands between "the model learnt not-a-crop" and "the model learnt
    # four particular properties".
    picks = []
    for s, want in [("hard", args.n_hard), ("easy", args.n_easy)]:
        pool = G[G.stratum == s]
        if not len(pool):
            print(f"  no {s} candidates")
            continue
        capped = []
        for _, g in pool.groupby("FARM_ID"):
            if len(g) > args.per_farm_max:
                g = g.iloc[rng.choice(len(g), args.per_farm_max, replace=False)]
            capped.append(g)
        capped = pd.concat(capped)
        take = min(want, len(capped))
        if take < want:
            print(f"  only {take} {s} candidates available after the per-farm cap "
                  f"(wanted {want})")
        picks.append(capped.iloc[rng.choice(len(capped), take, replace=False)])
    S = pd.concat(picks)
    S["stub"] = "awg_" + S.PADDOCK_ID.str.replace("-", "").str[:12]
    S = S.drop_duplicates("stub")

    rows = []
    for _, r in S.iterrows():
        years = list(range(int(r.y0), int(r.y1) + 1))[-args.max_years:]
        for y in years:
            rows.append({"TrialCode": f"{r.stub}_{y}", "aoi_stub": r.stub,
                         "lon": r.lon, "lat": r.lat,
                         "sow": f"{y}-04-30", "harv": f"{y}-11-16", "Year": y,
                         "crop": "Grazing", "farm": r.FARM_ID,
                         "stratum": r.stratum, "area_ha": round(r.area_ha, 1),
                         "crop_prob": round(float(r.crop_prob), 4),
                         "nbr_crop_prob": round(float(r.nbr_crop_prob), 3),
                         "grazing_confidence": r.grazing_confidence,
                         "state": ""})
    sites = pd.DataFrame(rows)
    npoly = write_stub_polys(S, os.path.join(args.outdir, "polys"), "stub")
    out = os.path.join(args.outdir, "agriwebb_neg_sites_SENSITIVE.csv")
    sites.to_csv(out, index=False)
    print(f"\n{len(sites)} paddock-years from {npoly} paddocks over "
          f"{S.FARM_ID.nunique()} farms -> {out}")
    print(sites.groupby("stratum").agg(n=("TrialCode", "size"),
                                       paddocks=("aoi_stub", "nunique"),
                                       median_ha=("area_ha", "median")).to_string())
    print("\nby year:\n" + sites.Year.value_counts().sort_index().to_string())


if __name__ == "__main__":
    main()
