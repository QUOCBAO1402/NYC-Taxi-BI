"""Step 7 (Transformer / dbt OLAP Block): Build all 3 OLAP Cubes + 4 Agg tables
in schema olap, run dbt OLAP tests & full Raw <-> Stage <-> DDS <-> OLAP reconciliation.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Mage runs block source through exec(), where __file__ does not exist.
if "__file__" in globals():
    _MAGE_ROOT = Path(__file__).resolve().parents[1]
else:
    _MAGE_ROOT = Path(os.environ.get("PROJECT_ROOT") or Path.cwd()).resolve() / "etl" / "mage_taxi"
if str(_MAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MAGE_ROOT))

from utils.etl_helpers import get_project_root, open_duckdb, run_dbt_command

if "transformer" not in globals():
    from mage_ai.data_preparation.decorators import transformer
if "test" not in globals():
    from mage_ai.data_preparation.decorators import test


@transformer
def run_dbt_olap_cubes(gate_res=None, *args, **kwargs):
    root = get_project_root()

    # 1. Build all 7 models in schema olap
    run_log = run_dbt_command(["run", "--select", "models/olap"])

    # 2. Run dbt tests on OLAP models & reconciliation singular test
    test_log = run_dbt_command(["test", "--select", "models/olap", "assert_staging_dds_olap_reconcile"])

    # 3. Collect OLAP row counts and full reconciliation report
    con = open_duckdb(read_only=True)
    try:
        olap_tables = [
            "cube_trip_revenue",
            "cube_pickup_dropoff_time",
            "cube_passenger_rate",
            "agg_revenue_location_vendor_hourly",
            "agg_revenue_daily_borough_vendor",
            "agg_routes_monthly",
            "agg_zone_spatial",
        ]
        olap_counts = {
            t: con.execute(f"SELECT COUNT(*) FROM olap.{t}").fetchone()[0] for t in olap_tables
        }
        reconcile_sql = (root / "tests/reconciliation/reconcile_staging_to_dds.sql").read_text(encoding="utf-8")
        reconcile_rows = con.execute(reconcile_sql).fetchall()
    finally:
        con.close()

    reconcile = [
        {
            "check_id": r[0],
            "metric": r[1],
            "left_value": float(r[2]),
            "right_value": float(r[3]),
            "abs_delta": float(r[4]),
            "tolerance": float(r[5]),
            "status": r[6],
        }
        for r in reconcile_rows
    ]
    if sorted(r['check_id'] for r in reconcile) != [f'R{i:02d}' for i in range(1, 17)]:
        raise RuntimeError('Expected exactly R01 through R16')
    failed = [r for r in reconcile if r["status"] != "PASS"]
    if failed:
        raise RuntimeError(f"Reconciliation FAILED: {failed}")

    return {
        "status": "PASS",
        "olap_counts": olap_counts,
        "reconcile_checks_passed": len(reconcile),
        "reconcile_results": reconcile,
        "dbt_run_tail": run_log[-1000:],
        "dbt_test_tail": test_log[-1000:],
    }


@test
def test_output(output, *args) -> None:
    assert output is not None and output["status"] == "PASS"
    assert output["reconcile_checks_passed"] == 16
    assert all(v > 0 for v in output["olap_counts"].values())
