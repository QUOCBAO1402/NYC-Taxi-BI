"""Step 6 (Fail-Fast Quality Gate): Run dbt schema tests on DDS + all 26 SQL checks
in tests/data-quality/verify_dds_integrity.sql. Stops pipeline immediately on failure.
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

from utils.etl_helpers import get_project_root, open_duckdb, record_dds_checkpoint, run_dbt_command

if "transformer" not in globals():
    from mage_ai.data_preparation.decorators import transformer
if "test" not in globals():
    from mage_ai.data_preparation.decorators import test


@transformer
def run_quality_reconcile_gate(fact_res=None, *args, **kwargs):
    root = get_project_root()

    # 1. Run dbt schema & singular tests on DDS models (exclude OLAP reconciliation test which runs in Step 7)
    dbt_test_log = run_dbt_command(
        ["test", "--select", "models/dds", "--exclude", "assert_staging_dds_olap_reconcile"]
    )

    # 2. Run 26-check verify_dds_integrity.sql
    con = open_duckdb(read_only=True)
    try:
        integrity_sql = (root / "tests/data-quality/verify_dds_integrity.sql").read_text(encoding="utf-8")
        integrity_rows = con.execute(integrity_sql).fetchall()
    finally:
        con.close()

    results = [
        {"test_id": r[0], "test_name": r[1], "violations": int(r[2]), "status": r[3]}
        for r in integrity_rows
    ]
    failed = [r for r in results if r["status"] != "PASS"]
    if failed:
        raise RuntimeError(f"DDS Integrity Gate FAILED: {failed}")
    record_dds_checkpoint()

    return {
        "status": "PASS",
        "integrity_checks_passed": len(results),
        "integrity_results": results,
        "dbt_test_tail": dbt_test_log[-1500:],
    }


@test
def test_output(output, *args) -> None:
    assert output is not None and output["status"] == "PASS"
    assert output["integrity_checks_passed"] == 26
