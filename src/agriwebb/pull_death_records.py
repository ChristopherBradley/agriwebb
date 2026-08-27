#!/usr/bin/env python3
"""
Pull livestock death records for the AgriWebb beta-farm cohort, joined to the paddock the
animal was in when it died — the input for comparing mortality against tree cover.

WHY THIS IS SLOW, AND WHY THE FILTER LOOKS ODD. `DEATH_RECORD_IAM`/`_MOB` and
`PADDOCK_LOAD_HISTORIES` are thin views over AgriWebb's *national* production tables, joined
against anonymisation lookups; the encrypted `FARM_ID` we can filter on is computed AFTER that
join, so Snowflake cannot push a `WHERE FARM_ID IN (...)` down to the base tables. Every query
therefore joins the full national dataset before restricting to our 114 beta farms — a scoped
`LIMIT 3` still times out at 30 s on the X-Small `FORAGECASTER_WH`. Hence the long
STATEMENT_TIMEOUT below; do not "optimise" this by adding more WHERE clauses and expecting it
to get faster.

NEITHER DEATH VIEW CARRIES A PADDOCK_ID. The paddock is recovered from
`PADDOCK_LOAD_HISTORIES`, which gives FARM_ID + LIVESTOCK_ID + PADDOCK_ID + START/END_DATE:
a death is attributed to the paddock whose occupancy window contains the observation date.
An animal with no matching window is kept with a NULL paddock rather than dropped, so the
join rate is visible downstream instead of silently shrinking the sample.

MFA: blocks on a Duo Mobile push, same as export_beta_paddocks.py.

    python3 pull_death_records.py
"""
import datetime
import time
from pathlib import Path

import pandas as pd
import snowflake.connector

from credentials import password

REPO = Path(__file__).resolve().parents[2]
outdir = REPO / "data" / "raw" / "agriwebb"
outdir.mkdir(parents=True, exist_ok=True)
today = datetime.date.today().isoformat()

beta = pd.read_csv(outdir / "beta_records_2026-08-26.csv")
farm_ids = beta["ENCRYPTED_FARM_ID"].dropna().unique().tolist()
print(f"Scoping to {len(farm_ids)} beta farms")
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


def hexify(df):
    for col in df.columns:
        if df[col].map(lambda x: isinstance(x, (bytes, bytearray))).any():
            df[col] = df[col].apply(lambda x: x.hex() if isinstance(x, (bytes, bytearray)) else x)
    return df


def run(label, sql):
    t = time.time()
    print(f"\n>> {label} ...", flush=True)
    cur.execute(sql)
    df = hexify(pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description]))
    print(f"   {len(df)} rows in {time.time() - t:.0f}s", flush=True)
    return df


df_iam = run("death records (individual animals)", f"""
SELECT RECORD_ID, FARM_ID, ID_IAM, OBSERVATION_DATE, DISPOSAL_DATE,
       FATE_CODE, FATE_DETAILS, FATE_REASON, IS_DELETED
FROM FORAGECASTER_PROD.LIVESTOCK_SOURCE.DEATH_RECORD_IAM
WHERE FARM_ID IN ({in_list})
""")
df_iam.to_csv(outdir / f"death_records_iam_{today}.csv", index=False)

df_mob = run("death records (mobs/groups)", f"""
SELECT RECORD_ID, FARM_ID, ID_MOB, OBSERVATION_DATE, DISPOSAL_DATE, HEAD_COUNT,
       FATE_CODE, FATE_DETAILS, FATE_REASON, GROUP_FATE_HEAD_COUNT_METHOD, IS_DELETED
FROM FORAGECASTER_PROD.LIVESTOCK_SOURCE.DEATH_RECORD_MOB
WHERE FARM_ID IN ({in_list})
""")
df_mob.to_csv(outdir / f"death_records_mob_{today}.csv", index=False)

df_load = run("paddock occupancy windows", f"""
SELECT FARM_ID, PADDOCK_ID, LIVESTOCK_ID, LIVESTOCK_TYPE, HEAD_COUNT,
       START_DATE, END_DATE, DAY_COUNT
FROM FORAGECASTER_PROD.PADDOCK_SOURCE.PADDOCK_LOAD_HISTORIES
WHERE FARM_ID IN ({in_list})
""")
df_load.to_csv(outdir / f"paddock_load_histories_{today}.csv", index=False)

conn.close()
print(f"\nSaved to {outdir}")
print(f"Elapsed: {time.time() - start:.0f}s")
