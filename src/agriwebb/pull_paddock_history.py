import datetime
from pathlib import Path

import pandas as pd
import snowflake.connector

from credentials import password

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

cursor.execute("""
SELECT FARM_ID, ENCRYPTED_FARM_ID, PADDOCK_ID, ENCRYPTED_PADDOCK_ID, TITLE, CROP_TYPE,
       PASTURE_STATE, LATITUDE, LONGITUDE, AREA_DATE, CREATION_DATE, LAST_MODIFIED_DATE,
       ST_ASWKT(GEOMETRY) AS WKT
FROM FORAGECASTER_PROD.PADDOCK_SOURCE.BETA_PADDOCKS_HISTORY
""")
columns = [col[0] for col in cursor.description]
rows = cursor.fetchall()
df = pd.DataFrame(rows, columns=columns)
for col in df.columns:
    if df[col].map(lambda x: isinstance(x, (bytes, bytearray))).any():
        df[col] = df[col].apply(lambda x: x.hex() if isinstance(x, (bytes, bytearray)) else x)

out = outdir / f"beta_paddocks_history_{today}.csv"
df.to_csv(out, index=False)
print(f"Saved {out} ({len(df)} rows, {df['PADDOCK_ID'].nunique()} distinct paddocks)")
conn.close()
