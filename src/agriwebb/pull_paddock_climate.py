#!/usr/bin/env python3
"""
Pull PADDOCK_SOURCE.AW_PADDOCKS_CLIMATE -- SILO daily weather already joined to paddock.

WHY THIS SUPERSEDES THE BARRA-C2 EXTRACTION. `extract_barra_daily.py` (Stage 1/B6) pulled BARRA-C2
at 4 km resolution and nearest-neighbour-matched it to paddock centroids -- a real grid mismatch,
and 12+ minutes of extraction. This view is SILO, already at point resolution and already joined
to PADDOCK_ID server-side, so it needs no spatial matching at all.

NOT YET RUN -- deliberately. Requires a fresh authenticated connection (new Duo push). Written and
ready; run once the user is available to approve.

    python3 pull_paddock_climate.py --start 2021-01-01 --end 2026-03-31
"""
import argparse
import datetime
import sys
import time
from pathlib import Path

import pandas as pd
import snowflake.connector

sys.path.insert(0, str(Path(__file__).parent))
from credentials import password

RAW = Path("/scratch/xe2/cb8590/agriwebb-data/raw/agriwebb")
CHUNK = 500_000


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--start", default="2021-01-01")
    p.add_argument("--end", default="2026-03-31")
    args = p.parse_args()

    RAW.mkdir(parents=True, exist_ok=True)
    conn = snowflake.connector.connect(
        user="ANU_CHRISTOPHER", password=password, account="pawhkoa-mp20061",
        warehouse="FORAGECASTER_WH", database="FORAGECASTER_PROD")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")

    sql = f"""
        SELECT FARM_ID, PADDOCK_ID, DATE, DAILY_RAIN, MAX_TEMP, MIN_TEMP, RH_TMIN, RH_TMAX
        FROM PADDOCK_SOURCE.AW_PADDOCKS_CLIMATE
        WHERE DATE >= '{args.start}' AND DATE <= '{args.end}'"""
    out = RAW / f"aw_paddocks_climate_{datetime.date.today().isoformat()}.csv"
    t = time.time()
    cur.execute(sql)
    cols = [c[0] for c in cur.description]
    n = 0
    with open(out, "w", newline="") as fh:
        first = True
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
            print(f"  {n:,} rows ({time.time()-t:.0f}s)", flush=True)
    print(f"\n{n:,} rows -> {out}  ({time.time()-t:.0f}s)")
    cur.close(); conn.close()


if __name__ == "__main__":
    main()
