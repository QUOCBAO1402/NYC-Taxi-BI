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

        def threshold(code: str, default: float) -> float:
            value = dq_rules.get(code, {}).get("threshold_value")
            return default if value is None else value

        a01_thr = threshold("A01_SPEED_OVER_80_MPH", 80.0)
        # rule_code -> (label stored in quarantine_reason / quality_flags, SQL condition).
        # etl.dq_rules decides whether the rule runs, its threshold and its branch (REJECT / SUSPECT).
        conditions = {
            "R01_OUTSIDE_SCOPE": (
                "pickup_outside_2024_2025_scope",
                f"(pickup_datetime IS NULL OR pickup_datetime < TIMESTAMP {sql_quote_str(scope_start)} "
                f"OR pickup_datetime >= TIMESTAMP {sql_quote_str(scope_end)})",
            ),
            "R02_DROPOFF_BEFORE_PICKUP": (
                "dropoff_before_pickup",
                "(dropoff_datetime IS NULL OR dropoff_datetime < pickup_datetime)",
            ),
            "R03_EXACT_DUPLICATE": ("exact_duplicate_surplus", "dup_rn > 1"),
            "A01_SPEED_OVER_80_MPH": (f"speed_over_{a01_thr:g}_mph", f"calc_speed_mph > {a01_thr}"),
            "A02_EXTREME_DISTANCE": (
                "extreme_distance", f"trip_distance_miles > {threshold('A02_EXTREME_DISTANCE', 100.0)}"
            ),
            "A03_NON_POSITIVE_DISTANCE": ("non_positive_distance", "trip_distance_miles <= 0"),
            "F01_NON_POSITIVE_TOTAL": ("non_positive_total", "total_amount_usd <= 0"),
            "F02_ZERO_PASSENGER": ("zero_passenger", "passenger_count = 0"),
            "F03_MISSING_PASSENGER": ("missing_passenger", "passenger_count IS NULL"),
            "F04_EXTREME_TOTAL": ("extreme_total", f"total_amount_usd > {threshold('F04_EXTREME_TOTAL', 10000.0)}"),
        }
        unknown = sorted(code for code, r in dq_rules.items() if r["is_enabled"] and code not in conditions)
        if unknown:
            raise ValueError(f"etl.dq_rules has enabled rules without an implementation: {unknown}")
        active = {code: conditions[code] for code in conditions if dq_rules.get(code, {}).get("is_enabled")}
        rejects = {code: v for code, v in active.items() if dq_rules[code]["action"] == "REJECT"}
        suspects = {code: v for code, v in active.items() if code not in rejects}

        quarantine_case_sql = (
            "CASE " + " ".join(f"WHEN {cond} THEN '{label}'" for label, cond in rejects.values()) + " ELSE NULL END"
            if rejects
            else "CAST(NULL AS VARCHAR)"
        )
        flags_sql = (
            "NULLIF(CONCAT_WS('|', "
            + ", ".join(f"CASE WHEN {cond} THEN '{label}' END" for label, cond in suspects.values())
            + "), '')"
            if suspects
            else "CAST(NULL AS VARCHAR)"
        )
        audit_counts_sql = " UNION ALL ".join(
            [f"SELECT '{code}' AS rule_code, COUNT(*) FILTER (WHERE quarantine_reason = '{label}') AS affected_rows FROM _tmp_classified"
             for code, (label, _) in rejects.items()]
            + [f"SELECT '{code}' AS rule_code, COUNT(*) FILTER (WHERE quarantine_reason IS NULL AND {cond}) AS affected_rows FROM _tmp_classified"
               for code, (_, cond) in suspects.items()]
        ) or "SELECT NULL AS rule_code, 0 AS affected_rows WHERE FALSE"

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
                        WITH batch_counts AS ({audit_counts_sql})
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
