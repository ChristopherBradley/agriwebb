#!/usr/bin/env python3
"""
Two things bundled into one Duo-gated session, per this project's stated practice of not spending
a push on a single small lookup (see agriwebb-duo-discipline memory):

1. EXPLORATORY (may fail): the DB owner shared a Snowflake Workspaces link to a notebook,
   `FORAGECASTER_PROD.SUSTAINABILITY.Cohort_centric_views_explainer` (a notebook named
   "iam_mortality_pipeline_overview.ipynb" inside it, per the URL path), explaining how he built
   the SUSTAINABILITY mortality views. Snowflake Notebooks are schema-level objects backed by a
   stage; this script discovers whether it exists via `SHOW NOTEBOOKS`, then tries to locate and
   GET its backing .ipynb file. Untested in this project before -- every step is defensive
   (try/except, logged, non-fatal) since the exact stage-naming convention isn't confirmed.
   His OTHER link (a personal Workspace under his own USER$ namespace) is almost certainly not
   reachable this way at all -- not attempted here, flagged in the output instead.

2. CHEAP + KNOWN-USEFUL (should succeed): GET_DDL for the SUSTAINABILITY views this project has
   been using as a black box (qualifying-farm criteria, FLAGGED_FATE_DETAILS logic, the grazable-
   paddock PASTURE_STATE mapping, the dead-pit reassignment logic) -- flagged as an open item in
   output/DEATH_DATA_QUALITY_AUDIT.md specifically to bundle into the next session rather than
   spend a push on its own.

    qsub pbs_scripts/fetch_owner_notebook_and_ddl.pbs
"""
import datetime
import sys
import time
from pathlib import Path

import snowflake.connector

sys.path.insert(0, str(Path(__file__).parent))
try:
    from credentials import password
except ImportError:
    sys.exit("credentials.py not found in src/agriwebb/")

OUT = Path("output/data-scoping")
NOTEBOOK_DIR = Path("output/sustainability-notebook")
DDL_VIEWS = [
    "MOB_MORTALITY_STUDY_QUALIFYING_FARMS",
    "IAM_MORTALITY_STUDY_QUALIFYING_FARMS",
    "FLAGGED_FATE_DETAILS",
    "MONTHLY_DEATHS_PER_PADDOCK_ACLAND_DEADPIT_REASSIGN",
    "IAM_MORTALITY_STUDY_CATTLE_GRAZABLE_PADDOCKS",
]


def main():
    t0 = time.time()
    today = datetime.date.today().isoformat()
    OUT.mkdir(parents=True, exist_ok=True)
    NOTEBOOK_DIR.mkdir(parents=True, exist_ok=True)

    conn = snowflake.connector.connect(
        user="ANU_CHRISTOPHER", password=password, account="pawhkoa-mp20061",
        warehouse="FORAGECASTER_WH", database="FORAGECASTER_PROD")
    cur = conn.cursor()
    print("Connected", flush=True)

    # --- Part 1: the notebook (exploratory) -----------------------------------------------
    print("\n=== SHOW NOTEBOOKS IN SCHEMA FORAGECASTER_PROD.SUSTAINABILITY ===", flush=True)
    try:
        cur.execute("SHOW NOTEBOOKS IN SCHEMA FORAGECASTER_PROD.SUSTAINABILITY")
        rows = cur.fetchall()
        cols = [c[0] for c in cur.description]
        print(f"{len(rows)} notebook(s) found", flush=True)
        for r in rows:
            print(dict(zip(cols, r)), flush=True)
        names = [dict(zip(cols, r)).get("name") for r in rows]
    except Exception as e:
        print(f"SHOW NOTEBOOKS failed: {e}", flush=True)
        names = []

    target = next((n for n in names if n and "cohort" in n.lower()), None)
    if not target and names:
        target = names[0]
        print(f"No name matched 'cohort'; trying the only/first result: {target}", flush=True)

    if target:
        fq = f'FORAGECASTER_PROD.SUSTAINABILITY."{target}"'
        print(f"\n=== DESCRIBE NOTEBOOK {fq} ===", flush=True)
        try:
            cur.execute(f"DESCRIBE NOTEBOOK {fq}")
            for r in cur.fetchall():
                print(r, flush=True)
        except Exception as e:
            print(f"DESCRIBE NOTEBOOK failed: {e}", flush=True)

        # Snowflake Notebooks are typically backed by an implicit stage named after the
        # notebook itself, or an explicit one shown in DESCRIBE's output above. Try both the
        # implicit-stage convention and a plain LIST to see what's actually there.
        for stage_ref in (fq, f'FORAGECASTER_PROD.SUSTAINABILITY."{target}"/versions/live'):
            print(f"\n=== LIST @{stage_ref} ===", flush=True)
            try:
                cur.execute(f"LIST @{stage_ref}")
                files = cur.fetchall()
                fcols = [c[0] for c in cur.description]
                print(f"{len(files)} file(s)", flush=True)
                for f in files:
                    print(dict(zip(fcols, f)), flush=True)
                for f in files:
                    fname = dict(zip(fcols, f)).get("name", "")
                    if fname.endswith(".ipynb"):
                        print(f"\n>> GET {fname} ...", flush=True)
                        try:
                            cur.execute(
                                f"GET @{stage_ref.split('/versions/')[0]}/{fname.split('/')[-1]} "
                                f"file://{NOTEBOOK_DIR.resolve()}/")
                            for r in cur.fetchall():
                                print(r, flush=True)
                        except Exception as e:
                            print(f"   GET failed: {e}", flush=True)
            except Exception as e:
                print(f"LIST failed: {e}", flush=True)
    else:
        print("\nNo notebook object found in this schema via SHOW NOTEBOOKS.", flush=True)

    print("\nNOTE: the DB owner's OTHER link (workspaces/ws/USER$/PUBLIC/foragecaster-mortality) "
          "is his personal Workspace, not a schema object -- not attempted here. If this "
          "notebook attempt also came up empty, the reliable path is asking him to export/share "
          "both directly.", flush=True)

    # --- Part 2: GET_DDL for views this project has been using as a black box --------------
    print("\n=== GET_DDL for known SUSTAINABILITY views ===", flush=True)
    ddl_out = OUT / f"sustainability_view_ddl_{today}.sql"
    with open(ddl_out, "w") as f:
        for v in DDL_VIEWS:
            fq = f"FORAGECASTER_PROD.SUSTAINABILITY.{v}"
            print(f"\n>> GET_DDL('{fq}') ...", flush=True)
            f.write(f"\n-- ===== {fq} =====\n")
            try:
                cur.execute(f"SELECT GET_DDL('VIEW', '{fq}')")
                ddl = cur.fetchone()[0]
                f.write(ddl + "\n")
                print(f"   {len(ddl)} chars", flush=True)
            except Exception as e:
                f.write(f"-- FAILED: {e}\n")
                print(f"   FAILED: {e}", flush=True)
    print(f"\n-> {ddl_out}", flush=True)

    cur.close()
    conn.close()
    print(f"\nTotal elapsed: {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
