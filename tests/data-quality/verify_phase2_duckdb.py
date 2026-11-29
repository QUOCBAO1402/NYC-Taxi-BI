"""Verify all Phase 2 DuckDB DDL, OLAP Cube models, 5 OLAP operations,
re-run idempotency, HasPolygonGeometry consistency, duplicate-zone separation,
and integrity/reconciliation test suites against real local sample data
(2024 + 2025 Parquet + Taxi Zone Lookup CSV + Taxi Zone Boundary DBF).
"""
from __future__ import annotations
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEPS = ROOT / "tmp" / "phase1" / "deps"
if DEPS.exists():
    sys.path.insert(0, str(DEPS))

import duckdb


def run_sql_file(con: duckdb.DuckDBPyConnection, rel_path: str) -> None:
    sql_text = (ROOT / rel_path).read_text(encoding="utf-8")
    con.execute(sql_text)


def read_boundary_location_ids_from_dbf(dbf_path: Path) -> list[int]:
    """Read unique LocationIDs directly from the real taxi_zones.dbf without external GIS libs."""
    raw = dbf_path.read_bytes()
    num_records = struct.unpack("<I", raw[4:8])[0]
    header_len = struct.unpack("<H", raw[8:10])[0]
    rec_len = struct.unpack("<H", raw[10:12])[0]
    fields = []
    pos = 32
    while raw[pos] != 0x0D:
        name = raw[pos : pos + 11].split(b"\x00", 1)[0].decode("ascii", errors="ignore")
        flen = raw[pos + 16]
        fields.append((name, flen))
        pos += 32
    ids: set[int] = set()
    for i in range(num_records):
        rec = raw[header_len + i * rec_len : header_len + (i + 1) * rec_len]
        if rec[:1] == b"*":
            continue
        offset = 1
        for name, flen in fields:
            val = rec[offset : offset + flen].decode("utf-8", errors="ignore").strip()
            offset += flen
            if name == "LocationID" and val:
                ids.add(int(float(val)))
    return sorted(ids)


def main() -> int:
    (ROOT / "tmp" / "duckdb_spill").mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(":memory:")

    # 1. Execute database & staging DDL
    for f in [
        "sql/database/01_create_database.sql",
        "sql/staging/01_stg_yellow_tripdata.sql",
        "sql/staging/02_stg_quarantine_tripdata.sql",
        "sql/staging/03_stg_taxi_zone_lookup.sql",
        "sql/staging/04_stg_batch_run.sql",
    ]:
        run_sql_file(con, f)

    # Load real Taxi Zones Lookup CSV (265 rows)
    lookup_csv = (ROOT / "data/Taxi Zones Lookup/taxi+_zone_lookup.csv").as_posix()
    con.execute(f"""
        INSERT INTO stage.taxi_zone_lookup (location_id, borough, zone, service_zone)
        SELECT LocationID, Borough, Zone, service_zone
        FROM read_csv_auto('{lookup_csv}', header=true);
    """)

    # Load real 263 LocationIDs from taxi_zones.dbf into stage.taxi_zone_boundary
    boundary_ids = read_boundary_location_ids_from_dbf(
        ROOT / "data/Taxi Zones Boundary/taxi_zones/taxi_zones.dbf"
    )
    assert len(boundary_ids) == 263, f"Expected 263 boundary IDs, got {len(boundary_ids)}"
    con.executemany(
        "INSERT INTO stage.taxi_zone_boundary (location_id, geometry_geojson) VALUES (?, ?)",
        [(lid, f'{{"type":"Polygon","location_id":{lid}}}') for lid in boundary_ids],
    )

    # 2. Execute 7 Dimension DDLs + Fact DDL + Indexes
    for f in [
        "sql/dds/dimensions/01_dim_date.sql",
        "sql/dds/dimensions/02_dim_time.sql",
        "sql/dds/dimensions/03_dim_location.sql",
        "sql/dds/dimensions/04_dim_vendor.sql",
        "sql/dds/dimensions/05_dim_payment_type.sql",
        "sql/dds/dimensions/06_dim_rate_code.sql",
        "sql/dds/dimensions/07_dim_passenger_group.sql",
        "sql/dds/facts/01_fact_taxi_trip.sql",
        "sql/indexes/01_create_indexes.sql",
    ]:
        run_sql_file(con, f)

    # Verify re-run idempotency: re-running Dim_Date & Dim_Location AFTER Fact exists must succeed!
    run_sql_file(con, "sql/dds/dimensions/01_dim_date.sql")
    run_sql_file(con, "sql/dds/dimensions/03_dim_location.sql")
    print("=== RE-RUN IDEMPOTENCY ===")
    print("  [PASS] Re-running Dim_Date and Dim_Location after Fact exists succeeded cleanly.")

    # Verify Dimension row counts & HasPolygonGeometry exact split (263 TRUE, 3 FALSE: -1, 264, 265)
    expected_dims = {
        "dds.Dim_Date": 763,
        "dds.Dim_Time": 1441,
        "dds.Dim_Location": 266,
        "dds.Dim_Vendor": 5,
        "dds.Dim_PaymentType": 8,
        "dds.Dim_RateCode": 8,
        "dds.Dim_PassengerGroup": 7,
    }
    print("\n=== DIMENSION ROW COUNTS & SPECIAL CHECKS ===")
    for tbl, exp in expected_dims.items():
        cnt = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        assert cnt == exp, f"{tbl}: expected {exp}, got {cnt}"
        print(f"  [PASS] {tbl}: {cnt} rows")

    geo_true, geo_false = con.execute(
        "SELECT COUNT(*) FILTER (WHERE HasPolygonGeometry), COUNT(*) FILTER (WHERE NOT HasPolygonGeometry) FROM dds.Dim_Location"
    ).fetchone()
    assert (geo_true, geo_false) == (263, 3), f"Expected (263, 3), got {(geo_true, geo_false)}"
    print(f"  [PASS] dds.Dim_Location HasPolygonGeometry: {geo_true} TRUE, {geo_false} FALSE (-1, 264, 265)")

    holidays_may = con.execute(
        "SELECT COUNT(*) FROM dds.Dim_Date WHERE Month = 5 AND IsHoliday"
    ).fetchone()[0]
    assert holidays_may == 2, f"Expected 2 Memorial Days in May 2024/2025, got {holidays_may}"
    print(f"  [PASS] dds.Dim_Date May floating holidays (Memorial Day 2024 & 2025): {holidays_may}")

    # 3. Load real sample from 2024-01 (19 cols), 2025-05 (20 cols), and 2025-12
    samples = [
        ("data/Yellow Taxi Trip Record Data/2024/yellow_tripdata_2024-01.parquet", 2024, 1, False),
        ("data/Yellow Taxi Trip Record Data/2025/yellow_tripdata_2025-05.parquet", 2025, 5, True),
        ("data/Yellow Taxi Trip Record Data/2025/yellow_tripdata_2025-12.parquet", 2025, 12, True),
    ]
    for rel, yr, mo, has_cbd in samples:
        p = (ROOT / rel).as_posix()
        cbd_expr = "cbd_congestion_fee" if has_cbd else "CAST(NULL AS DOUBLE)"
        con.execute(f"""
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
                '{rel}', repeat('a', 64), row_number() OVER (),
                {yr}, {mo},
                VendorID, tpep_pickup_datetime, tpep_dropoff_datetime, passenger_count,
                trip_distance, RatecodeID, store_and_fwd_flag,
                PULocationID, DOLocationID, payment_type,
                fare_amount, extra, mta_tax, tip_amount,
                tolls_amount, improvement_surcharge, total_amount,
                congestion_surcharge, Airport_fee, {cbd_expr},
                {str(has_cbd).upper()}, NULL
            FROM read_parquet('{p}')
            WHERE tpep_pickup_datetime >= TIMESTAMP '2024-01-01'
              AND tpep_pickup_datetime <  TIMESTAMP '2026-01-01'
              AND tpep_dropoff_datetime >= tpep_pickup_datetime
            LIMIT 20000;
        """)

    # 4. Transform Stage -> dds.Fact_Taxi_Trip
    con.execute("""
        WITH staged AS (
            SELECT
                s.*,
                epoch(s.dropoff_datetime - s.pickup_datetime) AS calc_duration_seconds,
                CASE
                    WHEN s.trip_distance_miles > 0
                     AND epoch(s.dropoff_datetime - s.pickup_datetime) > 0
                    THEN s.trip_distance_miles / (epoch(s.dropoff_datetime - s.pickup_datetime) / 3600.0)
                    ELSE NULL
                END AS calc_speed_mph,
                CASE
                    WHEN s.passenger_count IS NULL THEN 'missing'
                    WHEN s.passenger_count = 0 THEN 'zero_or_unspecified'
                    WHEN s.passenger_count = 1 THEN 'solo'
                    WHEN s.passenger_count BETWEEN 2 AND 4 THEN 'group_2_4'
                    WHEN s.passenger_count BETWEEN 5 AND 6 THEN 'group_5_plus'
                    ELSE 'out_of_range'
                END AS calc_passenger_group_code
            FROM stage.yellow_tripdata s
        )
        INSERT INTO dds.Fact_Taxi_Trip
        SELECT
            sha256(s.source_file || '/' || CAST(s.source_row_number AS VARCHAR)) AS TripKey,
            COALESCE(dp.DateKey, -1),
            COALESCE(dd.DateKey, -1),
            COALESCE(tp.TimeKey, -1),
            COALESCE(td.TimeKey, -1),
            COALESCE(lp.LocationKey, -1),
            COALESCE(ld.LocationKey, -1),
            COALESCE(v.VendorKey, -1),
            COALESCE(p.PaymentTypeKey, -1),
            COALESCE(r.RateCodeKey, -1),
            COALESCE(g.PassengerGroupKey, -1),
            s.passenger_count,
            s.trip_distance_miles,
            CASE
                WHEN s.trip_distance_miles IS NULL OR s.trip_distance_miles <= 0 THEN 'Invalid/Zero'
                WHEN s.trip_distance_miles < 1  THEN '< 1 mile'
                WHEN s.trip_distance_miles < 3  THEN '1-3 miles'
                WHEN s.trip_distance_miles < 5  THEN '3-5 miles'
                WHEN s.trip_distance_miles <= 10 THEN '5-10 miles'
                ELSE '> 10 miles'
            END,
            s.fare_amount_usd, s.extra_usd, s.mta_tax_usd, s.tip_amount_usd,
            s.tolls_amount_usd, s.improvement_surcharge_usd, s.congestion_surcharge_usd,
            s.airport_fee_usd, s.cbd_congestion_fee_usd, s.total_amount_usd,
            s.calc_duration_seconds, s.calc_duration_seconds / 60.0, s.calc_speed_mph,
            LEFT(TRIM(s.store_and_forward_flag), 1),
            COALESCE(s.source_has_cbd_column, FALSE),
            COALESCE(s.payment_type = 1 AND s.fare_amount_usd > 0 AND s.tip_amount_usd >= 0, FALSE),
            COALESCE(s.trip_distance_miles > 0 AND s.calc_duration_seconds > 0 AND s.calc_speed_mph <= 80.0, FALSE),
            COALESCE(s.total_amount_usd > 0 AND s.trip_distance_miles > 0 AND s.calc_duration_seconds > 0 AND s.calc_speed_mph <= 80.0, FALSE),
            s.quality_flags,
            s.source_file,
            s.source_row_number,
            CURRENT_TIMESTAMP
        FROM staged s
        LEFT JOIN dds.Dim_Date dp ON dp.DateKey = CAST(strftime(s.pickup_datetime, '%Y%m%d') AS INTEGER)
        LEFT JOIN dds.Dim_Date dd ON dd.DateKey = CAST(strftime(s.dropoff_datetime, '%Y%m%d') AS INTEGER)
        LEFT JOIN dds.Dim_Time tp ON tp.TimeKey = (EXTRACT(HOUR FROM s.pickup_datetime)::INTEGER * 100 + EXTRACT(MINUTE FROM s.pickup_datetime)::INTEGER)
        LEFT JOIN dds.Dim_Time td ON td.TimeKey = (EXTRACT(HOUR FROM s.dropoff_datetime)::INTEGER * 100 + EXTRACT(MINUTE FROM s.dropoff_datetime)::INTEGER)
        LEFT JOIN dds.Dim_Location lp ON lp.LocationID = s.pickup_location_id
        LEFT JOIN dds.Dim_Location ld ON ld.LocationID = s.dropoff_location_id
        LEFT JOIN dds.Dim_Vendor v    ON v.VendorID = s.vendor_id
        LEFT JOIN dds.Dim_PaymentType p ON p.PaymentTypeID = s.payment_type
        LEFT JOIN dds.Dim_RateCode r    ON r.RateCodeID = s.rate_code_id
        LEFT JOIN dds.Dim_PassengerGroup g ON g.GroupCode = s.calc_passenger_group_code
        ORDER BY 2, 6;
    """)

    # 5. Build OLAP Cubes & Agg tables
    run_sql_file(con, "olap/models/01_olap_cubes.sql")
    print("\n=== OLAP CUBE & AGG TABLE ROW COUNTS ===")
    for tbl in [
        "olap.cube_trip_revenue",
        "olap.cube_pickup_dropoff_time",
        "olap.cube_passenger_rate",
        "olap.agg_revenue_location_vendor_hourly",
        "olap.agg_revenue_daily_borough_vendor",
        "olap.agg_routes_monthly",
        "olap.agg_zone_spatial",
    ]:
        cnt = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        assert cnt > 0, f"{tbl} is empty!"
        print(f"  [PASS] {tbl}: {cnt} rows")

    # 6. Execute all OLAP demo queries (5 OLAP ops + DayOfWeek + BR-02 Hourly)
    olap_sql = (ROOT / "olap/queries/01_olap_operations_demo.sql").read_text(encoding="utf-8")
    no_comments = "\n".join(ln for ln in olap_sql.splitlines() if not ln.lstrip().startswith("--"))
    stmts = [s.strip() for s in no_comments.split(";") if s.strip()]
    print(f"\n=== OLAP OPERATIONS & BR-02 HOURLY ({len(stmts)} queries) ===")
    for idx, stmt in enumerate(stmts, 1):
        rows = con.execute(stmt).fetchall()
        print(f"  [PASS] OLAP Query #{idx}: returned {len(rows)} rows")

    # 7. Execute verify_dds_integrity.sql (16 checks)
    print("\n=== DDS INTEGRITY TEST SUITE ===")
    integrity_rows = con.execute(
        (ROOT / "tests/data-quality/verify_dds_integrity.sql").read_text(encoding="utf-8")
    ).fetchall()
    for tid, name, viol, status in integrity_rows:
        print(f"  [{status}] {tid}: {name} (violations={viol})")
        assert status == "PASS", f"Integrity test {tid} failed!"

    # 8. Execute reconcile_staging_to_dds.sql (8 checks)
    print("\n=== STAGING <-> DDS <-> OLAP RECONCILIATION ===")
    reconcile_rows = con.execute(
        (ROOT / "tests/reconciliation/reconcile_staging_to_dds.sql").read_text(encoding="utf-8")
    ).fetchall()
    for cid, metric, lval, rval, delta, tol, status in reconcile_rows:
        print(f"  [{status}] {cid}: {metric} | left={lval} right={rval} delta={delta}")
        assert status == "PASS", f"Reconciliation {cid} failed!"

    con.close()
    print("\nALL PHASE 2 DUCKDB DDL, OLAP CUBE & TEST SUITE CHECKS PASSED 100%!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
