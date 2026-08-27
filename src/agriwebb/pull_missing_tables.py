#!/usr/bin/env python3
"""
One-connection pull of everything Stage 1 and Stage 2 turned out to need. (One Duo push.)

WHAT THIS FIXES, AND WHY EACH ONE IS HERE

1. DEATH_RECORD_MOB **with all five date columns**. The original pull took only OBSERVATION_DATE
   and DISPOSAL_DATE. The schema probe found LATEST_EVENT_DATE, CREATION_DATE and
   LAST_MODIFIED_DATE as well. R049 showed OBSERVATION_DATE carries a working-week signature
   (weekend OR 0.442, p = 2.6e-120), which killed the B6 cold-stress design. If CREATION_DATE is
   the data-entry timestamp and OBSERVATION_DATE is genuinely distinct from it, then the entry
   LAG is directly measurable -- and, crucially, testable against canopy cover. That is the
   difference between "B6 is dead" and "B6 has a measurable, correctable bias".

2. BETA_PADDOCKS -- carries FARM_ID per paddock. Retires the DBSCAN property-cluster proxy that
   every Stage 1 fixed-effect model leans on (validated at homogeneity 0.945, but a proxy).

3. BETA_PADDOCK_TERRAIN -- Stage 2 named within-paddock terrain as the last surviving explanation
   for the positive cover-mortality association and said it would need a DEM. AgriWebb already
   publishes a terrain view for exactly these paddocks.

4. PADDOCK_LOAD_HISTORIES -- the real occupancy panel. B6 currently reconstructs its at-risk set
   from the union of death-record spans, which is conditioned on deaths having happened. This
   replaces that with actual stocking.

SENSITIVE DATA GOES TO /scratch, NEVER TO /home. The repo lives on /home and syncs; raw grower
data must not. This is the same rule the sync script's excludes enforce.

Queries are slow for a structural reason (LIVESTOCK_DEATHS.md): these views join AgriWebb's
national tables and only expose the encrypted FARM_ID after the join, so WHERE cannot be pushed
down. Everything is pulled whole and filtered locally. Each pull is independent and written to
disk immediately, so one failure does not cost the others.
"""
import datetime
import json
import sys
import time
from pathlib import Path

import pandas as pd
import snowflake.connector

sys.path.insert(0, str(Path(__file__).parent))
from credentials import password

RAW = Path("/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb")
OUT = Path("output/experiment/data")
TODAY = datetime.date.today().isoformat()


def hexify(df):
    """BINARY columns must be hex-encoded BEFORE to_csv, or pandas round-trips them as
    unusable bytearray(b'...') string reprs."""
    for c in df.columns:
        if df[c].map(lambda x: isinstance(x, (bytes, bytearray))).any():
            df[c] = df[c].apply(lambda x: x.hex() if isinstance(x, (bytes, bytearray)) else x)
    return df


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    conn = snowflake.connector.connect(
        user="ANU_CHRISTOPHER", password=password, account="pawhkoa-mp20061",
        warehouse="FORAGECASTER_WH", database="FORAGECASTER_PROD")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
    report = {}

    # --- metadata first: instant, and tells us what the new views actually contain
    for obj in ("PADDOCK_SOURCE.BETA_PADDOCK_TERRAIN",
                "PADDOCK_SOURCE.BETA_PADDOCKS",
                "PADDOCK_SOURCE.ANIMAL_LOAD_PER_PADDOCK_DAILY",
                "PADDOCK_SOURCE.AW_PADDOCKS_CLIMATE"):
        try:
            cur.execute(f"SHOW COLUMNS IN VIEW FORAGECASTER_PROD.{obj}")
            cols = [r[2] for r in cur.fetchall()]
            report[obj] = cols
            print(f"{obj}: {len(cols)} cols -> {cols}", flush=True)
        except Exception as e:
            report[f"{obj}_error"] = str(e)
            print(f"{obj}: ERROR {e}", flush=True)
    (OUT / "schema_probe_extra.json").write_text(json.dumps(report, indent=2, default=str))

    pulls = [
        ("death_records_mob_alldates", """
            SELECT RECORD_ID, FARM_ID, ID_MOB, HEAD_COUNT, RECORD_TYPE,
                   OBSERVATION_DATE, DISPOSAL_DATE,
                   LATEST_EVENT_DATE, CREATION_DATE, LAST_MODIFIED_DATE,
                   FATE_CODE, FATE_DETAILS, FATE_REASON,
                   GROUP_FATE_HEAD_COUNT_METHOD, IS_DELETED
            FROM LIVESTOCK_SOURCE.DEATH_RECORD_MOB
            WHERE IS_DELETED = FALSE AND FATE_CODE = 'Dead'"""),
        ("beta_paddocks", "SELECT * FROM PADDOCK_SOURCE.BETA_PADDOCKS"),
        ("beta_paddock_terrain", "SELECT * FROM PADDOCK_SOURCE.BETA_PADDOCK_TERRAIN"),
        ("paddock_load_histories", "SELECT * FROM PADDOCK_SOURCE.PADDOCK_LOAD_HISTORIES"),
    ]

    for name, sql in pulls:
        t = time.time()
        try:
            cur.execute(sql)
            df = pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
            df = hexify(df)
            path = RAW / f"{name}_{TODAY}.csv"
            df.to_csv(path, index=False)
            print(f"  {name}: {len(df):,} rows x {len(df.columns)} cols "
                  f"in {time.time()-t:.0f}s -> {path}", flush=True)
            report[f"{name}_rows"] = int(len(df))
        except Exception as e:
            print(f"  {name}: FAILED after {time.time()-t:.0f}s -- {e}", flush=True)
            report[f"{name}_error"] = str(e)

    (OUT / "pull_report.json").write_text(json.dumps(report, indent=2, default=str))
    cur.close(); conn.close()
    print("\ndone")


if __name__ == "__main__":
    main()
