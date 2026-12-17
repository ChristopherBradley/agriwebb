#!/usr/bin/env python3
"""
The single definition of the model's input features, shared by the training-table builder and the
predictor.

This file exists specifically to stop train/apply drift. The model is trained on paddock-MEAN
reflectance (a pandas column) and applied to 10m PIXEL reflectance (an xarray DataArray); those
are two different code paths over the same algebra, and if the index formulas are written twice
they will eventually disagree by a sign or a coefficient and the predictions will be quietly
wrong. `add_indices` therefore takes either, keyed off a band-accessor.

Reflectance convention everywhere downstream: 0-1 floats. DEA nbart_* are DNs x10000 and are
rescaled at read time in extract_s2_features.py (training) and predict_biomass.py (application).
"""
import numpy as np

BANDS = ["nbart_blue", "nbart_green", "nbart_red",
         "nbart_red_edge_1", "nbart_red_edge_2", "nbart_red_edge_3",
         "nbart_nir_1", "nbart_nir_2", "nbart_swir_2", "nbart_swir_3"]

# Sentinel-2 band numbers, for cross-referencing the paper's Fig. 6 importance ranking
BAND_S2_NAMES = {"nbart_blue": "B2", "nbart_green": "B3", "nbart_red": "B4",
                 "nbart_red_edge_1": "B5", "nbart_red_edge_2": "B6", "nbart_red_edge_3": "B7",
                 "nbart_nir_1": "B8", "nbart_nir_2": "B8A", "nbart_swir_2": "B11",
                 "nbart_swir_3": "B12"}

INDEX_FEATURES = ["ndvi", "evi", "savi", "msavi", "ndwi", "nmdi", "ndti", "sti", "cai",
                  "ndre1", "ndre2", "cire", "gndvi"]


def compute_indices(get):
    """Return {name: array} given `get(band_name) -> array-like`. Works for pandas Series and
    xarray DataArrays alike, since both support the same arithmetic and np.sqrt."""
    blue, green, red = get("nbart_blue"), get("nbart_green"), get("nbart_red")
    re1, re2 = get("nbart_red_edge_1"), get("nbart_red_edge_2")
    nir, nir2 = get("nbart_nir_1"), get("nbart_nir_2")
    swir2, swir3 = get("nbart_swir_2"), get("nbart_swir_3")

    out = {}
    out["ndvi"] = (nir - red) / (nir + red)
    out["evi"] = 2.5 * (nir - red) / (nir + 6 * red - 7.5 * blue + 1)
    out["savi"] = 1.5 * (nir - red) / (nir + red + 0.5)
    out["msavi"] = (2 * nir + 1 - np.sqrt(np.maximum((2 * nir + 1) ** 2 - 8 * (nir - red), 0))) / 2
    out["ndwi"] = (green - nir) / (green + nir)
    out["nmdi"] = (nir - (swir2 - swir3)) / (nir + (swir2 - swir3))
    # SWIR pair: what separates senesced (dry) matter from green cover
    out["ndti"] = (swir2 - swir3) / (swir2 + swir3)
    out["sti"] = swir2 / swir3
    out["cai"] = 0.5 * (swir2 + swir3) - nir2
    # red-edge: the paper's permutation importance put NIR and red-edge at the top
    out["ndre1"] = (nir - re1) / (nir + re1)
    out["ndre2"] = (nir - re2) / (nir + re2)
    out["cire"] = nir / re1 - 1
    out["gndvi"] = (nir - green) / (nir + green)
    return out


def add_indices_df(df, suffix="_mean"):
    """Training path: band means live in columns named e.g. 'nbart_red_mean'."""
    vals = compute_indices(lambda b: df[f"{b}{suffix}"])
    for k, v in vals.items():
        df[k] = v
    return df


def add_indices_xr(ds):
    """Prediction path: bands are data variables of an xarray Dataset."""
    vals = compute_indices(lambda b: ds[b])
    for k, v in vals.items():
        ds[k] = v
    return ds


def band_feature_names(suffix="_mean"):
    return [f"{b}{suffix}" for b in BANDS]
