#!/usr/bin/env python3
"""
Pull the AgriWebb DB owner's mortality-study views from FORAGECASTER_PROD.SUSTAINABILITY --
the IAM_MORTALITY_STUDY_* / MOB_MORTALITY_STUDY_* / MONTHLY_FARM_DEATH_RATES* set he built while
investigating paddock-level death-data quality, plus the other small SUSTAINABILITY views visible
alongside them (AW_ACTIVE_FARMS_THI*, BREED_*_LOOKUP, ACLAND_HISTORICAL_WEATHER_*).

ONE Duo push covers the whole session, so this script is written to survive the individual views
being slow or ungranted: it inventories the schema first (cheap), writes that inventory to disk
immediately, then pulls view-by-view with per-view exception handling and a row cap, appending to
the log after each. A view that times out or is not granted is recorded and skipped, not fatal.

No COUNT(*) pre-check: on these national-join views a count can cost as much as the pull itself,
so instead each view is streamed with fetch_pandas_batches() and abandoned at MAX_ROWS with
`truncated: true` recorded.

BINARY columns are hex-encoded server-side (HEX_ENCODE) rather than boxed as Python bytes -- the
pattern that fixed the OOM kills in pull_paddock_duration_iam.py.

Run on the copyq PBS queue (the normal queue's nodes have no internet route to Snowflake):
    qsub pbs_scripts/pull_sustainability_mortality_views.pbs
"""
import datetime
import json
import re
import sys
import time
from pathlib import Path

import snowflake.connector

sys.path.insert(0, str(Path(__file__).parent))
try:
    from credentials import password
except ImportError:
    sys.exit("credentials.py not found in src/agriwebb/")

SCHEMA = "FORAGECASTER_PROD.SUSTAINABILITY"
RAW_OUT = Path("/g/data/xe2/cb8590/agriwebb-data/raw/agriwebb/sustainability")
SCOPE_OUT = Path("output/data-scoping")
MAX_ROWS = 20_000_000
STATEMENT_TIMEOUT = 1800

# Pull order: cheapest and most decision-relevant first, so a session that runs out of time still
# lands the views that matter. Anything else in the schema is pulled after these.
PRIORITY = [
    r"^(IAM|MOB)_MORTALITY_STUDY_QUALIFYING_FARMS$",
    r"^MONTHLY_FARM_DEATH_RATES",
    r"^(IAM|MOB)_MORTALITY_STUDY_.*FARM",
    r"^(IAM|MOB)_MORTALITY_STUDY_",
    r"^AW_ACTIVE_FARMS_THI",
    r"^BREED_.*LOOKUP$",
]


def priority_key(name):
    for i, pat in enumerate(PRIORITY):
        if re.search(pat, name):
            return (i, name)
    return (len(PRIORITY), name)


def main():
    t0 = time.time()
    today = datetime.date.today().isoformat()
    RAW_OUT.mkdir(parents=True, exist_ok=True)
    SCOPE_OUT.mkdir(parents=True, exist_ok=True)
    log_path = SCOPE_OUT / f"sustainability_pull_log_{today}.json"
    log = {"schema": SCHEMA, "date": today, "objects": {}}

    def save_log():
        with open(log_path, "w") as f:
            json.dump(log, f, indent=2, default=str)

    conn = snowflake.connector.connect(
        user="ANU_CHRISTOPHER", password=password, account="pawhkoa-mp20061",
        warehouse="FORAGECASTER_WH", database="FORAGECASTER_PROD")
    cur = conn.cursor()
    cur.execute(f"ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = {STATEMENT_TIMEOUT}")
    print(f"Connected, statement timeout {STATEMENT_TIMEOUT}s", flush=True)

    names = []
    for kind in ("VIEWS", "TABLES"):
        try:
            cur.execute(f"SHOW {kind} IN SCHEMA {SCHEMA}")
            rows = cur.fetchall()
            cols = [c[0].lower() for c in cur.description]
            for r in rows:
                d = dict(zip(cols, r))
                nm = d["name"]
                names.append(nm)
                log["objects"][nm] = {"kind": kind[:-1].lower(), "created_on": d.get("created_on"),
                                      "rows_meta": d.get("rows"), "comment": d.get("comment")}
            print(f"{kind}: {len(rows)} found", flush=True)
        except Exception as e:
            print(f"SHOW {kind} failed: {e}", flush=True)
            log[f"show_{kind.lower()}_error"] = str(e)
    save_log()

    names = sorted(set(names), key=priority_key)
    print("\npull order:\n  " + "\n  ".join(names), flush=True)

    for nm in names:
        entry = log["objects"].setdefault(nm, {})
        fq = f"{SCHEMA}.{nm}"
        try:
            cur.execute(f"DESC VIEW {fq}" if entry.get("kind") == "view" else f"DESC TABLE {fq}")
            desc = cur.fetchall()
            dcols = [c[0].lower() for c in cur.description]
            schema_cols = [{"name": dict(zip(dcols, r))["name"], "type": dict(zip(dcols, r))["type"]}
                           for r in desc]
            entry["columns"] = schema_cols
        except Exception as e:
            entry["desc_error"] = str(e)
            schema_cols = None
            print(f"\n!! DESC {nm} failed: {e}", flush=True)

        if schema_cols:
            select = ", ".join(
                f"HEX_ENCODE({c['name']}) AS {c['name']}" if c["type"].upper().startswith("BINARY")
                else f'"{c["name"]}"' for c in schema_cols)
        else:
            select = "*"

        out_path = RAW_OUT / f"{nm.lower()}_{today}.csv"
        if out_path.exists() and out_path.stat().st_size > 0:
            entry["skipped_already_on_disk"] = True
            print(f"\n>> {nm}: already on disk, skipping", flush=True)
            continue
        print(f"\n>> {nm} ...", flush=True)
        t = time.time()
        try:
            cur.execute(f"SELECT {select} FROM {fq}")
            n_rows, first, truncated = 0, True, False
            for batch in cur.fetch_pandas_batches():
                batch.to_csv(out_path, mode="w" if first else "a", header=first, index=False)
                first = False
                n_rows += len(batch)
                if n_rows >= MAX_ROWS:
                    truncated = True
                    break
            entry.update(rows=n_rows, truncated=truncated, path=str(out_path),
                         seconds=round(time.time() - t, 1))
            print(f"   {n_rows:,} rows in {time.time() - t:.0f}s"
                  f"{' (TRUNCATED at cap)' if truncated else ''} -> {out_path}", flush=True)
        except Exception as e:
            entry.update(pull_error=str(e), seconds=round(time.time() - t, 1))
            print(f"   FAILED after {time.time() - t:.0f}s -- {e}", flush=True)
        save_log()

    cur.close()
    conn.close()
    pulled = sum(1 for v in log["objects"].values() if v.get("rows") is not None)
    print(f"\n{pulled}/{len(names)} objects pulled. Log -> {log_path}", flush=True)
    print(f"Total elapsed: {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
