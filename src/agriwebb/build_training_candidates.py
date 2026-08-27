#!/usr/bin/env python3
"""
Build candidate training polygons from AgriWebb beta-farm records: paddocks where we likely
know the crop type (Canola/Cereal/Legume, same target as train_species.py's GROUP3 model), and
paddocks that are likely pure long-term grazing (non-crop).

Why this matters beyond "more labels": the project's national-map blocker (see
output/NONCROP_CLASS.md) is that the model classifies pasture as crop with high confidence, and
the only negative-label source so far (NLUM) is a static long-run land-use prior that cannot
tell a genuinely grazed paddock from a fallow/rotating one in a given year (measured there:
graz_prob correlates r=0.051 with crop-like phenology). AgriWebb's PASTURE_STATE and seed/harvest
records are dated, farmer-entered operational records, not a prior -- a materially different
(and stronger) evidence source for the negative class specifically.

Crop-type matching is deliberately conservative: free text is extremely messy (variety names,
fertiliser co-records, forage mixes, oversowing). A record is only kept as a clean crop label if,
after stripping known noise tokens, exactly ONE crop-or-pasture item remains and it names exactly
one of the 9 canonical NVT crops with no pasture/forage keyword alongside it. Everything else
(multi-species mixes, "oversown", ambiguous) is dropped rather than guessed, consistent with how
the NVT pipeline handles group_conflict / ambiguous paddocks.

    python3 build_training_candidates.py --raw-dir ../../data/raw/agriwebb \
        --out-dir ../../data/derived/agriwebb
"""
import argparse
import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely import wkt

# Same 9 NVT crops / groups as train_species.py's GROUP dict -- keep in sync with that file.
GROUP = {"Canola": "Canola", "Wheat": "Cereal", "Barley": "Cereal", "Oat": "Cereal",
         "Chickpea": "Legume", "Faba Bean": "Legume", "Field Pea": "Legume",
         "Lentil": "Legume", "Lupin": "Legume"}

# Set from the 2026-08-24 QGIS review (user's call, not re-derived here): Wheat/Canola read as
# clean grain harvests and are held out as an independent VALIDATION set (not folded into
# training, since they are a different label source than NVT). Barley bucketed with them --
# same textual clarity as Wheat, not separately reviewed; flag if that assumption is wrong.
# Oat text is dominated by forage-oat/oversowing phrasing even after the ambiguous-mix filter
# already removed the worst of it -- excluded from training as "probably grazing, not grain".
# Legume (5 species) had too few reviewed examples (2 paddocks) to trust either way -- excluded
# pending more evidence, not because it looked wrong.
TRAINING_USE = {"Wheat": "validation", "Barley": "validation", "Canola": "validation",
                 "Oat": "exclude_ambiguous",
                 "Chickpea": "exclude_uncertain", "Faba Bean": "exclude_uncertain",
                 "Field Pea": "exclude_uncertain", "Lentil": "exclude_uncertain",
                 "Lupin": "exclude_uncertain"}

CROP_PATTERNS = {
    "Canola": r"\bcanola\b",
    "Wheat": r"\bwheat\b",
    "Barley": r"\bbarley\b",
    "Oat": r"\boats?\b",
    "Chickpea": r"\bchick\s?peas?\b",
    "Faba Bean": r"\bfaba\s?beans?\b",
    "Field Pea": r"\bfield\s?peas?\b",
    "Lentil": r"\blentils?\b",
    "Lupin": r"\blupins?\b",
}
PASTURE_KEYWORDS = re.compile(
    r"\b(grass(es)?|clover|lucerne|phalaris|fescue|chicory|vetch|rye\s?grass|ryecorn|"
    r"cocksfoot|kikuyu|medic|mix|pasture|forage|hay|silage|stubble|rape|brassica|"
    r"sorghum|corn|maize|rice|triticale|multi-?species)\b", re.I)
# Tokens logged alongside a crop that are not themselves a crop (fertiliser, generic labels).
NOISE_TOKENS = re.compile(r"^\s*(map|dap|urea|fert.*|nan)\s*$", re.I)
STRIP_PREFIX = re.compile(r"^\s*(hay|silage|stubble)\s*-\s*", re.I)


def classify_crop_text(text):
    """Return one of the 9 canonical crop NAMES (e.g. "Wheat", "Oat"), or None if
    blank/ambiguous/unmatched. Conservative by design -- multi-item or mixed crop+pasture text
    is dropped, not guessed. Caller maps the name to crop_group (GROUP) and training_use
    (TRAINING_USE) separately, since those two calls turned out not to coincide (Oat groups
    with Cereal but is excluded from training; Wheat/Barley/Canola are Cereal/Canola but held
    out as validation, not training)."""
    if pd.isna(text) or not str(text).strip():
        return None
    t = STRIP_PREFIX.sub("", str(text))
    items = [i.strip() for i in t.split(",")]
    items = [i for i in items if i and not NOISE_TOKENS.match(i)]
    if len(items) != 1:
        return None
    item = items[0]
    crop_hits = [c for c, pat in CROP_PATTERNS.items() if re.search(pat, item, re.I)]
    if len(crop_hits) != 1:
        return None
    crop = crop_hits[0]
    # Strip the matched crop keyword before checking for a co-occurring pasture/forage word,
    # e.g. "Field Pea" itself contains no pasture keyword, but this guards multi-word crops.
    residual = re.sub(CROP_PATTERNS[crop], "", item, flags=re.I)
    if PASTURE_KEYWORDS.search(residual):
        return None
    return crop


def load_geodf_from_wkt(df, wkt_col="WKT"):
    keep = df[df[wkt_col].notna()].copy()
    dropped = len(df) - len(keep)
    if dropped:
        print(f"  dropping {dropped} rows with no boundary geometry")
    return gpd.GeoDataFrame(keep, geometry=keep[wkt_col].apply(wkt.loads), crs="EPSG:4326")


def latest(raw_dir, stem):
    matches = sorted(raw_dir.glob(f"{stem}_*.csv"))
    if not matches:
        raise SystemExit(f"no {stem}_*.csv found in {raw_dir}")
    return matches[-1]


def build_crop_candidates(beta, harvest, seed):
    """One row per qualifying sow/harvest event (not per paddock) -- a paddock cropped in
    multiple years contributes multiple dated candidates, which is the point: it gives
    multi-year coverage per paddock, same as the seed/harvest join in export_beta_paddocks.py."""
    rows = []
    for label, df, crop_col, date_col in [
        ("harvest", harvest, "CROP_TYPE", "APPLICATION_DATE"),
        ("sow", seed, "GRASS_TYPE", "APPLICATION_DATE"),
    ]:
        d = df.copy()
        d["crop_name"] = d[crop_col].apply(classify_crop_text)
        d = d[d["crop_name"].notna()]
        d["event_type"] = label
        d["crop_raw_text"] = d[crop_col]
        d["event_date"] = d[date_col]
        cols = ["PADDOCK_ID", "event_type", "crop_name", "crop_raw_text", "event_date"]
        if "YIELD_KG_PER_HA" in d.columns:
            cols.append("YIELD_KG_PER_HA")
        rows.append(d[cols])
    cand = pd.concat(rows, ignore_index=True)
    cand["crop_group"] = cand["crop_name"].map(GROUP)
    cand["training_use"] = cand["crop_name"].map(TRAINING_USE)
    print(f"  crop-classifiable events nationally: {len(cand)} "
          f"(harvest {sum(cand.event_type == 'harvest')}, sow {sum(cand.event_type == 'sow')})")

    # HARVEST_RECORD/SEED_RECORD are national tables, not beta-restricted -- most events belong
    # to non-beta paddocks and are correctly dropped here (not a data-quality problem).
    geom = beta[["PADDOCK_ID", "WKT", "TITLE", "PASTURE_STATE"]].drop_duplicates("PADDOCK_ID")
    merged = cand.merge(geom, on="PADDOCK_ID", how="inner")
    print(f"  restricted to beta paddocks: {len(merged)} "
          f"({merged['PADDOCK_ID'].nunique()} distinct paddocks)")
    print("  by crop name:\n" + merged["crop_name"].value_counts().to_string())
    print("  by training_use:\n" + merged["training_use"].value_counts().to_string())
    return merged


def snap_geometry_to_event_date(cand, history):
    """Use the boundary version whose AREA_DATE is closest to each event's date, rather than
    today's boundary -- a paddock re-drawn since the event would otherwise mismatch."""
    h = history[["PADDOCK_ID", "AREA_DATE", "WKT"]].copy()
    h["AREA_DATE"] = pd.to_datetime(h["AREA_DATE"])
    h = h.sort_values("AREA_DATE")  # merge_asof requires the merge key sorted globally

    c = cand.copy()
    c["event_date_dt"] = pd.to_datetime(c["event_date"])
    c = c.sort_values("event_date_dt")

    snapped = pd.merge_asof(c, h.rename(columns={"WKT": "WKT_history"}),
                             left_on="event_date_dt", right_on="AREA_DATE",
                             by="PADDOCK_ID", direction="nearest")
    n_snapped = snapped["WKT_history"].notna().sum()
    print(f"  {n_snapped}/{len(snapped)} events matched to a dated boundary version "
          f"(vs today's boundary) via AREA_DATE")
    snapped["WKT"] = snapped["WKT_history"].fillna(snapped["WKT"])
    return snapped.drop(columns=["WKT_history", "event_date_dt"])


def build_grazing_candidates(beta, harvest, seed, history=None):
    ever_cropped = set(harvest["PADDOCK_ID"]) | set(seed["PADDOCK_ID"])
    g = beta[beta["PASTURE_STATE"] == "Grazing"].copy()
    before = len(g)
    g = g[~g["PADDOCK_ID"].isin(ever_cropped)]
    print(f"  Grazing-state paddocks: {before} -> {len(g)} after excluding any paddock with "
          f"a seed/harvest record on file (conservative: 'never recorded as cropped')")

    def crop_type_is_clean(text):
        if pd.isna(text) or not str(text).strip():
            return True
        return not any(re.search(pat, str(text), re.I) for pat in CROP_PATTERNS.values())

    before2 = len(g)
    g = g[g["CROP_TYPE"].apply(crop_type_is_clean)]
    print(f"  {before2 - len(g)} more dropped: CROP_TYPE field names a grain crop despite "
          f"Grazing state (residual/stale record)")

    g["last_modified_year"] = pd.to_datetime(g["LAST_MODIFIED_DATE"]).dt.year
    g["recent"] = g["last_modified_year"] >= 2022
    print(f"  {g['recent'].sum()}/{len(g)} last modified 2022 or later")

    if history is not None:
        h = history.copy()
        h["AREA_DATE"] = pd.to_datetime(h["AREA_DATE"])
        stats = h.groupby("PADDOCK_ID").agg(
            n_history_versions=("AREA_DATE", "size"),
            earliest_area_date=("AREA_DATE", "min"),
            latest_area_date=("AREA_DATE", "max"),
            all_history_grazing=("PASTURE_STATE", lambda s: bool((s == "Grazing").all())),
        )
        stats["history_span_days"] = (stats["latest_area_date"] - stats["earliest_area_date"]).dt.days
        g = g.merge(stats, on="PADDOCK_ID", how="left")
        n_confirmed = g["all_history_grazing"].fillna(False).sum()
        print(f"  {n_confirmed}/{len(g)} confirmed Grazing in EVERY historical version on file "
              f"(median history span {g['history_span_days'].median():.0f} days -- most paddocks "
              f"have only ONE recorded snapshot, so this understates paddocks with real depth)")

        # Confidence tier: how much of the "for a while" claim is actually backed by dated
        # history, vs a single current-state snapshot with no temporal confirmation at all.
        def tier(row):
            if row["history_span_days"] >= 365 and row["recent"]:
                return "high"
            if row["history_span_days"] >= 180:
                return "medium"
            return "low"
        g["grazing_confidence"] = g.apply(tier, axis=1)
        print("  confidence tiers:\n" + g["grazing_confidence"].value_counts().to_string())
    return load_geodf_from_wkt(g)


def stratified_sample(crop_gdf, grazing_gdf, per_stratum, seed):
    rng = np.random.default_rng(seed)
    out = []
    for grp, gg in crop_gdf.groupby("crop_group"):
        gg = gg.drop_duplicates("PADDOCK_ID")  # one row per paddock for the review sample
        n = min(per_stratum, len(gg))
        out.append(gg.iloc[rng.choice(len(gg), n, replace=False)].assign(category=grp))
    # Prefer paddocks whose "grazing for a while" claim is actually backed by dated history
    # (tier "high"), falling back to weaker tiers only if there aren't enough.
    pool = grazing_gdf
    if "grazing_confidence" in grazing_gdf.columns:
        for min_tier in (["high"], ["high", "medium"], ["high", "medium", "low"]):
            cand_pool = grazing_gdf[grazing_gdf["grazing_confidence"].isin(min_tier)]
            if len(cand_pool) >= per_stratum:
                pool = cand_pool
                break
        else:
            pool = grazing_gdf
    n = min(per_stratum, len(pool))
    out.append(pool.iloc[rng.choice(len(pool), n, replace=False)].assign(category="Grazing"))
    samp = pd.concat(out, ignore_index=True)
    samp["verdict"] = ""
    samp["note"] = ""
    return gpd.GeoDataFrame(samp, geometry="geometry", crs="EPSG:4326")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--per-stratum", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    beta = pd.read_csv(latest(args.raw_dir, "beta_records"))
    harvest = pd.read_csv(latest(args.raw_dir, "harvest_records"))
    seed = pd.read_csv(latest(args.raw_dir, "seed_records"))
    # PADDOCK_ID on beta_records is the PLAIN id; ENCRYPTED_PADDOCK_ID is what seed/harvest
    # records key on (see export_beta_paddocks.py). Realign before any join.
    beta = beta.rename(columns={"PADDOCK_ID": "unencrypted_paddock_id",
                                 "ENCRYPTED_PADDOCK_ID": "PADDOCK_ID"})
    history = None
    history_matches = sorted(args.raw_dir.glob("beta_paddocks_history_*.csv"))
    if history_matches:
        history = pd.read_csv(history_matches[-1]).rename(
            columns={"PADDOCK_ID": "unencrypted_paddock_id", "ENCRYPTED_PADDOCK_ID": "PADDOCK_ID"})
        print(f"loaded history: {history_matches[-1].name} ({len(history)} rows)")

    print("=== crop-type candidates ===")
    crop_events = build_crop_candidates(beta, harvest, seed)
    if history is not None:
        crop_events = snap_geometry_to_event_date(crop_events, history)
    crop_gdf = load_geodf_from_wkt(crop_events)
    crop_out = args.out_dir / "agriwebb_crop_candidates.gpkg"
    crop_gdf.drop(columns=["WKT"]).to_file(crop_out, driver="GPKG")
    print(f"  -> {crop_out} ({len(crop_gdf)} events, "
          f"{crop_gdf['PADDOCK_ID'].nunique()} distinct paddocks)")

    print("\n=== grazing (non-crop) candidates ===")
    grazing_gdf = build_grazing_candidates(beta, harvest, seed, history=history)
    grazing_out = args.out_dir / "agriwebb_grazing_candidates.gpkg"
    grazing_gdf.drop(columns=["WKT"]).to_file(grazing_out, driver="GPKG")
    print(f"  -> {grazing_out} ({len(grazing_gdf)} paddocks)")

    print("\n=== QGIS review sample ===")
    samp = stratified_sample(crop_gdf, grazing_gdf, args.per_stratum, args.seed)
    samp_out = args.out_dir / "agriwebb_review_sample.gpkg"
    samp.drop(columns=["WKT"], errors="ignore").to_file(samp_out, driver="GPKG")
    print(samp["category"].value_counts().to_string())
    print(f"  -> {samp_out} ({len(samp)} polygons, {samp['category'].nunique()} categories)")


if __name__ == "__main__":
    main()
