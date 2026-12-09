"""Bonus B3 Demo: Demonstrate dbt snapshot SCD Type 2 (snap_dim_location) on an isolated
10-row micro-batch in tmp/scd2_demo.duckdb without touching production warehouse.duckdb.

Proves:
  1. Initial snapshot captures 10 zones with dbt_valid_from set and dbt_valid_to = NULL.
  2. Updating LocationID = 132 (JFK Airport) service_zone -> 'International Airport Hub'
     triggers SCD Type 2: old row closed (dbt_valid_to populated) + new active version inserted!
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DEMO_DB = ROOT / "tmp" / "scd2_demo.duckdb"
DBT_DIR = ROOT / "etl" / "dbt_taxi"


def run_dbt_snapshot(db_path: Path) -> str:
    env = os.environ.copy()
    env["DUCKDB_DATABASE_PATH"] = db_path.as_posix()
    env["DBT_PROFILES_DIR"] = DBT_DIR.as_posix()
    cmd = [
        sys.executable,
        "-m",
        "dbt.cli.main",
        "snapshot",
        "--select",
        "snap_dim_location",
        "--project-dir",
        DBT_DIR.as_posix(),
        "--profiles-dir",
        DBT_DIR.as_posix(),
    ]
    proc = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    if proc.returncode != 0:
        raise RuntimeError(f"dbt snapshot failed:\n{out}")
    return out


def main() -> int:
    DEMO_DB.parent.mkdir(parents=True, exist_ok=True)
    if DEMO_DB.exists():
        DEMO_DB.unlink()

    lookup_csv = (ROOT / "data/Taxi Zones Lookup/taxi+_zone_lookup.csv").as_posix()
    con = duckdb.connect(str(DEMO_DB))
    con.execute("CREATE SCHEMA IF NOT EXISTS stage; CREATE SCHEMA IF NOT EXISTS dds;")
    con.execute(
        f"""
        CREATE TABLE stage.taxi_zone_lookup AS
        SELECT LocationID AS location_id, Borough AS borough, Zone AS zone, service_zone, CURRENT_TIMESTAMP AS stg_loaded_at
        FROM read_csv_auto('{lookup_csv}', header=true)
        WHERE LocationID IN (1, 4, 12, 48, 68, 132, 138, 161, 230, 237);
        """
    )
    con.close()

    print("=== SCD2 Run 1: Initial 10-row micro-batch snapshot ===")
    run_dbt_snapshot(DEMO_DB)

    time.sleep(1.1)  # Ensure distinct dbt_valid_from / dbt_valid_to timestamps

    con = duckdb.connect(str(DEMO_DB))
    con.execute(
        """
        UPDATE stage.taxi_zone_lookup
        SET service_zone = 'International Airport Hub', stg_loaded_at = CURRENT_TIMESTAMP
        WHERE location_id = 132;
        """
    )
    con.close()

    print("=== SCD2 Run 2: After updating LocationID=132 (JFK Airport) service_zone ===")
    run_dbt_snapshot(DEMO_DB)

    con = duckdb.connect(str(DEMO_DB), read_only=True)
    rows = con.execute(
        """
        SELECT location_id, borough, zone, service_zone,
               CAST(dbt_valid_from AS VARCHAR) AS dbt_valid_from,
               CAST(dbt_valid_to   AS VARCHAR) AS dbt_valid_to
        FROM dds.snap_dim_location
        WHERE location_id = 132
        ORDER BY dbt_valid_from
        """
    ).fetchall()
    total_cnt = con.execute("SELECT COUNT(*) FROM dds.snap_dim_location").fetchone()[0]
    con.close()

    assert total_cnt == 11, f"Expected 11 rows (10 initial + 1 SCD2 new version), got {total_cnt}"
    assert len(rows) == 2, f"Expected 2 SCD2 versions for LocationID=132, got {len(rows)}"
    assert rows[0][5] is not None and rows[1][5] is None, f"Invalid SCD2 validity windows: {rows}"

    evidence = {
        "total_snapshot_rows": total_cnt,
        "changed_zone_history": [
            {
                "location_id": r[0],
                "borough": r[1],
                "zone": r[2],
                "service_zone": r[3],
                "dbt_valid_from": r[4],
                "dbt_valid_to": r[5],
            }
            for r in rows
        ],
    }
    print(json.dumps(evidence, indent=2, ensure_ascii=False))
    print("[PASS] SCD Type 2 dbt snapshot verified: LocationID=132 has closed historical row + active current row!")
    if DEMO_DB.exists():
        DEMO_DB.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
