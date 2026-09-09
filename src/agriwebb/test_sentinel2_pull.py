#!/usr/bin/env python3
"""
Quick validation pull (NOT the pilot itself) -- 2 paddocks, 1 month -- to confirm the DEA
datacube query mechanics work for AgriWebb paddock geometries and to check the real value range
of nbart_* bands before computing EVI at scale (shelterbelts' merge_inputs_outputs.py computes EVI
directly on nbart_* with no /10000 rescale; need to confirm whether that's because load_ard already
returns reflectance in [0,1] or raw DNs, since this changes the EVI formula's correctness).

Run directly (not via PBS) -- small enough to finish in well under the login-node's 5 min
guidance. Must run under the DEA sandbox module, NOT the shelterbelts conda env:
  module use /g/data/v10/public/modules/modulefiles && module load dea/20231204
  python3 src/agriwebb/test_sentinel2_pull.py
"""
import geopandas as gpd
import numpy as np

import datacube
from dea_tools.datahandling import load_ard

GPKG = "output/experiment/data/shadow_pilot_paddocks.gpkg"
BUFFER_M = 250


def main():
    gdf = gpd.read_file(GPKG).iloc[:2]
    gdf_3577 = gdf.to_crs("EPSG:3577")
    gdf_3577["geometry"] = gdf_3577.geometry.buffer(BUFFER_M)
    gdf_buf_4326 = gdf_3577.to_crs("EPSG:4326")

    dc = datacube.Datacube(app="test_pull")
    for i, row in gdf_buf_4326.iterrows():
        minx, miny, maxx, maxy = row.geometry.bounds
        query = {
            "y": (miny, maxy), "x": (minx, maxx),
            "time": ("2024-01-01", "2024-02-01"),
            "resolution": (-10, 10), "crs": "epsg:4326", "output_crs": "EPSG:3857",
            "group_by": "solar_day",
        }
        print(f"\n=== Paddock {row['PADDOCK_ID']} bbox={row.geometry.bounds} ===", flush=True)
        ds = load_ard(
            dc=dc, products=["ga_s2am_ard_3", "ga_s2bm_ard_3", "ga_s2cm_ard_3"],
            cloud_mask="s2cloudless", min_gooddata=0.9,
            measurements=["nbart_blue", "nbart_green", "nbart_red", "nbart_nir_1"],
            **query,
        )
        print(ds)
        for band in ["nbart_blue", "nbart_red", "nbart_nir_1"]:
            arr = ds[band].values
            print(f"{band}: dtype={arr.dtype}, min={np.nanmin(arr)}, max={np.nanmax(arr)}, "
                  f"mean={np.nanmean(arr):.1f}")

        B8, B4, B2 = ds["nbart_nir_1"], ds["nbart_red"], ds["nbart_blue"]
        evi_raw = 2.5 * ((B8 - B4) / (B8 + 6 * B4 - 7.5 * B2 + 1))
        evi_scaled = 2.5 * ((B8 / 10000 - B4 / 10000) / (B8 / 10000 + 6 * B4 / 10000 - 7.5 * B2 / 10000 + 1))
        print(f"EVI (no rescale): min={float(evi_raw.min()):.4f}, max={float(evi_raw.max()):.4f}, "
              f"median={float(evi_raw.median()):.4f}")
        print(f"EVI (/10000 rescale): min={float(evi_scaled.min()):.4f}, max={float(evi_scaled.max()):.4f}, "
              f"median={float(evi_scaled.median()):.4f}")


if __name__ == "__main__":
    main()
