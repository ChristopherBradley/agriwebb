#!/usr/bin/env python3
"""
Pull which species grazed each beta paddock, from ANIMAL_LOAD_PER_PADDOCK_DAILY.

WHY THIS IS A SEPARATE PULL. `PADDOCK_LOAD_HISTORIES.LIVESTOCK_TYPE` is `iam`/`mob` -- individual
vs group record, NOT sheep vs cattle. Species lives only on ANIMAL_LOAD_PER_PADDOCK_DAILY. It
matters for the shelter question: cold-stress mortality in sheep (off-shears, lambs) is the
classic shelterbelt effect, and pooling sheep with cattle would dilute it.

AGGREGATED SERVER-SIDE ON PURPOSE. The source view is daily x paddock x species and would be
enormous to download whole; we only need each paddock's species composition, so the GROUP BY runs
in Snowflake and only the summary comes back. Same push-down caveat as the other pulls (see
pull_death_records.py) -- the beta-farm filter cannot reach the base tables, so expect ~1 min
even though the result is small.

MFA: blocks on a Duo Mobile push.

    python3 pull_species.py
"""
import datetime
import time
from pathlib import Path

import pandas as pd
import snowflake.connector

from credentials import password

REPO = Path(__file__).resolve().parents[2]
outdir = REPO / "data" / "raw" / "agriwebb"
today = datetime.date.today().isoformat()

beta = pd.read_csv(outdir / "beta_records_2026-08-26.csv")
farm_ids = beta["ENCRYPTED_FARM_ID"].dropna().unique().tolist()
in_list = ",".join(f"TO_BINARY('{h}','HEX')" for h in farm_ids)
print(f"Scoping to {len(farm_ids)} beta farms")

start = time.time()
conn = snowflake.connector.connect(
    user="ANU_CHRISTOPHER", password=password, account="pawhkoa-mp20061",
    warehouse="FORAGECASTER_WH", database="FORAGECASTER_PROD",
)
cur = conn.cursor()
cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")

print(">> species composition per paddock ...", flush=True)
cur.execute(f"""
SELECT FARM_ID, PADDOCK_ID, SPECIES,
       COUNT(*)                        AS DAY_RECORDS,
       MIN(OBSERVATION_TIMESTAMP)      AS FIRST_SEEN,
       MAX(OBSERVATION_TIMESTAMP)      AS LAST_SEEN,
       SUM(HEAD)                       AS HEAD_DAYS,
       AVG(HEAD)                       AS MEAN_HEAD,
       MAX(HEAD)                       AS MAX_HEAD
FROM FORAGECASTER_PROD.PADDOCK_SOURCE.ANIMAL_LOAD_PER_PADDOCK_DAILY
WHERE FARM_ID IN ({in_list})
GROUP BY FARM_ID, PADDOCK_ID, SPECIES
""")
df = pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
for col in df.columns:
    if df[col].map(lambda x: isinstance(x, (bytes, bytearray))).any():
        df[col] = df[col].apply(lambda x: x.hex() if isinstance(x, (bytes, bytearray)) else x)

out = outdir / f"paddock_species_{today}.csv"
df.to_csv(out, index=False)
conn.close()

print(f"   {len(df)} rows in {time.time() - start:.0f}s -> {out}")
print("\nSpecies:", df["SPECIES"].value_counts(dropna=False).to_dict())
print("Distinct paddocks:", df["PADDOCK_ID"].nunique())
