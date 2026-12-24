"""End-to-end Phase 3 Milestone 1 ETL runner.
Executes the exact 9 Mage.ai pipeline blocks sequentially with timing & evidence logging,
producing:
  - data/duckdb/warehouse.duckdb (etl, stage, dds, olap schemas + SCD2 snapshot + Audit logs)
  - data/exports/parquet/*.parquet + taxi_zones_wgs84.geojson + taxi_zones_wgs84.topojson (22 files)
  - tmp/phase3_milestone1_summary.json
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
MAGE_ROOT = ROOT / "etl" / "mage_taxi"
if str(MAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(MAGE_ROOT))

# Lightweight no-op decorators when executed outside Mage.ai runtime
import builtins
if not hasattr(builtins, "custom"):
    def _noop_dec(fn):
        return fn
    import types
    fake_mod = types.ModuleType("mage_ai.data_preparation.decorators")
    fake_mod.custom = _noop_dec
    fake_mod.data_loader = _noop_dec
    fake_mod.transformer = _noop_dec
    fake_mod.data_exporter = _noop_dec
    fake_mod.test = _noop_dec
    sys.modules.setdefault("mage_ai", types.ModuleType("mage_ai"))
    sys.modules.setdefault("mage_ai.data_preparation", types.ModuleType("mage_ai.data_preparation"))
    sys.modules.setdefault("mage_ai.data_preparation.decorators", fake_mod)

from utils.etl_helpers import open_duckdb
from custom.init_duckdb import init_duckdb, test_output as test_init
from data_loaders.get_lset_cet import get_lset_cet, test_output as test_lset
from data_loaders.load_stage_trips import load_stage_trips, test_output as test_trips
from data_loaders.load_stage_zones_and_boundary import (
    load_stage_zones_and_boundary,
    test_output as test_zones,
)
from transformers.run_dbt_dds_dims import run_dbt_dds_dims, test_output as test_dims
from transformers.run_dbt_dds_fact import run_dbt_dds_fact, test_output as test_fact
from transformers.run_quality_reconcile_gate import (
    run_quality_reconcile_gate,
    test_output as test_gate,
)
from transformers.run_dbt_olap_cubes import run_dbt_olap_cubes, test_output as test_olap
from data_exporters.export_parquet_for_powerbi import (
    export_parquet_for_powerbi,
    test_output as test_export,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run NYC-Taxi-BI Phase 3 ETL pipeline.")
    parser.add_argument("--force-reload", action="store_true", help="Force reload Parquet files into Staging.")
    parser.add_argument("--skip-dds-build", action="store_true", help="Skip rebuilding DDS dims/fact when already loaded.")
    parser.add_argument(
        "--evidence-path",
        default="tmp/phase3_milestone1_summary.json",
        help="Relative or absolute path to write execution summary JSON.",
    )
    args = parser.parse_args()

    t0_all = time.perf_counter()
    summary: dict = {
        "runtime": {
            "python_version": platform.python_version(),
            "duckdb_version": duckdb.__version__,
            "platform": platform.platform(),
        },
        "steps": {},
    }

    def run_step(name: str, fn, tester, *fn_args, **fn_kwargs):
        print(f"\n==================== {name} ====================", flush=True)
        t0 = time.perf_counter()
        out = fn(*fn_args, **fn_kwargs)
        tester(out)
        elapsed = round(time.perf_counter() - t0, 2)
        summary["steps"][name] = {"elapsed_seconds": elapsed, "result": out}
        print(f"[PASS] {name} completed in {elapsed:.2f}s", flush=True)
        return out

    r1 = run_step("1_init_duckdb", init_duckdb, test_init)
    r2 = run_step("2_get_lset_cet", get_lset_cet, test_lset, r1)
    r3a = run_step("3a_load_stage_trips", load_stage_trips, test_trips, r2, force_reload=args.force_reload)
    r3b = run_step("3b_load_stage_zones_and_boundary", load_stage_zones_and_boundary, test_zones, r3a, force_reload=args.force_reload)
    # A failed previous run may already have committed Stage. A no-op this
    # time alone is not sufficient proof that the DDS is current.
    with open_duckdb() as con:
        con.execute('CREATE TABLE IF NOT EXISTS etl.dds_checkpoint (batch_id BIGINT)')
        latest = con.execute("SELECT max(batch_id) FROM etl.batch_run WHERE status='SUCCESS'").fetchone()[0]
        built = con.execute('SELECT max(batch_id) FROM etl.dds_checkpoint').fetchone()[0]
    if args.skip_dds_build and (not built or latest != built):
        raise RuntimeError('No matching DDS checkpoint. Rerun without --skip-dds-build.')
    if args.skip_dds_build:
        print("\n[SKIP] Steps 4 & 5 skipped (--skip-dds-build); reusing existing dds.* tables.", flush=True)
        r4, r5 = None, None
    else:
        r4 = run_step("4_run_dbt_dds_dims", run_dbt_dds_dims, test_dims, r3b)
        r5 = run_step("5_run_dbt_dds_fact", run_dbt_dds_fact, test_fact, r4)
    r6 = run_step("6_run_quality_reconcile_gate", run_quality_reconcile_gate, test_gate, r5)
    if not args.skip_dds_build:
        with open_duckdb() as con:
            con.execute('CREATE OR REPLACE TABLE etl.dds_checkpoint AS SELECT ?::BIGINT AS batch_id', [latest])
    r7 = run_step("7_run_dbt_olap_cubes", run_dbt_olap_cubes, test_olap, r6)
    r8 = run_step("8_export_parquet_for_powerbi", export_parquet_for_powerbi, test_export, r7)

    summary["total_elapsed_seconds"] = round(time.perf_counter() - t0_all, 2)
    ev_path = Path(args.evidence_path)
    if not ev_path.is_absolute():
        ev_path = (ROOT / ev_path).resolve()
    ev_path.parent.mkdir(parents=True, exist_ok=True)
    ev_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    print("\n============================================================")
    print(f"PHASE 3 MILESTONE 1 COMPLETED 100% PASS in {summary['total_elapsed_seconds']:.2f}s!")
    print(f"Evidence saved to: {ev_path}")
    print("============================================================")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
