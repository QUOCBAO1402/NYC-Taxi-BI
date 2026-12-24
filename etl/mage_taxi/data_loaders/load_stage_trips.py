"""Step 3a (Data Loader): Load NYC Yellow Taxi Parquet files directly in DuckDB SQL
(zero Pandas OOM) with:
  - Deterministic physical row numbering via read_parquet(..., file_row_number=true)
    so TripKey = sha256(source_file || '/' || source_row_number) is 100% idempotent
    even under preserve_insertion_order = false.
  - Dynamic DQ rules driven by etl.dq_rules (R/A/F groups, Severity 1-5, is_enabled).
  - Atomic per-file transaction (BEGIN / COMMIT / ROLLBACK) writing:
      * stage.yellow_tripdata (clean + pipe-delimited quality_flags)
      * stage.quarantine_tripdata (Reject Severity 4-5)
      * etl.dq_audit_log (Reject Severity 4-5 + Suspect Severity 1-3)
      * etl.batch_run (with stage_name, lset, cet)
  - Accurate watermark update in etl.metadata ONLY for sources with newly processed files.
"""
from __future__ import annotations

import sys
from pathlib import Path

_MAGE_ROOT = Path(__file__).resolve().parents[1]
if str(_MAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MAGE_ROOT))

from utils.etl_helpers import (
    current_trips, trip_config, compute_sha256,
    get_sample_row_limit,
    get_scope_bounds,
    open_duckdb,
    sql_quote_str,
)

if "data_loader" not in globals():
    from mage_ai.data_preparation.decorators import data_loader
if "test" not in globals():
    from mage_ai.data_preparation.decorators import test


def _load_active_dq_rules(con) -> dict[str, dict]:
    rows = con.execute(
        """
        SELECT rule_code, rule_name, rule_group, severity_level, action, threshold_value, is_enabled
        FROM etl.dq_rules
        """
    ).fetchall()
    return {
        r[0]: {
            "rule_code": r[0],
            "rule_name": r[1],
            "rule_group": r[2],
            "severity_level": int(r[3]),
            "action": r[4],
            "threshold_value": float(r[5]) if r[5] is not None else None,
            "is_enabled": bool(r[6]),
        }
        for r in rows
    }


@data_loader
def load_stage_trips(manifest_payload, *args, **kwargs):
    force_reload = bool(kwargs.get("force_reload", False))
    files = manifest_payload["files"]
    scope_start, scope_end = get_scope_bounds()
    sample_limit = get_sample_row_limit()

    con = open_duckdb(read_only=False)
    processed = 0
    skipped = 0
    batch_stats_list: list[dict] = []

    try:
        config = trip_config(con)
        current = current_trips(con)
        dq_rules = _load_active_dq_rules(con)

        r01_on = dq_rules.get("R01_OUTSIDE_SCOPE", {}).get("is_enabled", True)
        r02_on = dq_rules.get("R02_DROPOFF_BEFORE_PICKUP", {}).get("is_enabled", True)
        r03_on = dq_rules.get("R03_EXACT_DUPLICATE", {}).get("is_enabled", True)
        a01_on = dq_rules.get("A01_SPEED_OVER_80_MPH", {}).get("is_enabled", True)
        a01_thr = dq_rules.get("A01_SPEED_OVER_80_MPH", {}).get("threshold_value")
        a02_on = dq_rules.get("A02_EXTREME_DISTANCE", {}).get("is_enabled", True)
        a02_thr = dq_rules.get("A02_EXTREME_DISTANCE", {}).get("threshold_value")
        a01_thr = 80.0 if a01_thr is None else a01_thr
        a02_thr = 100.0 if a02_thr is None else a02_thr
        a03_on = dq_rules.get("A03_NON_POSITIVE_DISTANCE", {}).get("is_enabled", True)
        f01_on = dq_rules.get("F01_NON_POSITIVE_TOTAL", {}).get("is_enabled", True)
        f02_on = dq_rules.get("F02_ZERO_PASSENGER", {}).get("is_enabled", True)
        f03_on = dq_rules.get("F03_MISSING_PASSENGER", {}).get("is_enabled", True)

        quarantine_clauses: list[str] = []
        if r01_on:
            quarantine_clauses.append(
                f"WHEN pickup_datetime IS NULL "
                f"OR pickup_datetime < TIMESTAMP {sql_quote_str(scope_start)} "
                f"OR pickup_datetime >= TIMESTAMP {sql_quote_str(scope_end)} "
                f"THEN 'pickup_outside_2024_2025_scope'"
            )
        if r02_on:
            quarantine_clauses.append(
                "WHEN dropoff_datetime IS NULL OR dropoff_datetime < pickup_datetime "
                "THEN 'dropoff_before_pickup'"
            )
        if r03_on:
            quarantine_clauses.append("WHEN dup_rn > 1 THEN 'exact_duplicate_surplus'")
        quarantine_case_sql = (
            "CASE " + " ".join(quarantine_clauses) + " ELSE NULL END"
            if quarantine_clauses
            else "CAST(NULL AS VARCHAR)"
        )

        flag_exprs: list[str] = []
        if a01_on:
            flag_exprs.append(f"CASE WHEN calc_speed_mph > {a01_thr} THEN 'speed_over_{a01_thr:g}_mph' END")
        if a02_on:
            flag_exprs.append(f"CASE WHEN trip_distance_miles > {a02_thr} THEN 'extreme_distance' END")
        if a03_on:
            flag_exprs.append("CASE WHEN trip_distance_miles <= 0 THEN 'non_positive_distance' END")
        if f01_on:
            flag_exprs.append("CASE WHEN total_amount_usd <= 0 THEN 'non_positive_total' END")
        if f02_on:
            flag_exprs.append("CASE WHEN passenger_count = 0 THEN 'zero_passenger' END")
        if f03_on:
            flag_exprs.append("CASE WHEN passenger_count IS NULL THEN 'missing_passenger' END")

        flags_sql = (
            f"NULLIF(CONCAT_WS('|', {', '.join(flag_exprs)}), '')"
            if flag_exprs
            else "CAST(NULL AS VARCHAR)"
        )

        limit_sql = f"WHERE file_row_number < {int(sample_limit)}" if sample_limit else ""

        for item in files:
            src_name = item["source_name"]
            src_file = item["source_file"]
            abs_path = item["abs_path"]
            sha = item["sha256"]
            yr = int(item["year"])
            mo = int(item["month"])

            if current.get((src_name, src_file)) == (sha, config) and not force_reload:
                skipped += 1
                continue

            wm_row = con.execute(
                "SELECT lset, cet FROM etl.metadata WHERE source_name = ?",
                [src_name],
            ).fetchone()
            cur_lset = wm_row[1] if wm_row else None

            batch_id = con.execute(
                """
                INSERT INTO etl.batch_run (
                    batch_name, stage_name, source_name, source_file, source_file_sha256,
                    source_file_year, source_file_month, lset, cet, status
                )
                VALUES (?, 'stage_trips', ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, 'RUNNING')
                RETURNING batch_id
                """,
                [f"stage_load_{yr}_{mo:02d}", src_name, src_file, sha, yr, mo, cur_lset],
            ).fetchone()[0]

            q_abs_path = sql_quote_str(abs_path)
            try:
                # Detect 2024 (19 cols) vs 2025+ (20 cols with cbd_congestion_fee)
                cols = {
                    r[0].lower()
                    for r in con.execute(
                        f"DESCRIBE SELECT * FROM read_parquet({q_abs_path}) LIMIT 0"
                    ).fetchall()
                }
                has_cbd = "cbd_congestion_fee" in cols
                cbd_expr = "CAST(cbd_congestion_fee AS DOUBLE)" if has_cbd else "CAST(NULL AS DOUBLE)"

                # Build temp classification table outside transaction first? No — inside atomic txn!
                con.execute("BEGIN TRANSACTION;")
                try:
                    # Idempotent cleanup of prior staged rows & audit logs for this source_file
                    con.execute("DELETE FROM stage.yellow_tripdata WHERE source_file = ?", [src_file])
                    con.execute("DELETE FROM stage.quarantine_tripdata WHERE source_file = ?", [src_file])
                    con.execute("DELETE FROM etl.dq_audit_log WHERE source_file = ?", [src_file])

                    con.execute("DROP TABLE IF EXISTS _tmp_classified;")
                    con.execute(
                        f"""
                        CREATE TEMP TABLE _tmp_classified AS
                        WITH raw_rows AS (
                            SELECT
                                CAST(file_row_number + 1 AS BIGINT)            AS source_row_number,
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
                            FROM read_parquet({q_abs_path}, file_row_number=true)
                            {limit_sql}
                        ),
                        enriched AS (
                            SELECT
                                *,
                                CASE
                                    WHEN trip_distance_miles > 0
                                     AND dropoff_datetime IS NOT NULL
                                     AND pickup_datetime IS NOT NULL
                                     AND epoch(dropoff_datetime - pickup_datetime) > 0
                                    THEN trip_distance_miles / (epoch(dropoff_datetime - pickup_datetime) / 3600.0)
                                    ELSE NULL
                                END AS calc_speed_mph,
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
                            {quarantine_case_sql} AS quarantine_reason,
                            {flags_sql} AS quality_flags
                        FROM enriched;
                        """
                    )

                    # Insert valid rows into stage.yellow_tripdata
                    con.execute(
                        """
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

                    # Insert quarantined rows (Reject Severity 4-5) into stage.quarantine_tripdata
                    con.execute(
                        """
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
                    rows_read = int(stats[0])
                    rows_valid = int(stats[1])
                    rows_quar = int(stats[2])

                    source_rows = con.execute(f"SELECT count(*) FROM read_parquet({q_abs_path})").fetchone()[0]
                    expected = min(source_rows, sample_limit) if sample_limit else source_rows
                    if rows_valid + rows_quar != expected or compute_sha256(Path(abs_path)) != sha:
                        raise RuntimeError(f"Source changed or row conservation failed: {src_file}")

                    # Populate etl.dq_audit_log for BOTH Reject (Sev 4-5) and Suspect (Sev 1-3)
                    con.execute(
                        f"""
                        WITH batch_counts AS (
                            -- Branch 1: Reject (Severity 4-5) from quarantine_reason
                            SELECT 'R01_OUTSIDE_SCOPE' AS rule_code,
                                   COUNT(*) FILTER (WHERE quarantine_reason = 'pickup_outside_2024_2025_scope') AS affected_rows
                            FROM _tmp_classified
                            UNION ALL
                            SELECT 'R02_DROPOFF_BEFORE_PICKUP',
                                   COUNT(*) FILTER (WHERE quarantine_reason = 'dropoff_before_pickup')
                            FROM _tmp_classified
                            UNION ALL
                            SELECT 'R03_EXACT_DUPLICATE',
                                   COUNT(*) FILTER (WHERE quarantine_reason = 'exact_duplicate_surplus')
                            FROM _tmp_classified
                            -- Branch 2: Suspect (Severity 1-3) on valid rows loaded into DW
                            UNION ALL
                            SELECT 'A01_SPEED_OVER_80_MPH',
                                   COUNT(*) FILTER (WHERE quarantine_reason IS NULL AND calc_speed_mph > {a01_thr})
                            FROM _tmp_classified
                            UNION ALL
                            SELECT 'A02_EXTREME_DISTANCE',
                                   COUNT(*) FILTER (WHERE quarantine_reason IS NULL AND trip_distance_miles > {a02_thr})
                            FROM _tmp_classified
                            UNION ALL
                            SELECT 'A03_NON_POSITIVE_DISTANCE',
                                   COUNT(*) FILTER (WHERE quarantine_reason IS NULL AND trip_distance_miles <= 0)
                            FROM _tmp_classified
                            UNION ALL
                            SELECT 'F01_NON_POSITIVE_TOTAL',
                                   COUNT(*) FILTER (WHERE quarantine_reason IS NULL AND total_amount_usd <= 0)
                            FROM _tmp_classified
                            UNION ALL
                            SELECT 'F02_ZERO_PASSENGER',
                                   COUNT(*) FILTER (WHERE quarantine_reason IS NULL AND passenger_count = 0)
                            FROM _tmp_classified
                            UNION ALL
                            SELECT 'F03_MISSING_PASSENGER',
                                   COUNT(*) FILTER (WHERE quarantine_reason IS NULL AND passenger_count IS NULL)
                            FROM _tmp_classified
                        )
                        INSERT INTO etl.dq_audit_log (
                            batch_id, source_file, source_file_year, source_file_month,
                            rule_code, rule_group, severity_level, action,
                            affected_rows, total_rows_in_batch, affected_pct
                        )
                        SELECT
                            ?, ?, ?, ?,
                            r.rule_code, r.rule_group, r.severity_level, r.action,
                            bc.affected_rows, ?,
                            CASE WHEN ? > 0 THEN ROUND(100.0 * bc.affected_rows / ?, 4) ELSE 0.0 END
                        FROM batch_counts bc
                        JOIN etl.dq_rules r ON r.rule_code = bc.rule_code
                        WHERE r.is_enabled;
                        """,
                        [batch_id, src_file, yr, mo, rows_read, rows_read, rows_read],
                    )

                    con.execute("DROP TABLE IF EXISTS _tmp_classified;")

                    con.execute(
                        """
                        UPDATE etl.batch_run
                        SET status = 'SUCCESS', load_config = ?,
                            rows_read = ?,
                            rows_loaded_stage = ?,
                            rows_quarantined = ?,
                            total_amount_sum = ?,
                            completed_at = CURRENT_TIMESTAMP,
                            cet = CURRENT_TIMESTAMP
                        WHERE batch_id = ?
                        """,
                        [config, rows_read, rows_valid, rows_quar, float(stats[3]), batch_id],
                    )
                    # Metadata tracks the last committed file, not an all-source high-water mark.
                    con.execute("UPDATE etl.metadata SET lset=cet, cet=CURRENT_TIMESTAMP WHERE source_name=?", [src_name])
                    con.execute("COMMIT;")
                except Exception:
                    con.execute("ROLLBACK;")
                    raise

                processed += 1
                batch_stats_list.append(
                    {
                        "source_file": src_file,
                        "rows_read": rows_read,
                        "rows_valid": rows_valid,
                        "rows_quarantined": rows_quar,
                    }
                )
                print(
                    f"[load_stage_trips] {yr}-{mo:02d}: read={rows_read:,} | valid={rows_valid:,} | quarantine={rows_quar:,}"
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

        valid_cnt = con.execute("SELECT COUNT(*) FROM stage.yellow_tripdata").fetchone()[0]
        quar_cnt = con.execute("SELECT COUNT(*) FROM stage.quarantine_tripdata").fetchone()[0]
        audit_cnt = con.execute("SELECT COUNT(*) FROM etl.dq_audit_log").fetchone()[0]
        quar_breakdown = con.execute(
            "SELECT quarantine_reason, COUNT(*) FROM stage.quarantine_tripdata GROUP BY 1 ORDER BY 1"
        ).fetchall()
        conservation_bad = con.execute(
            """
            SELECT COUNT(*)
            FROM etl.batch_run
            WHERE stage_name = 'stage_trips'
              AND status = 'SUCCESS'
              AND rows_read <> (rows_loaded_stage + rows_quarantined)
            """
        ).fetchone()[0]

        return {
            "files_processed": processed,
            "files_skipped_incremental": skipped,
            "stage_valid_rows": valid_cnt,
            "stage_quarantine_rows": quar_cnt,
            "dq_audit_log_rows": audit_cnt,
            "conservation_violations": conservation_bad,
            "quarantine_breakdown": dict(quar_breakdown),
            "sample_row_limit": sample_limit,
        }
    finally:
        con.close()


@test
def test_output(output, *args) -> None:
    assert output is not None, "load_stage_trips returned None"
    assert output["stage_valid_rows"] > 0, "stage.yellow_tripdata is empty"
    assert output["conservation_violations"] == 0, (
        f"Row conservation failed on {output['conservation_violations']} batches!"
    )
    assert output["dq_audit_log_rows"] > 0, "etl.dq_audit_log is empty"
