#!/usr/bin/env python3
"""
Check whether DEATH_RECORD_MOB's documented view-level duplicate-row fan-out (confirmed
nationally in an earlier unscoped pull: 1,029,275 raw rows vs 484,256 distinct RECORD_ID,
~2.13x -- see LIVESTOCK_DEATHS.md) also applies to the 114-beta-farm-scoped pull that fed
attribute_deaths_to_paddocks.py. That original scoped raw CSV (death_records_mob_2026-08-26.csv)
no longer exists on disk, so this re-queries Snowflake directly rather than assuming the
national ratio carries over unchanged. Also checks DEATH_RECORD_IAM for the same issue, since
LIVESTOCK_DEATHS.md only ever flagged MOB as fanning out.

MFA: blocks on a Duo Mobile push, same as pull_death_records.py.

    python3 probe_death_dedup.py
"""
import time
from pathlib import Path

import pandas as pd
import snowflake.connector

from credentials import password

BETA_RECORDS = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_records_2026-08-26.csv")

beta = pd.read_csv(BETA_RECORDS)
farm_ids = beta["ENCRYPTED_FARM_ID"].dropna().unique().tolist()
print(f"Scoping to {len(farm_ids)} beta farms", flush=True)
in_list = ",".join(f"TO_BINARY('{h}','HEX')" for h in farm_ids)

start = time.time()
conn = snowflake.connector.connect(
    user="ANU_CHRISTOPHER",
    password=password,
    account="pawhkoa-mp20061",
    warehouse="FORAGECASTER_WH",
    database="FORAGECASTER_PROD",
)
cur = conn.cursor()
cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")

for label, table in [("MOB", "LIVESTOCK_SOURCE.DEATH_RECORD_MOB"),
                      ("IAM", "LIVESTOCK_SOURCE.DEATH_RECORD_IAM")]:
    t = time.time()
    print(f"\n>> {label}: {table} ...", flush=True)
    cur.execute(f"""
        SELECT COUNT(*) AS total_rows,
               COUNT(DISTINCT RECORD_ID) AS distinct_records
        FROM FORAGECASTER_PROD.{table}
        WHERE FARM_ID IN ({in_list})
    """)
    total, distinct = cur.fetchone()
    ratio = total / distinct if distinct else float("nan")
    print(f"   total_rows={total:,}  distinct_records={distinct:,}  "
          f"ratio={ratio:.3f}  ({time.time() - t:.0f}s)", flush=True)

conn.close()
print(f"\nElapsed: {time.time() - start:.0f}s")
