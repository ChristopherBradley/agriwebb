#!/usr/bin/env python3
"""
Find out whether AgriWebb records a TRUE death date, or only a data-entry date.

WHY. EXPERIMENT_RESULT_STAGE2.md R049 showed `OBSERVATION_DATE` carries a working-week signature
(weekend OR 0.442, p = 2.6e-120) and equals `DISPOSAL_DATE` in 83% of rows. That makes it a
record-creation date, which is fatal to any daily event-timing analysis -- the whole B6 cold-stress
framing. This script answers the one question that decides whether B6 is recoverable: does a
separate event/occurrence timestamp exist anywhere in the schema?

CHEAP FIRST. Every substantive query against these views scans AgriWebb's national tables before
restricting to our farms (LIVESTOCK_DEATHS.md: ~75 s each, and a scoped `LIMIT 3` times out at
30 s). Everything here is METADATA ONLY -- SHOW COLUMNS / SHOW VIEWS -- which does not touch the
data and returns instantly. No bulk pull happens without a decision first.

Connecting sends a live Duo Mobile push that must be approved by hand. Have the phone ready.

    python3 probe_death_schema.py
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd
import snowflake.connector

sys.path.insert(0, str(Path(__file__).parent))
try:
    from credentials import password
except ImportError:
    sys.exit("credentials.py not found in src/agriwebb/ -- see the note in the session, "
             "create it locally on gadi and chmod 600 it.")

OUT = Path("output/experiment/data")
DATEISH = re.compile(r"date|time|stamp|created|updated|modified|recorded|occurred|event",
                     re.IGNORECASE)


def main():
    conn = snowflake.connector.connect(
        user="ANU_CHRISTOPHER", password=password, account="pawhkoa-mp20061",
        warehouse="FORAGECASTER_WH", database="FORAGECASTER_PROD")
    cur = conn.cursor()
    report = {}

    def show(sql):
        cur.execute(sql)
        return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])

    # 1. what schemas and views exist -- there may be a richer death view than the one used so far
    try:
        sch = show("SHOW SCHEMAS IN DATABASE FORAGECASTER_PROD")
        report["schemas"] = sorted(sch["name"].tolist())
        print("SCHEMAS:", report["schemas"], flush=True)
    except Exception as e:
        report["schemas_error"] = str(e)

    for schema in ("LIVESTOCK_SOURCE", "PADDOCK_SOURCE"):
        try:
            v = show(f"SHOW VIEWS IN SCHEMA FORAGECASTER_PROD.{schema}")
            names = sorted(v["name"].tolist())
            report[f"{schema}_views"] = names
            print(f"\n{schema} VIEWS ({len(names)}):")
            for n in names:
                print("   ", n)
        except Exception as e:
            report[f"{schema}_views_error"] = str(e)

    # 2. the decisive question: every column on the death views, flagging anything date-like
    for obj in ("LIVESTOCK_SOURCE.DEATH_RECORD_MOB", "LIVESTOCK_SOURCE.DEATH_RECORD_IAM"):
        try:
            c = show(f"SHOW COLUMNS IN VIEW FORAGECASTER_PROD.{obj}")
            cols = [(r["column_name"], json.loads(r["data_type"])["type"])
                    for _, r in c.iterrows()]
            report[obj] = [{"name": n, "type": t} for n, t in cols]
            dateish = [(n, t) for n, t in cols if DATEISH.search(n) or "TIMESTAMP" in t
                       or t == "DATE"]
            report[f"{obj}__date_like"] = [{"name": n, "type": t} for n, t in dateish]
            print(f"\n{obj}: {len(cols)} columns; date-like:")
            for n, t in dateish:
                mark = "  <-- ALREADY KNOWN" if n in ("OBSERVATION_DATE", "DISPOSAL_DATE") else \
                       "  <-- CANDIDATE FOR A TRUE EVENT DATE"
                print(f"    {n:34s} {t}{mark}")
            if not dateish:
                print("    (none)")
        except Exception as e:
            report[f"{obj}_error"] = str(e)
            print(f"\n{obj}: ERROR {e}")

    # 3. the two files missing from gadi that would also close Stage 1's open assumptions
    for obj in ("PADDOCK_SOURCE.PADDOCK_LOAD_HISTORIES",):
        try:
            c = show(f"SHOW COLUMNS IN VIEW FORAGECASTER_PROD.{obj}")
            report[obj] = sorted(c["column_name"].tolist())
            print(f"\n{obj}: {len(report[obj])} columns")
        except Exception as e:
            report[f"{obj}_error"] = str(e)

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "death_schema_probe.json").write_text(json.dumps(report, indent=2, default=str))
    print(f"\nwrote {OUT}/death_schema_probe.json")
    cur.close(); conn.close()


if __name__ == "__main__":
    main()
