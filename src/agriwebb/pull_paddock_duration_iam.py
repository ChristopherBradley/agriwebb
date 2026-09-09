#!/usr/bin/env python3
"""
Chunked scoped pull of LIVESTOCK_SOURCE.PADDOCK_DURATION_IAM, the one piece of
pull_paddock_duration.py that hasn't completed -- two prior attempts (unchunked, all 114 beta
farms in one query) died partway from memory pressure on the login node, reaching only 946K rows
of an unknown larger total on the second (already using the fixed HEX_ENCODE()+fetch_pandas_batches
pattern -- see nci-pbs-not-login-node memory). MOB already completed successfully
(paddock_duration_mob_2026-08-31.csv, 375,368 rows) and is not touched here.

Chunks the 114 beta FARM_IDs into groups so each individual query's result set is far smaller,
mirroring pull_paddock_load_histories_block0.py's CHUNK_SIZE pattern (there chunked over paddock
IDs; here over farm IDs, since that's the only pushdown-ineffective filter available on this view).
Each chunk is written to its own file and skipped if it already exists, so this is resumable across
attempts -- run this under PBS this time (mem well above what a single 15-farm chunk needs), not
the login node.

    python3 -u pull_paddock_duration_iam.py
"""
import datetime
import json
import sys
import time
from pathlib import Path

import pandas as pd
import snowflake.connector

sys.path.insert(0, str(Path(__file__).parent))
try:
    from credentials import password
except ImportError:
    sys.exit("credentials.py not found in src/agriwebb/")

BETA_RECORDS_LOCAL = Path(
    "/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_records_2026-08-26.csv")
RAW_OUT = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb")
SCOPE_OUT = Path("output/data-scoping")
SCOPE_OUT.mkdir(parents=True, exist_ok=True)
CHUNK_DIR = RAW_OUT / "_chunks_paddock_duration_iam"
CHUNK_DIR.mkdir(exist_ok=True)

CHUNK_SIZE = 15

SELECT_SQL = """
    HEX_ENCODE(RECORD_ID_IAM) AS RECORD_ID_IAM,
    HEX_ENCODE(RECORD_GROUP_ID_IAM) AS RECORD_GROUP_ID_IAM,
    HEX_ENCODE(FARM_ID) AS FARM_ID,
    HEX_ENCODE(ID_IAM) AS ID_IAM,
    VERSION,
    HEX_ENCODE(SOURCE_LOCATION_ID) AS SOURCE_LOCATION_ID,
    HEX_ENCODE(DESTINATION_LOCATION_ID) AS DESTINATION_LOCATION_ID,
    SOURCE_PADDOCK_ENTRY_DATE,
    SOURCE_PADDOCK_EXIT_DATE,
    DAYS_ON_SOURCE_LOCATION
"""


def main():
    t0 = time.time()
    today = datetime.date.today().isoformat()
    beta = pd.read_csv(BETA_RECORDS_LOCAL)
    farm_hex = sorted(beta["ENCRYPTED_FARM_ID"].dropna().str.upper().unique().tolist())
    chunks = [farm_hex[i:i + CHUNK_SIZE] for i in range(0, len(farm_hex), CHUNK_SIZE)]
    print(f"Loaded {len(farm_hex)} unique beta farm IDs -> {len(chunks)} chunks of <= {CHUNK_SIZE}",
          flush=True)

    todo = [i for i, c in enumerate(chunks) if not (CHUNK_DIR / f"chunk{i:03d}.csv").exists()]
    print(f"{len(chunks) - len(todo)}/{len(chunks)} chunks already done, {len(todo)} to pull",
          flush=True)
    if not todo:
        print("Nothing to do -- all chunks already pulled.", flush=True)
    else:
        conn = snowflake.connector.connect(
            user="ANU_CHRISTOPHER", password=password, account="pawhkoa-mp20061",
            warehouse="FORAGECASTER_WH", database="FORAGECASTER_PROD")
        cur = conn.cursor()
        cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 1200")
        print("Connected, statement timeout set to 1200s", flush=True)

        for i in todo:
            chunk = chunks[i]
            chunk_path = CHUNK_DIR / f"chunk{i:03d}.csv"
            in_list = ",".join(f"'{h}'" for h in chunk)
            sql = f"""
                SELECT {SELECT_SQL}
                FROM FORAGECASTER_PROD.LIVESTOCK_SOURCE.PADDOCK_DURATION_IAM
                WHERE HEX_ENCODE(FARM_ID) IN ({in_list})
            """
            print(f"\n>> chunk {i + 1}/{len(chunks)} ({len(chunk)} farms) ...", flush=True)
            t = time.time()
            try:
                cur.execute(sql)
                n_rows = 0
                first = True
                for batch in cur.fetch_pandas_batches():
                    batch.to_csv(chunk_path, mode="w" if first else "a", header=first, index=False)
                    first = False
                    n_rows += len(batch)
                elapsed = time.time() - t
                print(f"   {n_rows:,} rows in {elapsed:.0f}s -> {chunk_path}", flush=True)
            except Exception as e:
                elapsed = time.time() - t
                print(f"   FAILED after {elapsed:.0f}s -- {e}", flush=True)
                print("   (already-completed chunks are safe; rerun this script to resume)", flush=True)
                break

        cur.close(); conn.close()

    done_chunks = sorted(CHUNK_DIR.glob("chunk*.csv"))
    print(f"\n{len(done_chunks)}/{len(chunks)} chunks on disk", flush=True)
    if len(done_chunks) == len(chunks):
        frames = [pd.read_csv(p) for p in done_chunks]
        df_all = pd.concat(frames, ignore_index=True)
        out_path = RAW_OUT / f"paddock_duration_iam_{today}.csv"
        df_all.to_csv(out_path, index=False)
        print(f"ALL CHUNKS DONE: {len(df_all):,} rows -> {out_path}", flush=True)
        for p in done_chunks:
            p.unlink()
        CHUNK_DIR.rmdir()
    else:
        print("Not all chunks done yet -- rerun to continue.", flush=True)

    print(f"\nTotal elapsed: {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
