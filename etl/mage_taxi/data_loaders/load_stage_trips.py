"""Step 3a (Data Loader): Load all 24 NYC Yellow Taxi Parquet files (2024-2025)
directly in DuckDB SQL (zero Pandas OOM), unifying 19/20 columns, enforcing
3 hard quarantine rules, and logging every file into etl.batch_run & etl.metadata.
"""
from __future__ import annotations

import sys
from pathlib import Path

_MAGE_ROOT = Path(__file__).resolve().parents[1]
if str(_MAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MAGE_ROOT))

from utils.etl_helpers import open_duckdb

if "data_loader" not in globals():
    from mage_ai.data_preparation.decorators import data_loader
if "test" not in globals():
    from mage_ai.data_preparation.decorators import test


@data_loader
def load_stage_trips(manifest_payload, *args, **kwargs):
    force_reload = bool(kwargs.get("force_reload", False))
    files = manifest_payload["files"]
    con = open_duckdb(read_only=False)
    processed = 0
    skipped = 0

    try:
        for item in files:
            src_name = item["source_name"]
            src_file = item["source_file"]
            abs_path = item["abs_path"]
            sha = item["sha256"]
            yr = int(item["year"])
            mo = int(item["month"])

            if item.get("already_loaded") and not force_reload:
                skipped += 1
                continue

            batch_id = con.execute(
                """
                INSERT INTO etl.batch_run (
                    batch_name, source_name, source_file, source_file_sha256,
                    source_file_year, source_file_month, status
                )
                VALUES (?, ?, ?, ?, ?, ?, 'RUNNING')
                RETURNING batch_id
                """,
                [f"stage_load_{yr}_{mo:02d}", src_name, src_file, sha, yr, mo],
            ).fetchone()[0]

            try:
                # Inspect schema to detect 2024 (19 cols) vs 2025 (20 cols with cbd_congestion_fee)
                cols = {
                    r[0].lower()
                    for r in con.execute(
                        f"DESCRIBE SELECT * FROM read_parquet('{abs_path}') LIMIT 0"
                    ).fetchall()
                }
                has_cbd = "cbd_congestion_fee" in cols
                cbd_expr = "CAST(cbd_congestion_fee AS DOUBLE)" if has_cbd else "CAST(NULL AS DOUBLE)"

                # Idempotent cleanup of prior rows for this source_file
                con.execute("DELETE FROM stage.yellow_tripdata WHERE source_file = ?", [src_file])
                con.execute("DELETE FROM stage.quarantine_tripdata WHERE source_file = ?", [src_file])

                # Single-pass DuckDB temp table classifying valid vs 3 hard quarantine rules
                con.execute("DROP TABLE IF EXISTS _tmp_classified;")
                con.execute(
                    f"""
                    CREATE TEMP TABLE _tmp_classified AS
                    WITH raw_rows AS (
                        SELECT
                            row_number() OVER ()                           AS source_row_number,
                            CAST(VendorID AS INTEGER)                      AS vendor_id,
                            CAST(tpep_pickup_datetime AS TIMESTAMP)        AS pickup_datetime,
                            CAST(tpep_dropoff_datetime AS TIMESTAMP)       AS dropoff_datetime,
                            CAST(passenger_count AS BIGINT)                AS passenger_count,
                            CAST(trip_distance AS DOUBLE)                  AS trip_distance_miles,
                            CAST(RatecodeID AS BIGINT)                     AS rate_code_id,
                            CAST(store_and_fwd_flag AS VARCHAR)            AS store_and_forward_flag,
                            CAST(PULocationID AS INTEGER)                  AS pickup_location_id,
                            CAST(DOLocationID AS INTEGER)                  AS dropoff_location_id,
                            CAST(payment_type AS BIGINT)                   AS payment_type,
                            CAST(fare_amount AS DOUBLE)                    AS fare_amount_usd,
                            CAST(extra AS DOUBLE)                          AS extra_usd,
                            CAST(mta_tax AS DOUBLE)                        AS mta_tax_usd,
                            CAST(tip_amount AS DOUBLE)                     AS tip_amount_usd,
                            CAST(tolls_amount AS DOUBLE)                   AS tolls_amount_usd,
                            CAST(improvement_surcharge AS DOUBLE)          AS improvement_surcharge_usd,
                            CAST(total_amount AS DOUBLE)                   AS total_amount_usd,
                            CAST(congestion_surcharge AS DOUBLE)           AS congestion_surcharge_usd,
                            CAST(Airport_fee AS DOUBLE)                    AS airport_fee_usd,
                            {cbd_expr}                                     AS cbd_congestion_fee_usd
                        FROM read_parquet('{abs_path}')
                    ),
                    deduped AS (
                        SELECT
                            *,
                            row_number() OVER (
                                PARTITION BY
                                    vendor_id, pickup_datetime, dropoff_datetime, passenger_count,
                                    trip_distance_miles, rate_code_id, store_and_forward_flag,
                                    pickup_location_id, dropoff_location_id, payment_type,
                                    fare_amount_usd, extra_usd, mta_tax_usd, tip_amount_usd,
                                    tolls_amount_usd, improvement_surcharge_usd, total_amount_usd,
                                    congestion_surcharge_usd, airport_fee_usd, cbd_congestion_fee_usd
                                ORDER BY source_row_number
                            ) AS dup_rn
                        FROM raw_rows
                    )
                    SELECT
                        *,
                        CASE
                            WHEN pickup_datetime IS NULL
                              OR pickup_datetime < TIMESTAMP '2024-01-01 00:00:00'
                              OR pickup_datetime >= TIMESTAMP '2026-01-01 00:00:00'
                                THEN 'pickup_outside_2024_2025_scope'
                            WHEN dropoff_datetime IS NULL
                              OR dropoff_datetime < pickup_datetime
                                THEN 'dropoff_before_pickup'
                            WHEN dup_rn > 1
                                THEN 'exact_duplicate_surplus'
                            ELSE NULL
                        END AS quarantine_reason,
                        NULLIF(
                            CONCAT_WS(
                                ';',
                                CASE WHEN passenger_count IS NULL THEN 'missing_passenger' END,
                                CASE WHEN total_amount_usd <= 0 THEN 'non_positive_total' END,
                                CASE WHEN trip_distance_miles <= 0 THEN 'non_positive_distance' END
                            ),
                            ''
                        ) AS quality_flags
                    FROM deduped;
                    """
                )

                # Insert valid rows into stage.yellow_tripdata
                con.execute(
                    f"""
                    INSERT INTO stage.yellow_tripdata (
                        source_file, source_file_sha256, source_row_number,
                        source_file_year, source_file_month,
                        vendor_id, pickup_datetime, dropoff_datetime, passenger_count,
                        trip_distance_miles, rate_code_id, store_and_forward_flag,
                        pickup_location_id, dropoff_location_id, payment_type,
                        fare_amount_usd, extra_usd, mta_tax_usd, tip_amount_usd,
                        tolls_amount_usd, improvement_surcharge_usd, total_amount_usd,
                        congestion_surcharge_usd, airport_fee_usd, cbd_congestion_fee_usd,
                        source_has_cbd_column, quality_flags
                    )
                    SELECT
                        ?, ?, source_row_number, ?, ?,
                        vendor_id, pickup_datetime, dropoff_datetime, passenger_count,
                        trip_distance_miles, rate_code_id, store_and_forward_flag,
                        pickup_location_id, dropoff_location_id, payment_type,
                        fare_amount_usd, extra_usd, mta_tax_usd, tip_amount_usd,
                        tolls_amount_usd, improvement_surcharge_usd, total_amount_usd,
                        congestion_surcharge_usd, airport_fee_usd, cbd_congestion_fee_usd,
                        ?, quality_flags
                    FROM _tmp_classified
                    WHERE quarantine_reason IS NULL;
                    """,
                    [src_file, sha, yr, mo, has_cbd],
                )

                # Insert quarantined rows into stage.quarantine_tripdata
                con.execute(
                    f"""
                    INSERT INTO stage.quarantine_tripdata (
                        source_file, source_file_sha256, source_row_number,
                        source_file_year, source_file_month,
                        vendor_id, pickup_datetime, dropoff_datetime, passenger_count,
                        trip_distance_miles, rate_code_id, store_and_forward_flag,
                        pickup_location_id, dropoff_location_id, payment_type,
                        fare_amount_usd, extra_usd, mta_tax_usd, tip_amount_usd,
                        tolls_amount_usd, improvement_surcharge_usd, total_amount_usd,
                        congestion_surcharge_usd, airport_fee_usd, cbd_congestion_fee_usd,
                        source_has_cbd_column, quality_flags, quarantine_reason
                    )
                    SELECT
                        ?, ?, source_row_number, ?, ?,
                        vendor_id, pickup_datetime, dropoff_datetime, passenger_count,
                        trip_distance_miles, rate_code_id, store_and_forward_flag,
                        pickup_location_id, dropoff_location_id, payment_type,
                        fare_amount_usd, extra_usd, mta_tax_usd, tip_amount_usd,
                        tolls_amount_usd, improvement_surcharge_usd, total_amount_usd,
                        congestion_surcharge_usd, airport_fee_usd, cbd_congestion_fee_usd,
                        ?, quality_flags, quarantine_reason
                    FROM _tmp_classified
                    WHERE quarantine_reason IS NOT NULL;
                    """,
                    [src_file, sha, yr, mo, has_cbd],
                )

                stats = con.execute(
                    """
                    SELECT
                        COUNT(*) AS rows_read,
                        COUNT(*) FILTER (WHERE quarantine_reason IS NULL) AS rows_valid,
                        COUNT(*) FILTER (WHERE quarantine_reason IS NOT NULL) AS rows_quar,
                        COALESCE(SUM(total_amount_usd) FILTER (WHERE quarantine_reason IS NULL), 0.0) AS valid_total
                    FROM _tmp_classified
                    """
                ).fetchone()
                con.execute("DROP TABLE IF EXISTS _tmp_classified;")

                con.execute(
                    """
                    UPDATE etl.batch_run
                    SET status = 'SUCCESS',
                        rows_read = ?,
                        rows_loaded_stage = ?,
                        rows_quarantined = ?,
                        total_amount_sum = ?,
                        completed_at = CURRENT_TIMESTAMP
                    WHERE batch_id = ?
                    """,
                    [stats[0], stats[1], stats[2], stats[3], batch_id],
                )
                processed += 1
                print(
                    f"[load_stage_trips] {yr}-{mo:02d}: read={stats[0]:,} | valid={stats[1]:,} | quarantine={stats[2]:,}"
                )
            except Exception as exc:
                con.execute(
                    """
                    UPDATE etl.batch_run
                    SET status = 'FAILED', completed_at = CURRENT_TIMESTAMP, error_message = ?
                    WHERE batch_id = ?
                    """,
                    [str(exc)[:1000], batch_id],
                )
                raise

        # Update watermark lset/cet in etl.metadata for 2024 and 2025 trip sources
        con.execute(
            """
            UPDATE etl.metadata
            SET lset = cet, cet = CURRENT_TIMESTAMP
            WHERE source_name IN ('yellow_tripdata_2024', 'yellow_tripdata_2025');
            """
        )

        valid_cnt = con.execute("SELECT COUNT(*) FROM stage.yellow_tripdata").fetchone()[0]
        quar_cnt = con.execute("SELECT COUNT(*) FROM stage.quarantine_tripdata").fetchone()[0]
        quar_breakdown = con.execute(
            "SELECT quarantine_reason, COUNT(*) FROM stage.quarantine_tripdata GROUP BY 1 ORDER BY 1"
        ).fetchall()

        return {
            "files_processed": processed,
            "files_skipped_incremental": skipped,
            "stage_valid_rows": valid_cnt,
            "stage_quarantine_rows": quar_cnt,
            "quarantine_breakdown": dict(quar_breakdown),
        }
    finally:
        con.close()


@test
def test_output(output, *args) -> None:
    assert output is not None, "load_stage_trips returned None"
    assert output["stage_valid_rows"] == 89_888_448, (
        f"Expected 89,888,448 valid rows, got {output['stage_valid_rows']:,}"
    )
    assert output["stage_quarantine_rows"] == 3_874, (
        f"Expected 3,874 quarantine rows, got {output['stage_quarantine_rows']:,}"
    )
