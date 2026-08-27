# +
# Download paddock boundaries, and seed/harvest crop-type history, for all AgriWebb beta farms.
#
# Access is restricted to the beta paddock dataset (FORAGECASTER_PROD.PADDOCK_SOURCE) -
# researcher role does not have broader database access.
#
# Web UI: https://app.snowflake.com/pawhkoa/mp20061
#
# NOTE: authenticator='externalbrowser' does NOT work for this account - it redirects to the
# Google Workspace SSO federation instead of native Snowflake login, and there's no way to reach
# the ANU_CHRISTOPHER + Duo login from there. Confirmed 2026-08-24.
#
# Default (username/password) auth works, but MFA is enforced as of 23 June 2025: this call
# blocks and sends a Duo Mobile push notification that must be approved within the connector's
# login_timeout window (default ~60s), so keep your phone handy when running this script.
# -

import time
import datetime
from pathlib import Path

start_time = time.time()

import snowflake.connector
import geopandas as gpd
from shapely import wkt
import pandas as pd

from credentials import password

# PADDOCK_SOURCE is the live, continually-updating schema (views onto current data).
# The dated schemas (PADDOCK_10_24_2024, PADDOCK_12_13_2024, ...) are frozen snapshots -
# do not use those for a fresh export.
outdir = Path(__file__).resolve().parents[2] / "data" / "raw" / "agriwebb"
outdir.mkdir(parents=True, exist_ok=True)
today = datetime.date.today().isoformat()

conn = snowflake.connector.connect(
    user='ANU_CHRISTOPHER',
    password=password,
    account='pawhkoa-mp20061',
    warehouse='FORAGECASTER_WH',
    database='FORAGECASTER_PROD',
    schema='PADDOCK_SOURCE',
)
cursor = conn.cursor()


def hexify(df):
    """Snowflake BINARY columns arrive as bytes/bytearray; encode to hex BEFORE writing to
    CSV, or pandas round-trips them as unusable `bytearray(b'...')` string reprs."""
    for col in df.columns:
        if df[col].map(lambda x: isinstance(x, (bytes, bytearray))).any():
            df[col] = df[col].apply(lambda x: x.hex() if isinstance(x, (bytes, bytearray)) else x)
    return df


# Selecting all the columns from beta_paddocks
cursor.execute("""
SELECT FARM_ID, ENCRYPTED_FARM_ID, PADDOCK_ID, ENCRYPTED_PADDOCK_ID, TITLE, CROP_TYPE, PASTURE_STATE, LATITUDE, LONGITUDE, CREATION_DATE, LAST_MODIFIED_DATE, ST_ASWKT(GEOMETRY) AS WKT
FROM FORAGECASTER_PROD.PADDOCK_SOURCE.BETA_PADDOCKS
""")
columns = [col[0] for col in cursor.description]
rows = cursor.fetchall()
df_beta = hexify(pd.DataFrame(rows, columns=columns))
df_beta.to_csv(outdir / f"beta_records_{today}.csv", index=False)
df_beta_original = df_beta

# Selecting all the columns from the seed and harvest records
cursor.execute("""
SELECT FARM_ID, PADDOCK_ID, RECORD_ID, CROP_TYPE, APPLICATION_DATE, YIELD_KG_PER_HA
FROM FORAGECASTER_PROD.PADDOCK_SOURCE.HARVEST_RECORD
""")
columns = [col[0] for col in cursor.description]
rows = cursor.fetchall()
df_harvest = hexify(pd.DataFrame(rows, columns=columns))
df_harvest.to_csv(outdir / f"harvest_records_{today}.csv", index=False)
df_harvest_original = df_harvest

cursor.execute("""
SELECT FARM_ID, PADDOCK_ID, RECORD_ID, GRASS_TYPE, APPLICATION_DATE
FROM FORAGECASTER_PROD.PADDOCK_SOURCE.SEED_RECORD
""")
columns = [col[0] for col in cursor.description]
rows = cursor.fetchall()
df_seed = hexify(pd.DataFrame(rows, columns=columns))
df_seed.to_csv(outdir / f"seed_records_{today}.csv", index=False)
df_seed_original = df_seed

# Making the beta columns match the seeding and harvesting column names
beta_columns_mapping = {
    "FARM_ID": "unencryped_farm_id",
    "ENCRYPTED_FARM_ID": "FARM_ID",
    "PADDOCK_ID": "unencryped_paddock_id",
    "ENCRYPTED_PADDOCK_ID": "PADDOCK_ID",
}
beta_columns_filtered = ['PADDOCK_ID', 'CREATION_DATE', 'LAST_MODIFIED_DATE', 'TITLE', 'CROP_TYPE', 'PASTURE_STATE', 'LATITUDE', 'LONGITUDE', 'WKT']
df_beta = df_beta_original.rename(columns=beta_columns_mapping)[beta_columns_filtered]

seed_columns_mapping = {
    'APPLICATION_DATE': 'SOWING_DATE',
    'GRASS_TYPE': 'SOWING_CROP_TYPE',
}
seed_columns_filtered = ["PADDOCK_ID", 'SOWING_CROP_TYPE', 'SOWING_DATE']
df_seed = df_seed.rename(columns=seed_columns_mapping)[seed_columns_filtered]

harvest_columns = {
    'APPLICATION_DATE': 'HARVEST_DATE',
    'CROP_TYPE': 'HARVEST_CROP_TYPE',
}
harvest_columns_filtered = ["PADDOCK_ID", 'HARVEST_CROP_TYPE', 'HARVEST_DATE', 'YIELD_KG_PER_HA']
df_harvest = df_harvest.rename(columns=harvest_columns)[harvest_columns_filtered]

# Convert from bytes to hex so I can merge them
df_seed['PADDOCK_ID'] = df_seed['PADDOCK_ID'].apply(lambda x: x.hex() if isinstance(x, (bytes, bytearray)) else x)
df_harvest['PADDOCK_ID'] = df_harvest['PADDOCK_ID'].apply(lambda x: x.hex() if isinstance(x, (bytes, bytearray)) else x)
df_beta['PADDOCK_ID'] = df_beta['PADDOCK_ID'].apply(lambda x: x.hex() if isinstance(x, (bytes, bytearray)) else x)

# Inner join on Paddock_ID to find just the beta paddocks with sowing and harvest dates
df_beta_seed = df_beta.merge(df_seed)
df_beta_harvest = df_beta.merge(df_harvest)

# Concat the sowing and harvest dataframes
df_beta_combined = pd.concat([df_beta_seed, df_beta_harvest]).drop_duplicates()
df_beta_combined.to_csv(outdir / "beta_sowing_harvest.csv", index=False)

# Some stats about the data we have
print("Total number of paddock harvest dates:", len(df_harvest.drop_duplicates()))
print("Total number of paddock yield:", len(df_harvest.drop_duplicates()['YIELD_KG_PER_HA'][df_harvest.drop_duplicates()['YIELD_KG_PER_HA'] > 0]))
print("Total number of paddock sowing dates:", len(df_seed.drop_duplicates()))
print("Number of beta paddocks:", len(df_beta.drop_duplicates()))
print("Number of beta paddock harvest dates:", len(df_beta_harvest.drop_duplicates()))
print("Number of beta paddock yields:", len(df_beta_harvest.drop_duplicates()['YIELD_KG_PER_HA'][df_beta_harvest.drop_duplicates()['YIELD_KG_PER_HA'] > 0]))
print("Number of beta paddock sowing dates:", len(df_beta_seed.drop_duplicates()))

# Save as a geopackage for viewing in QGIS
n_missing_geom = df_beta_combined['WKT'].isna().sum()
if n_missing_geom:
    print(f"Dropping {n_missing_geom} rows with no boundary geometry recorded")
    df_beta_combined = df_beta_combined.dropna(subset=['WKT'])
gdf = gpd.GeoDataFrame(df_beta_combined, geometry=df_beta_combined['WKT'].apply(wkt.loads), crs='EPSG:4326').drop(columns=["WKT"])
gdf['YIELD_KG_PER_HA'] = gdf['YIELD_KG_PER_HA'].astype(float)
gdf.to_file(outdir / "beta_sowing_harvest.gpkg")

# Export the beta paddock boundaries (all current beta paddocks, not just ones with crop records)
cursor.execute("""
SELECT DISTINCT PADDOCK_ID, ST_ASWKT(GEOMETRY) AS WKT
FROM FORAGECASTER_PROD.PADDOCK_SOURCE.BETA_PADDOCKS;
""")
rows = cursor.fetchall()
paddock_columns = [col[0] for col in cursor.description]

df = pd.DataFrame(rows, columns=paddock_columns)
n_missing_geom = df['WKT'].isna().sum()
if n_missing_geom:
    print(f"Dropping {n_missing_geom} rows with no boundary geometry recorded")
    df = df.dropna(subset=['WKT'])
gdf = gpd.GeoDataFrame(df.drop(columns=['WKT']), geometry=df['WKT'].apply(wkt.loads), crs='EPSG:4326')

filename = outdir / "paddocks.gpkg"
gdf.to_file(filename, driver="GPKG", layer="PADDOCK_ID")
print("Saved", filename)

conn.close()

end_time = time.time()
print("Elapsed:", end_time - start_time)
