#!/usr/bin/env python3
"""
Scoped pull of LIVESTOCK_SOURCE.PADDOCK_DURATION_IAM / PADDOCK_DURATION_MOB for the beta-farm
cohort. Follow-up to probe_paddock_duration.py, which already confirmed the schema (both
BINARY FARM_ID/ID_IAM/ID_MOB/SOURCE_LOCATION_ID/DESTINATION_LOCATION_ID, TIMESTAMP_NTZ
SOURCE_PADDOCK_ENTRY_DATE/EXIT_DATE) and wrote it to
output/data-scoping/paddock_duration_schema_probe.json -- not repeated here.

FIRST TWO ATTEMPTS AT THIS PULL DIED SILENTLY (SIGKILL, no Python exception, no output) --
once under a tool-call timeout, once even when launched fully detached (nohup+disown), which
rules out the tool-call timeout as the cause the second time. The likely real cause: the first
version used `cur.fetchall()` + manual Python-object handling for BINARY columns (6 of MOB's 11
columns), which boxes every row as native Python objects before DataFrame construction -- memory-
heavy enough on a large un-pushed-down national scan to trip an OOM kill. The one script in this
project that successfully pulled a comparably large table (pull_paddock_load_histories_block0.py,
2.6M rows) instead converts BINARY columns to hex *inside the SQL* via HEX_ENCODE() and fetches
with Snowflake's Arrow-based cur.fetch_pandas_batches() -- both applied here. Batches are written
to CSV incrementally as they arrive, so a crash partway still leaves partial rows on disk instead
of losing everything silently again.

Same non-pushdown-FARM_ID trap as pull_death_records.py (these LIVESTOCK_SOURCE views join
national base tables before the encrypted FARM_ID is available to filter on), so a bare LIMIT 5
on PADDOCK_DURATION_IAM alone already timed out at 90s in the probe -- this table looks large/slow
even before considering memory. MOB is pulled first (its sample was fast) so a slow/failing IAM
pull doesn't cost the MOB result.

Run detached (nohup, not the interactive foreground) since a full national scan can run well past
any single tool-call timeout. Duo MFA needs a live shell, so this can't be a PBS batch job.

    nohup python3 -u pull_paddock_duration.py > /path/to/log 2>&1 < /dev/null &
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

# (view, select-list SQL, output filename stem)
PULLS = [
    ("LIVESTOCK_SOURCE.PADDOCK_DURATION_MOB", """
        HEX_ENCODE(RECORD_ID_MOB) AS RECORD_ID_MOB,
        HEX_ENCODE(RECORD_GROUP_ID_MOB) AS RECORD_GROUP_ID_MOB,
        HEX_ENCODE(FARM_ID) AS FARM_ID,
        HEX_ENCODE(ID_MOB) AS ID_MOB,
        VERSION,
        HEX_ENCODE(SOURCE_LOCATION_ID) AS SOURCE_LOCATION_ID,
        HEX_ENCODE(DESTINATION_LOCATION_ID) AS DESTINATION_LOCATION_ID,
        SOURCE_PADDOCK_ENTRY_DATE,
        SOURCE_PADDOCK_EXIT_DATE,
        DAYS_ON_SOURCE_LOCATION,
        HEAD_COUNT
    """, "paddock_duration_mob"),
    ("LIVESTOCK_SOURCE.PADDOCK_DURATION_IAM", """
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
    """, "paddock_duration_iam"),
]


def main():
    t0 = time.time()
    today = datetime.date.today().isoformat()
    beta = pd.read_csv(BETA_RECORDS_LOCAL)
    farm_hex = sorted(beta["ENCRYPTED_FARM_ID"].dropna().str.upper().unique().tolist())
    print(f"Loaded {len(farm_hex)} unique beta farm IDs from local file", flush=True)
    in_list = ",".join(f"'{h}'" for h in farm_hex)

    conn = snowflake.connector.connect(
        user="ANU_CHRISTOPHER", password=password, account="pawhkoa-mp20061",
        warehouse="FORAGECASTER_WH", database="FORAGECASTER_PROD")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
    print("Connected, statement timeout set to 3600s", flush=True)

    log = {"started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    for view, select_sql, name in PULLS:
        sql = f"""
            SELECT {select_sql}
            FROM FORAGECASTER_PROD.{view}
            WHERE HEX_ENCODE(FARM_ID) IN ({in_list})
        """
        out_path = RAW_OUT / f"{name}_{today}.csv"
        print(f"\n>> pulling {view} ...", flush=True)
        t = time.time()
        try:
            cur.execute(sql)
            n_rows = 0
            first = True
            for batch in cur.fetch_pandas_batches():
                batch.to_csv(out_path, mode="w" if first else "a", header=first, index=False)
                first = False
                n_rows += len(batch)
                print(f"   batch: {len(batch):,} rows (total {n_rows:,}), "
                      f"{time.time() - t:.0f}s elapsed", flush=True)
            elapsed = time.time() - t
            print(f"   DONE: {n_rows:,} rows in {elapsed:.0f}s -> {out_path}", flush=True)
            log[view] = {"n_rows": n_rows, "elapsed_s": elapsed, "path": str(out_path)}
        except Exception as e:
            elapsed = time.time() - t
            print(f"   FAILED after {elapsed:.0f}s -- {e}", flush=True)
            log[view] = {"error": str(e), "elapsed_s": elapsed}

    cur.close(); conn.close()
    log["elapsed_s_total"] = time.time() - t0
    (SCOPE_OUT / "paddock_duration_pull_log.json").write_text(json.dumps(log, indent=2, default=str))
    print(f"\nDone. Total elapsed: {log['elapsed_s_total']:.1f}s", flush=True)


if __name__ == "__main__":
    main()
