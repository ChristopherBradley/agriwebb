#!/usr/bin/env python3
"""
Follow-up to Block 0 of output/EXPERIMENT_PLAN.md (Revision 2): pulls PADDOCK_LOAD_HISTORIES,
which EXPERIMENT_PLAN.md (line 91, 174) called for in the same Duo session as pull_biomass_block0.py
but was missed there. Feeds R011 (stocking-rate first-stage placebo) and B0.4(b)'s never-stocked
paddock stratum.

Join-key gate already passed in pull_biomass_block0.py (b0_1_joinkey_gate.json) -- not repeated
here. Same chunked WHERE...IN pattern as pull_biomass_block0.py (read-only role, no staging table).
Schema from the archived Stage 1-5 probe (death_schema_probe.json):
DAY_COUNT, END_DATE, FARM_ID, HEAD_COUNT, LIVESTOCK_ID, LIVESTOCK_TYPE, LOAD_CHANGE_MJ_PER_DAY,
LOAD_MJ_PER_DAY, PADDOCK_ID, START_DATE.
"""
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

OUT = Path("output/experiment/data")
OUT.mkdir(parents=True, exist_ok=True)

BETA_RECORDS_LOCAL = Path(
    "/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_records_2026-08-26.csv")

CHUNK_SIZE = 1500


def main():
    t0 = time.time()
    log = {"started": time.strftime("%Y-%m-%dT%H:%M:%S")}

    beta = pd.read_csv(BETA_RECORDS_LOCAL)
    beta_ids = sorted(beta["ENCRYPTED_PADDOCK_ID"].dropna().str.upper().unique().tolist())
    print(f"Loaded {len(beta_ids)} unique beta paddock ENCRYPTED_PADDOCK_ID from local file")
    log["n_local_beta_paddock_ids"] = len(beta_ids)
    id_chunks = [beta_ids[i:i + CHUNK_SIZE] for i in range(0, len(beta_ids), CHUNK_SIZE)]

    conn = snowflake.connector.connect(
        user="ANU_CHRISTOPHER", password=password, account="pawhkoa-mp20061",
        warehouse="FORAGECASTER_WH", database="FORAGECASTER_PROD", schema="PADDOCK_SOURCE")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")

    name = "paddock_load_histories_beta"
    out_path = OUT / f"{name}.parquet"
    chunk_dir = OUT / f"_chunks_{name}"
    chunk_dir.mkdir(exist_ok=True)
    frames = []
    for i, chunk in enumerate(id_chunks):
        chunk_path = chunk_dir / f"chunk{i:03d}.parquet"
        if chunk_path.exists():
            df = pd.read_parquet(chunk_path)
            print(f"  chunk {i + 1}/{len(id_chunks)}: {len(df):,} rows (cached)")
        else:
            chunk_ids_sql = ",".join(f"'{x}'" for x in chunk)
            sql = f"""
                SELECT HEX_ENCODE(FARM_ID) AS FARM_ID, HEX_ENCODE(PADDOCK_ID) AS PADDOCK_ID,
                       START_DATE, END_DATE, DAY_COUNT, HEAD_COUNT, LIVESTOCK_ID, LIVESTOCK_TYPE,
                       LOAD_MJ_PER_DAY, LOAD_CHANGE_MJ_PER_DAY
                FROM FORAGECASTER_PROD.PADDOCK_SOURCE.PADDOCK_LOAD_HISTORIES
                WHERE HEX_ENCODE(PADDOCK_ID) IN ({chunk_ids_sql})
            """
            cur.execute(sql)
            df = cur.fetch_pandas_all()
            df.to_parquet(chunk_path, index=False)
            print(f"  chunk {i + 1}/{len(id_chunks)}: {len(df):,} rows")
        frames.append(df)

    df_all = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    df_all.to_parquet(out_path, index=False)
    for f in chunk_dir.glob("chunk*.parquet"):
        f.unlink()
    chunk_dir.rmdir()
    print(f"{name}: {len(df_all):,} rows total -> {out_path}")
    log[name] = {"n_rows": len(df_all), "path": str(out_path)}

    cur.close(); conn.close()
    log["elapsed_s"] = time.time() - t0
    (OUT / "b0_paddock_load_histories_log.json").write_text(json.dumps(log, indent=2))
    print(f"\nDone. Total elapsed: {log['elapsed_s']:.1f}s")


if __name__ == "__main__":
    main()
