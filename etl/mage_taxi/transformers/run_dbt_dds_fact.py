"""Step 5 (Transformer / dbt Block): Build dds.Fact_Taxi_Trip and verify exact
row-count conservation against stage.yellow_tripdata (no hardcoded 2024-2025 constant).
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

from utils.etl_helpers import open_duckdb, run_dbt_command

if "transformer" not in globals():
    from mage_ai.data_preparation.decorators import transformer
if "test" not in globals():
    from mage_ai.data_preparation.decorators import test


@transformer
def run_dbt_dds_fact(dims_res=None, *args, **kwargs):
    log = run_dbt_command(["run", "--select", "fact_taxi_trip"])
    con = open_duckdb(read_only=True)
    try:
        fact_cnt = con.execute("SELECT COUNT(*) FROM dds.Fact_Taxi_Trip").fetchone()[0]
        stage_cnt = con.execute("SELECT COUNT(*) FROM stage.yellow_tripdata").fetchone()[0]
    finally:
        con.close()
    return {
        "status": "OK",
        "fact_rows": fact_cnt,
        "stage_valid_rows": stage_cnt,
        "dbt_log_tail": log[-1200:],
    }


@test
def test_output(output, *args) -> None:
    assert output is not None, "run_dbt_dds_fact returned None"
    assert output["fact_rows"] > 0, "dds.Fact_Taxi_Trip is empty"
    assert output["fact_rows"] == output["stage_valid_rows"], (
        f"Fact ({output['fact_rows']:,}) != Stage ({output['stage_valid_rows']:,})"
    )
