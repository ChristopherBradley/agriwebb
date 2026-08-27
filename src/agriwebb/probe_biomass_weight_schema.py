#!/usr/bin/env python3
"""
Schema probe for the pasture-biomass and weight-gain tables named in LIT_REVIEW_REPORT.md's gap
analysis (gaps 1 and 3) -- neither has been column-probed before. AW_PADDOCKS_CLIMATE (gap 2,
heat stress) already has full column schema from Stage 3 (schema_probe_extra.json); not repeated.

ONE CONNECTION, ONE DUO PUSH for everything below, following pull_missing_tables.py's
"one-connection pull of everything" pattern -- a fresh Duo push per script would burn the user's
Duo-approval window for no reason.

WHY SHOW COLUMNS FIRST, THEN A BARE LIMIT SAMPLE. `SHOW COLUMNS IN VIEW` is metadata-only (no
data scan, instant) -- see probe_death_schema.py. LIVESTOCK_DEATHS.md documents that a FARM_ID
WHERE-filtered query cannot push down and costs a full national scan (~75s+); a bare
`SELECT * LIMIT N` with no WHERE clause is a different, generally much cheaper query pattern
(Snowflake can often short-circuit on LIMIT alone), but these views may still involve base-table
joins that force materialization -- so a 90s per-query statement timeout is set and each sample is
wrapped so one slow view does not block the rest.
"""
import json
import sys
from pathlib import Path

import pandas as pd
import snowflake.connector

sys.path.insert(0, str(Path(__file__).parent))
try:
    from credentials import password
except ImportError:
    sys.exit("credentials.py not found in src/agriwebb/")

OUT = Path("output/data-scoping")

BIOMASS_TABLES = [
    "PADDOCK_SOURCE.BETA_TSDM_80X80",
    "PADDOCK_SOURCE.CIBO_HISTORICAL_TSDM_80X80",
    "PADDOCK_SOURCE.CIBO_HISTORICAL_TSDM_80X80_V3",
    "PADDOCK_SOURCE.MANUAL_TSDM_80X80",
    "PADDOCK_SOURCE.PASTURE_GROWTH_RATE_RECORD",
    "PADDOCK_SOURCE.PLANT_COMPOSITION_SPAN",
    "PADDOCK_SOURCE.FEED_ON_OFFER_RECORD",
    "PADDOCK_SOURCE.FEED_ON_OFFER_TARGET_RECORD",
]

WEIGHT_TABLES = [
    "LIVESTOCK_SOURCE.WEIGH_RECORD_CLEANED",
    "LIVESTOCK_SOURCE.WEIGH_RECORD_IAM",
    "LIVESTOCK_SOURCE.WEIGH_RECORD_MOB",
    "LIVESTOCK_SOURCE.WEIGH_RECORD_SPANS",
    "LIVESTOCK_SOURCE.WEIGH_SPAN_IAM",
    "LIVESTOCK_SOURCE.SEQUENCE_WEIGHT_CLEANED_IAM",
    # one representative ADG_* view first -- if it's a pre-aggregated benchmark (expected), the
    # other 8 ADG_* views are near-certainly the same shape (per FARM/GLOBAL/REGION/STATE cut of
    # the same metric) and don't each need a separate round-trip
    "LIVESTOCK_SOURCE.ADG_FARM",
    "LIVESTOCK_SOURCE.ADG_SINGLE",
]


def main():
    conn = snowflake.connector.connect(
        user="ANU_CHRISTOPHER", password=password, account="pawhkoa-mp20061",
        warehouse="FORAGECASTER_WH", database="FORAGECASTER_PROD")
    cur = conn.cursor()
    cur.execute("ALTER SESSION SET STATEMENT_TIMEOUT_IN_SECONDS = 90")
    report = {}

    def show(sql):
        cur.execute(sql)
        return pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])

    def probe_columns(obj):
        try:
            c = show(f"SHOW COLUMNS IN VIEW FORAGECASTER_PROD.{obj}")
            cols = [(r["column_name"], json.loads(r["data_type"])["type"])
                    for _, r in c.iterrows()]
            report[obj] = {"columns": [{"name": n, "type": t} for n, t in cols]}
            print(f"\n{obj}: {len(cols)} columns")
            for n, t in cols:
                print(f"    {n:34s} {t}")
            return True
        except Exception as e:
            report[obj] = {"columns_error": str(e)}
            print(f"\n{obj}: COLUMN PROBE FAILED -- {e}")
            return False

    def probe_sample(obj):
        try:
            s = show(f"SELECT * FROM FORAGECASTER_PROD.{obj} LIMIT 5")
            report[obj]["sample"] = json.loads(s.to_json(orient="records", date_format="iso"))
            print(f"    sample OK ({len(s)} rows)")
        except Exception as e:
            report[obj]["sample_error"] = str(e)
            print(f"    sample FAILED -- {e}")

    print("=" * 70, "\nBIOMASS TABLES (gap 1)\n" + "=" * 70)
    for obj in BIOMASS_TABLES:
        if probe_columns(obj):
            probe_sample(obj)

    print("\n" + "=" * 70, "\nWEIGHT-GAIN TABLES (gap 3)\n" + "=" * 70)
    for obj in WEIGHT_TABLES:
        if probe_columns(obj):
            probe_sample(obj)

    OUT.mkdir(parents=True, exist_ok=True)
    out_path = OUT / "biomass_weight_schema_probe.json"
    out_path.write_text(json.dumps(report, indent=2, default=str))
    print(f"\nwrote {out_path}")
    cur.close(); conn.close()


if __name__ == "__main__":
    main()
