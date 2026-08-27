#!/usr/bin/env python3
"""
Chunked pull of the exposure panels. (One Duo push.)

WHY CHUNKED. The Stage 3 attempt at PADDOCK_LOAD_HISTORIES was killed by the gadi login node:
the script held a 1 M-row death DataFrame while fetching a 2.7 M-row table. Nothing here is ever
fully resident -- rows stream through `fetchmany` straight to CSV, so peak memory is one chunk.

WHAT AND WHY
  PADDOCK_LOAD_HISTORIES        occupancy spans. B6 currently reconstructs its at-risk set from
                                the union of death-record spans, which is conditioned on deaths
                                having happened. This is the real thing.
  ANIMAL_LOAD_PER_PADDOCK_DAILY daily head per paddock PER SPECIES. Stage 1's exposure is a single
                                paddock total, forcing the `MAIN_SPECIES` label that mislabels
                                1,397 mixed paddocks. This gives species-specific MONTHLY exposure,
                                which is what the lambing-season test needs.

Both are national views, so each is sized with a COUNT first rather than pulled blind.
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
CHUNK = 200_000


def stream_to_csv(cur, sql, path, label):
    t = time.time()
    cur.execute(sql)
    cols = [c[0] for c in cur.description]
    n = 0
    first = True
    with open(path, "w", newline="") as fh:
        while True:
            rows = cur.fetchmany(CHUNK)
            if not rows:
                break
            df = pd.DataFrame(rows, columns=cols)
            for c in df.columns:
                if df[c].map(lambda x: isinstance(x, (bytes, bytearray))).any():
                    df[c] = df[c].apply(lambda x: x.hex() if isinstance(x, (bytes, bytearray)) else x)
            df.to_csv(fh, index=False, header=first)
            first = False
            n += len(df)
            print(f"    {label}: {n:,} rows ({time.time()-t:.0f}s)", flush=True)
    return n, time.time() - t


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    conn = snowflake.connector.connect(
        user="ANU_CHRISTOPHER", password=password, account="pawhkoa-mp20061",
        warehouse="FORAGECASTER_WH", database="FORAGECASTER_PROD")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
    report = {}

    # size first -- these are national views and blind pulls are how the last attempt died
    for label, sql in [
        ("load_histories", "SELECT COUNT(*) FROM PADDOCK_SOURCE.PADDOCK_LOAD_HISTORIES"),
        ("animal_load_daily_2021plus",
         "SELECT COUNT(*) FROM PADDOCK_SOURCE.ANIMAL_LOAD_PER_PADDOCK_DAILY "
         "WHERE OBSERVATION_TIMESTAMP >= '2021-01-01'"),
    ]:
        try:
            t = time.time(); cur.execute(sql); n = cur.fetchone()[0]
            print(f"COUNT {label}: {n:,} rows ({time.time()-t:.0f}s)", flush=True)
            report[f"count_{label}"] = int(n)
        except Exception as e:
            print(f"COUNT {label}: FAILED {e}", flush=True)
            report[f"count_{label}_error"] = str(e)

    pulls = [
        ("paddock_load_histories",
         "SELECT * FROM PADDOCK_SOURCE.PADDOCK_LOAD_HISTORIES"),
        ("animal_load_per_paddock_daily",
         "SELECT FARM_ID, PADDOCK_ID, SPECIES, OBSERVATION_TIMESTAMP, HEAD "
         "FROM PADDOCK_SOURCE.ANIMAL_LOAD_PER_PADDOCK_DAILY "
         "WHERE OBSERVATION_TIMESTAMP >= '2021-01-01' AND HEAD > 0"),
    ]
    for name, sql in pulls:
        path = RAW / f"{name}_{TODAY}.csv"
        try:
            n, el = stream_to_csv(cur, sql, path, name)
            print(f"  {name}: {n:,} rows in {el:.0f}s -> {path}", flush=True)
            report[f"{name}_rows"] = int(n)
        except Exception as e:
            print(f"  {name}: FAILED -- {e}", flush=True)
            report[f"{name}_error"] = str(e)

    (OUT / "exposure_pull_report.json").write_text(json.dumps(report, indent=2, default=str))
    cur.close(); conn.close()
    print("\ndone")


if __name__ == "__main__":
    main()
