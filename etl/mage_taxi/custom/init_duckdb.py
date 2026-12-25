"""Step 1 (Custom Block): Initialize warehouse.duckdb, 4 schemas (etl, stage, dds, olap),
etl.metadata (lset/cet watermark), etl.batch_run, dynamic etl.dq_rules (9 rules R/A/F, Sev 1-5),
etl.dq_audit_log (Reject vs Suspect), and staging tables.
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

import duckdb
from utils.etl_helpers import get_project_root, open_duckdb

if "custom" not in globals():
    from mage_ai.data_preparation.decorators import custom
if "test" not in globals():
    from mage_ai.data_preparation.decorators import test


@custom
def init_duckdb(*args, **kwargs):
    root = get_project_root()
    con = open_duckdb(read_only=False)
    try:
        # 1. Create schemas + etl.metadata (idempotent)
        con.execute((root / "sql/database/01_create_database.sql").read_text(encoding="utf-8"))
        # 2. Create etl.batch_run, etl.dq_rules (dynamic), and etl.dq_audit_log (idempotent)
        con.execute((root / "sql/staging/04_stg_batch_run.sql").read_text(encoding="utf-8"))
        con.execute("ALTER TABLE etl.batch_run ADD COLUMN IF NOT EXISTS load_config VARCHAR;")
        # Backward-compatible migration if existing warehouse.duckdb has older etl.batch_run schema
        con.execute("ALTER TABLE etl.batch_run ADD COLUMN IF NOT EXISTS stage_name VARCHAR DEFAULT 'stage_load';")
        con.execute("ALTER TABLE etl.batch_run ADD COLUMN IF NOT EXISTS lset TIMESTAMP;")
        con.execute("ALTER TABLE etl.batch_run ADD COLUMN IF NOT EXISTS cet TIMESTAMP;")

        # 3. Create staging tables if they do not exist yet (preserving incremental data)
        con.execute("""
            CREATE TABLE IF NOT EXISTS stage.yellow_tripdata (
                source_file                 VARCHAR     NOT NULL,
                source_file_sha256          VARCHAR(64) NOT NULL,
                source_row_number           BIGINT      NOT NULL,
                source_file_year            SMALLINT    NOT NULL,
                source_file_month           TINYINT     NOT NULL,
                vendor_id                   INTEGER     NULL,
                pickup_datetime             TIMESTAMP   NULL,
                dropoff_datetime            TIMESTAMP   NULL,
                passenger_count             BIGINT      NULL,
                trip_distance_miles         DOUBLE      NULL,
                rate_code_id                BIGINT      NULL,
                store_and_forward_flag      VARCHAR     NULL,
                pickup_location_id          INTEGER     NULL,
                dropoff_location_id         INTEGER     NULL,
                payment_type                BIGINT      NULL,
                fare_amount_usd             DOUBLE      NULL,
                extra_usd                   DOUBLE      NULL,
                mta_tax_usd                 DOUBLE      NULL,
                tip_amount_usd              DOUBLE      NULL,
                tolls_amount_usd            DOUBLE      NULL,
                improvement_surcharge_usd   DOUBLE      NULL,
                total_amount_usd            DOUBLE      NULL,
                congestion_surcharge_usd    DOUBLE      NULL,
                airport_fee_usd             DOUBLE      NULL,
                cbd_congestion_fee_usd      DOUBLE      NULL,
                source_has_cbd_column       BOOLEAN     NOT NULL,
                quality_flags               VARCHAR     NULL,
                stg_loaded_at               TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS stage.quarantine_tripdata (
                source_file                 VARCHAR     NOT NULL,
                source_file_sha256          VARCHAR(64) NOT NULL,
                source_row_number           BIGINT      NOT NULL,
                source_file_year            SMALLINT    NOT NULL,
                source_file_month           TINYINT     NOT NULL,
                vendor_id                   INTEGER     NULL,
                pickup_datetime             TIMESTAMP   NULL,
                dropoff_datetime            TIMESTAMP   NULL,
                passenger_count             BIGINT      NULL,
                trip_distance_miles         DOUBLE      NULL,
                rate_code_id                BIGINT      NULL,
                store_and_forward_flag      VARCHAR     NULL,
                pickup_location_id          INTEGER     NULL,
                dropoff_location_id         INTEGER     NULL,
                payment_type                BIGINT      NULL,
                fare_amount_usd             DOUBLE      NULL,
                extra_usd                   DOUBLE      NULL,
                mta_tax_usd                 DOUBLE      NULL,
                tip_amount_usd              DOUBLE      NULL,
                tolls_amount_usd            DOUBLE      NULL,
                improvement_surcharge_usd   DOUBLE      NULL,
                total_amount_usd            DOUBLE      NULL,
                congestion_surcharge_usd    DOUBLE      NULL,
                airport_fee_usd             DOUBLE      NULL,
                cbd_congestion_fee_usd      DOUBLE      NULL,
                source_has_cbd_column       BOOLEAN     NOT NULL,
                quality_flags               VARCHAR     NULL,
                quarantine_reason           VARCHAR     NOT NULL,
                stg_loaded_at               TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS stage.taxi_zone_lookup (
                location_id     INTEGER   NULL,
                borough         VARCHAR   NULL,
                zone            VARCHAR   NULL,
                service_zone    VARCHAR   NULL,
                stg_loaded_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS stage.taxi_zone_boundary (
                location_id      INTEGER   NOT NULL,
                zone_name        VARCHAR   NULL,
                borough          VARCHAR   NULL,
                shape_leng       DOUBLE    NULL,
                shape_area       DOUBLE    NULL,
                geometry_geojson VARCHAR   NULL,
                stg_loaded_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        """)
        schemas = [
            r[0]
            for r in con.execute(
                "SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('etl','stage','dds','olap') ORDER BY 1"
            ).fetchall()
        ]
        meta_cnt = con.execute("SELECT COUNT(*) FROM etl.metadata").fetchone()[0]
        dq_rules_cnt = con.execute("SELECT COUNT(*) FROM etl.dq_rules WHERE is_enabled").fetchone()[0]
        return {
            "status": "OK",
            "duckdb_version": duckdb.__version__,
            "schemas": schemas,
            "metadata_sources": meta_cnt,
            "enabled_dq_rules": dq_rules_cnt,
        }
    finally:
        con.close()


@test
def test_output(output, *args) -> None:
    assert output is not None, "init_duckdb returned None"
    assert output["schemas"] == ["dds", "etl", "olap", "stage"], f"Unexpected schemas: {output['schemas']}"
    assert output["metadata_sources"] >= 4, "etl.metadata not seeded"
    assert output["enabled_dq_rules"] > 0, f"Expected at least one enabled DQ rules, got {output['enabled_dq_rules']}"
