#!/usr/bin/env python3
"""
Probe + scoped pull of LIVESTOCK_SOURCE.PADDOCK_DURATION_IAM / PADDOCK_DURATION_MOB, per a tip
from the AgriWebb database owner (2026-08-31): these views already resolve "what paddock was this
mob/iam in at date X" directly. If so, this replaces this project's own LIVESTOCK_ID ->
PADDOCK_LOAD_HISTORIES occupancy join (attribute_deaths_to_paddocks.py), which only attributes
44% of mob deaths / 9.8% of iam deaths to a paddock -- and would also unblock the weight-gain
outcome family, deprioritized because no WEIGH_* table carries PADDOCK_ID at all (see
AGRIWEBB_DATA_INVENTORY.md section 3, "Weight-gain outcome family").

Both view names were seen in the 69-view LIVESTOCK_SOURCE listing during the archived Stage 3
schema probe but never column-probed or used.

ONE CONNECTION, ONE DUO PUSH: schema probe (instant) -> tiny sample (cheap) -> scoped pull for the
beta-farm cohort. Column names for the scoped-pull WHERE clause and the FARM_ID BINARY-vs-TEXT
filter are resolved from the live SHOW COLUMNS result at runtime, not hardcoded, since neither
view has ever been probed before. Schema results are written to disk immediately after the probe,
before attempting the pull, so a slow/failing scoped pull doesn't lose them. Follows
pull_death_records.py's pattern: these LIVESTOCK_SOURCE views are thin joins over national tables
that cannot push a FARM_ID filter down to the base tables, so a scoped query still does a full
scan server-side -- hence the long statement timeout on the pull, same as that script.

    python3 probe_paddock_duration.py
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

BETA_RECORDS_LOCAL = Path(
    "/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/beta_records_2026-08-26.csv")
RAW_OUT = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb")
SCOPE_OUT = Path("output/data-scoping")
SCOPE_OUT.mkdir(parents=True, exist_ok=True)

VIEWS = [
    "LIVESTOCK_SOURCE.PADDOCK_DURATION_IAM",
    "LIVESTOCK_SOURCE.PADDOCK_DURATION_MOB",
]


def hexify(df):
    for col in df.columns:
        if df[col].map(lambda x: isinstance(x, (bytes, bytearray))).any():
            df[col] = df[col].apply(lambda x: x.hex() if isinstance(x, (bytes, bytearray)) else x)
    return df


def find_farm_id_col(cols):
    if "FARM_ID" in cols:
        return "FARM_ID"
    candidates = [c for c in cols if "FARM_ID" in c.upper()]
    return candidates[0] if candidates else None


def main():
    beta = pd.read_csv(BETA_RECORDS_LOCAL)
    farm_hex = sorted(beta["ENCRYPTED_FARM_ID"].dropna().str.lower().unique().tolist())
    print(f"Loaded {len(farm_hex)} unique beta farm IDs from local file")

    conn = snowflake.connector.connect(
        user="ANU_CHRISTOPHER", password=password, account="pawhkoa-mp20061",
        warehouse="FORAGECASTER_WH", database="FORAGECASTER_PROD")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 90")

    report = {}
    col_types = {}

    print("=" * 70, "\nSCHEMA PROBE (metadata only, instant)\n" + "=" * 70)
    for v in VIEWS:
        try:
            cur.execute(f"SHOW COLUMNS IN VIEW FORAGECASTER_PROD.{v}")
            c = pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])
            cols = [(r["column_name"], json.loads(r["data_type"])["type"]) for _, r in c.iterrows()]
            col_types[v] = dict(cols)
            report[v] = {"columns": [{"name": n, "type": t} for n, t in cols]}
            print(f"\n{v}: {len(cols)} columns")
            for n, t in cols:
                print(f"    {n:30s} {t}")
        except Exception as e:
            report[v] = {"columns_error": str(e)}
            col_types[v] = {}
            print(f"\n{v}: COLUMN PROBE FAILED -- {e}")

    print("\n" + "=" * 70, "\nSAMPLE ROWS (bare LIMIT, cheap)\n" + "=" * 70)
    for v in VIEWS:
        if "columns_error" in report.get(v, {}):
            continue
        try:
            cur.execute(f"SELECT * FROM FORAGECASTER_PROD.{v} LIMIT 5")
            s = hexify(pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description]))
            report[v]["sample"] = json.loads(s.to_json(orient="records", date_format="iso"))
            print(f"\n{v} sample:\n{s.to_string()}")
        except Exception as e:
            report[v]["sample_error"] = str(e)
            print(f"\n{v} sample FAILED -- {e}")

    # Write the probe results now, before risking the slower scoped pull below.
    probe_path = SCOPE_OUT / "paddock_duration_schema_probe.json"
    probe_path.write_text(json.dumps(report, indent=2, default=str))
    print(f"\nwrote {probe_path}")

    print("\n" + "=" * 70, "\nSCOPED PULL (beta-farm cohort)\n" + "=" * 70)
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 3600")
    pull_log = {}
    for v in VIEWS:
        cols = col_types.get(v, {})
        farm_col = find_farm_id_col(cols)
        if farm_col is None:
            msg = f"no FARM_ID-like column found (columns: {list(cols)}) -- skipped, needs a different scoping key"
            print(f"\n{v}: {msg}")
            pull_log[v] = {"skipped": msg}
            continue

        typ = cols[farm_col]
        if typ == "BINARY":
            in_list = ",".join(f"TO_BINARY('{h}','HEX')" for h in farm_hex)
            where = f"{farm_col} IN ({in_list})"
        else:
            in_list = ",".join(f"'{h.upper()}'" for h in farm_hex)
            where = f"UPPER({farm_col}) IN ({in_list})"

        sql = f"SELECT * FROM FORAGECASTER_PROD.{v} WHERE {where}"
        print(f"\n>> pulling {v} ({farm_col} is {typ}) ...", flush=True)
        t = time.time()
        try:
            cur.execute(sql)
            df = hexify(pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description]))
            elapsed = time.time() - t
            print(f"   {len(df):,} rows in {elapsed:.0f}s")
            out_name = v.split(".")[-1].lower()
            out_path = RAW_OUT / f"{out_name}_2026-08-31.csv"
            df.to_csv(out_path, index=False)
            print(f"   -> {out_path}")
            pull_log[v] = {"n_rows": len(df), "elapsed_s": elapsed, "path": str(out_path)}
        except Exception as e:
            elapsed = time.time() - t
            print(f"   FAILED after {elapsed:.0f}s -- {e}")
            pull_log[v] = {"error": str(e), "elapsed_s": elapsed}

    (SCOPE_OUT / "paddock_duration_pull_log.json").write_text(json.dumps(pull_log, indent=2, default=str))
    cur.close(); conn.close()
    print("\nDone.")


if __name__ == "__main__":
    main()
