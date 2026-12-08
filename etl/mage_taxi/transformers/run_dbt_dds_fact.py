"""Step 5 (Transformer / dbt Block): Build dds.Fact_Taxi_Trip (89,888,448 rows)."""
from __future__ import annotations

import sys
from pathlib import Path

_MAGE_ROOT = Path(__file__).resolve().parents[1]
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
    finally:
        con.close()
    return {"status": "OK", "fact_rows": fact_cnt, "dbt_log_tail": log[-1200:]}


@test
def test_output(output, *args) -> None:
    assert output is not None, "run_dbt_dds_fact returned None"
    assert output["fact_rows"] == 89_888_448, f"Expected 89,888,448 fact rows, got {output['fact_rows']:,}"
