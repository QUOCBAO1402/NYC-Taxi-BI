"""Step 4 (Transformer / dbt Block): Build all 7 Conformed Dimensions in schema dds
and execute dbt snapshot (SCD Type 2 history tracking on Dim_Location: snap_dim_location).
"""
from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path

# Mage runs block source through exec(), where __file__ does not exist.
if "__file__" in globals():
    _MAGE_ROOT = Path(__file__).resolve().parents[1]
else:
    _MAGE_ROOT = Path(os.environ.get("PROJECT_ROOT") or Path.cwd()).resolve() / "etl" / "mage_taxi"
if str(_MAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MAGE_ROOT))

from utils.etl_helpers import get_scope_bounds, open_duckdb, run_dbt_command

if "transformer" not in globals():
    from mage_ai.data_preparation.decorators import transformer
if "test" not in globals():
    from mage_ai.data_preparation.decorators import test


@transformer
def run_dbt_dds_dims(upstream_res=None, *args, **kwargs):
    log = run_dbt_command(
        [
            "run",
            "--select",
            "dim_date",
            "dim_time",
            "dim_location",
            "dim_vendor",
            "dim_payment_type",
            "dim_rate_code",
            "dim_passenger_group",
        ]
    )
    snap_log = run_dbt_command(["snapshot"])

    con = open_duckdb(read_only=True)
    try:
        counts = {
            tbl: con.execute(f"SELECT COUNT(*) FROM dds.{tbl}").fetchone()[0]
            for tbl in (
                "Dim_Date",
                "Dim_Time",
                "Dim_Location",
                "Dim_Vendor",
                "Dim_PaymentType",
                "Dim_RateCode",
                "Dim_PassengerGroup",
            )
        }
        snap_cnt = con.execute("SELECT COUNT(*) FROM dds.snap_dim_location").fetchone()[0]
    finally:
        con.close()
    return {
        "status": "OK",
        "dimension_counts": counts,
        "scd2_snapshot_rows": snap_cnt,
        "dbt_log_tail": log[-1000:],
        "dbt_snapshot_tail": snap_log[-600:],
    }


@test
def test_output(output, *args) -> None:
    start, end = (datetime.fromisoformat(v) for v in get_scope_bounds())
    expected = {
        "Dim_Date": (end.date() - start.date()).days + 32,  # scope + 31 dropoff days + Unknown
        "Dim_Time": 1441,
        "Dim_Location": 266,
        "Dim_Vendor": 5,
        "Dim_PaymentType": 8,
        "Dim_RateCode": 8,
        "Dim_PassengerGroup": 7,
    }
    assert output["dimension_counts"] == expected, f"Dimension mismatch: {output['dimension_counts']}"
    assert output["scd2_snapshot_rows"] >= 265, f"SCD2 snapshot rows too low: {output['scd2_snapshot_rows']}"
