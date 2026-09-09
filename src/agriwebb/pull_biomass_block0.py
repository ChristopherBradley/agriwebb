#!/usr/bin/env python3
"""
Block 0 of output/EXPERIMENT_PLAN.md (Revision 2): join-key gate (B0.1) + scoped pull (B0.2)
for the tree-cover/pasture-biomass anchor claim (C1).

ONE CONNECTION, ONE DUO PUSH for everything below, per this project's established
"one-connection pull of everything" pattern (see probe_biomass_weight_schema.py) -- a fresh Duo
push per script would burn the user's Duo-approval window for no reason. B0.1 runs first and is
BLOCKING: if the join key does not resolve, the script stops before the scoped pull.

Join-key risk being tested (EXPERIMENT_PLAN.md item 2): CIBO_HISTORICAL_TSDM_80X80_V3 stores
ENCRYPTED_PADDOCK_ID as BINARY vs. the older V1/BETA_PADDOCKS table's TEXT encoding. Filtering is
done by HEX_ENCODE(ENCRYPTED_PADDOCK_ID) = the (upper-cased) hex string already recovered from
BETA_PADDOCKS in export_beta_paddocks.py's local pull (beta_records_2026-08-26.csv), rather than
assuming the raw bytes are comparable. Snowflake's HEX_ENCODE defaults to uppercase (case=1);
case=0 is lowercase -- easy to get backwards, so both sides are normalized to uppercase here
rather than relying on the case argument alone.

Filtering to ~9.5k beta paddock IDs against a national table: a staging-temp-table + JOIN was
tried first but FORAGECASTER_RESEARCHER has no INSERT/CREATE privilege on PADDOCK_SOURCE, even for
session-scoped temp objects (confirmed by a live 003001/42501 access-control error) -- this role is
read-only. Falls back to chunked `WHERE HEX_ENCODE(...) IN (...)` queries (~1,500 IDs/chunk, well
under Snowflake's statement-size limits) instead, concatenated client-side.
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

GATE_SAMPLE_N = 100


def main():
    t0 = time.time()
    log = {"started": time.strftime("%Y-%m-%dT%H:%M:%S")}

    beta = pd.read_csv(BETA_RECORDS_LOCAL)
    beta_ids = sorted(beta["ENCRYPTED_PADDOCK_ID"].dropna().str.upper().unique().tolist())
    print(f"Loaded {len(beta_ids)} unique beta paddock ENCRYPTED_PADDOCK_ID (hex, upper-cased "
          f"to match Snowflake HEX_ENCODE's default uppercase output) from local file")
    log["n_local_beta_paddock_ids"] = len(beta_ids)

    conn = snowflake.connector.connect(
        user="ANU_CHRISTOPHER", password=password, account="pawhkoa-mp20061",
        warehouse="FORAGECASTER_WH", database="FORAGECASTER_PROD", schema="PADDOCK_SOURCE")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 900")

    # ---------------------------------------------------------------- B0.1: join-key gate
    gate_sample = beta_ids[:GATE_SAMPLE_N]
    id_list_sql = ",".join(f"'{i}'" for i in gate_sample)
    q_gate = f"""
        SELECT COUNT(*) AS n_matched_rows, COUNT(DISTINCT HEX_ENCODE(ENCRYPTED_PADDOCK_ID)) AS n_matched_ids
        FROM FORAGECASTER_PROD.PADDOCK_SOURCE.CIBO_HISTORICAL_TSDM_80X80_V3
        WHERE HEX_ENCODE(ENCRYPTED_PADDOCK_ID) IN ({id_list_sql})
    """
    cur.execute(q_gate)
    n_rows, n_ids = cur.fetchone()
    gate_result = {
        "n_sample_ids": len(gate_sample), "n_matched_rows": int(n_rows), "n_matched_ids": int(n_ids),
        "verdict": "PASS" if n_ids > 0 else "FAIL -- join key does not resolve",
    }
    print("B0.1 join-key gate:", json.dumps(gate_result, indent=2))
    (OUT / "b0_1_joinkey_gate.json").write_text(json.dumps(gate_result, indent=2))
    log["b0_1_joinkey_gate"] = gate_result

    if n_ids == 0:
        print("\nGate FAILED -- running diagnostics in the same connection before giving up "
              "(avoids burning another Duo push just to look around).")
        diag = {}

        cur.execute("""
            SELECT COUNT(*) AS n_rows, COUNT(DISTINCT ENCRYPTED_PADDOCK_ID) AS n_distinct_paddocks,
                   COUNT(DISTINCT ENCRYPTED_FARM_ID) AS n_distinct_farms,
                   MIN(OBSERVATION_DATE) AS min_date, MAX(OBSERVATION_DATE) AS max_date
            FROM FORAGECASTER_PROD.PADDOCK_SOURCE.CIBO_HISTORICAL_TSDM_80X80_V3
        """)
        cols = [c[0] for c in cur.description]
        diag["v3_overview"] = dict(zip(cols, cur.fetchone()))
        diag["v3_overview"] = {k: str(v) for k, v in diag["v3_overview"].items()}
        print("V3 overview:", json.dumps(diag["v3_overview"], indent=2))

        cur.execute("""
            SELECT HEX_ENCODE(ENCRYPTED_PADDOCK_ID) AS hex_id,
                   LENGTH(ENCRYPTED_PADDOCK_ID) AS byte_len
            FROM FORAGECASTER_PROD.PADDOCK_SOURCE.CIBO_HISTORICAL_TSDM_80X80_V3
            LIMIT 5
        """)
        diag["v3_sample_ids"] = [
            {"hex_id": r[0], "byte_len": int(r[1])} for r in cur.fetchall()]
        print("V3 sample IDs:", json.dumps(diag["v3_sample_ids"], indent=2))
        print(f"Local beta ID byte length (from hex string): {len(gate_sample[0]) // 2}")

        # Does the older V1 table (TEXT-encoded) resolve against the same sample instead?
        cur.execute(f"""
            SELECT COUNT(*) AS n_matched_rows,
                   COUNT(DISTINCT UPPER(ENCRYPTED_PADDOCK_ID)) AS n_matched_ids
            FROM FORAGECASTER_PROD.PADDOCK_SOURCE.CIBO_HISTORICAL_TSDM_80X80
            WHERE UPPER(ENCRYPTED_PADDOCK_ID) IN ({id_list_sql})
        """)
        v1_rows, v1_ids = cur.fetchone()
        diag["v1_gate"] = {"n_matched_rows": int(v1_rows), "n_matched_ids": int(v1_ids)}
        print("V1 (non-_V3) gate against same 100 IDs:", json.dumps(diag["v1_gate"], indent=2))

        (OUT / "b0_1_diagnostics.json").write_text(json.dumps(diag, indent=2, default=str))
        log["stopped_after"] = "B0.1"
        log["diagnostics"] = diag
        log["elapsed_s"] = time.time() - t0
        (OUT / "b0_pull_log.json").write_text(json.dumps(log, indent=2, default=str))
        cur.close(); conn.close()
        print("\nBLOCKING: join key does not resolve (0/%d sample IDs matched) even after the "
              "uppercase-normalization fix. Stopping before scoped pull -- re-scope per "
              "EXPERIMENT_PLAN.md, see b0_1_diagnostics.json for why." % len(gate_sample))
        sys.exit(1)

    CHUNK_SIZE = 1500
    id_chunks = [beta_ids[i:i + CHUNK_SIZE] for i in range(0, len(beta_ids), CHUNK_SIZE)]
    print(f"\n{len(beta_ids)} beta paddock IDs split into {len(id_chunks)} chunks of "
          f"<= {CHUNK_SIZE} for WHERE...IN pulls (read-only role -- no staging table available)")

    def pull(name, select_cols, table, id_col_expr):
        out_path = OUT / f"{name}.parquet"
        if out_path.exists():
            print(f"\n--- {name}: already complete (found {out_path}), skipping ---")
            return pd.read_parquet(out_path)

        print(f"\n--- Pulling {name} ---")
        t1 = time.time()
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
                    SELECT {select_cols}
                    FROM FORAGECASTER_PROD.PADDOCK_SOURCE.{table}
                    WHERE {id_col_expr} IN ({chunk_ids_sql})
                """
                cur.execute(sql)
                df = cur.fetch_pandas_all()
                df.to_parquet(chunk_path, index=False)
                print(f"  chunk {i + 1}/{len(id_chunks)}: {len(df):,} rows")
            frames.append(df)
        df_all = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        elapsed = time.time() - t1
        df_all.to_parquet(out_path, index=False)
        for f in chunk_dir.glob("chunk*.parquet"):
            f.unlink()
        chunk_dir.rmdir()
        print(f"{name}: {len(df_all):,} rows total -> {out_path} ({elapsed:.1f}s)")
        log[name] = {"n_rows": len(df_all), "elapsed_s": elapsed, "path": str(out_path)}
        return df_all

    # ---------------------------------------------------------------- B0.2: scoped pull
    pull(
        "cibo_tsdm_v3_beta",
        """RASTER_ID, HEX_ENCODE(ENCRYPTED_FARM_ID) AS ENCRYPTED_FARM_ID, GEO_STATE, REGION_ID,
           HEX_ENCODE(ENCRYPTED_PADDOCK_ID) AS ENCRYPTED_PADDOCK_ID, OBSERVATION_DATE,
           SUM_TSDM, COUNT_VALID_TSDM, COUNT_ZERO_TSDM, MEAN_TSDM,
           SUM_GREEN_TSDM, COUNT_VALID_GREEN_TSDM, COUNT_ZERO_GREEN_TSDM, MEAN_GREEN_TSDM,
           SUM_DRY_TSDM, COUNT_VALID_DRY_TSDM, COUNT_ZERO_DRY_TSDM, MEAN_DRY_TSDM,
           SUM_BARE, MEAN_BARE, SUM_GREEN, SUM_NON_GREEN, MEAN_GREEN, MEAN_NON_GREEN,
           COUNT_VALID_FC, COUNT_ZERO_FC""",
        "CIBO_HISTORICAL_TSDM_80X80_V3",
        "HEX_ENCODE(ENCRYPTED_PADDOCK_ID)",
    )

    pull(
        "feed_on_offer_record_beta",
        """HEX_ENCODE(FARM_ID) AS FARM_ID, HEX_ENCODE(PADDOCK_ID) AS PADDOCK_ID, VERSION,
           CREATION_DATE, LAST_MODIFIED_DATE, OBSERVATION_DATE, SOURCE, FEED_ON_OFFER_KGDM_HA""",
        "FEED_ON_OFFER_RECORD",
        "HEX_ENCODE(PADDOCK_ID)",
    )

    pull(
        "pasture_growth_rate_record_beta",
        """HEX_ENCODE(FARM_ID) AS FARM_ID, HEX_ENCODE(PADDOCK_ID) AS PADDOCK_ID, VERSION,
           CREATION_DATE, LAST_MODIFIED_DATE, LATEST_EVENT_DATE, OBSERVATION_DATE,
           PASTURE_GROWTH_RATE_KGDM_HA_DAY""",
        "PASTURE_GROWTH_RATE_RECORD",
        "HEX_ENCODE(PADDOCK_ID)",
    )

    pull(
        "plant_composition_span_beta",
        """HEX_ENCODE(FARM_ID) AS FARM_ID, HEX_ENCODE(PADDOCK_ID) AS PADDOCK_ID, START_DATE, END_DATE,
           MIX_ID, MIX_NAME, PLANT_ID, PLANT_NAME, COVERAGE_PERCENTAGE, DMD, CP, NDF""",
        "PLANT_COMPOSITION_SPAN",
        "HEX_ENCODE(PADDOCK_ID)",
    )

    cur.close(); conn.close()
    log["elapsed_s"] = time.time() - t0
    (OUT / "b0_pull_log.json").write_text(json.dumps(log, indent=2))
    print(f"\nDone. Total elapsed: {log['elapsed_s']:.1f}s")


if __name__ == "__main__":
    main()
