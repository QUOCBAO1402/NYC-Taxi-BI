"""Phase 3 Milestone 2: Execute all 9 OLAP Operations queries + full 13-Requirement
Quantitative Analytics (8 Basic + 5 Advanced) on the real 89,888,448-row
data/duckdb/warehouse.duckdb (read_only=True).

Outputs:
  - docs/reports/phase-03-final/evidence/olap_operations_results.json
  - docs/reports/phase-03-final/evidence/olap_csv/q01..q09_*.csv
  - docs/reports/phase-03-final/evidence/phase3_analytics_13_requirements.json
  - docs/reports/phase-03-final/evidence/PHASE3_ANALYTICS_INSIGHTS.md
"""
from __future__ import annotations

import csv
import json
import time
from pathlib import Path
from typing import Any

import duckdb

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "duckdb" / "warehouse.duckdb"
EV_DIR = ROOT / "docs" / "reports" / "phase-03-final" / "evidence"
OLAP_CSV_DIR = EV_DIR / "olap_csv"


def fetch_dicts(con: duckdb.DuckDBPyConnection, sql: str) -> tuple[list[str], list[dict[str, Any]], float]:
    t0 = time.perf_counter()
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    ms = round((time.perf_counter() - t0) * 1000.0, 2)
    dicts = [dict(zip(cols, r)) for r in rows]
    return cols, dicts, ms


def write_csv(path: Path, cols: list[str], dicts: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(dicts)


def run_olap_demo_queries(con: duckdb.DuckDBPyConnection) -> list[dict[str, Any]]:
    olap_sql = (ROOT / "olap/queries/01_olap_operations_demo.sql").read_text(encoding="utf-8")
    no_comments = "\n".join(ln for ln in olap_sql.splitlines() if not ln.lstrip().startswith("--"))
    stmts = [s.strip() for s in no_comments.split(";") if s.strip()]

    labels = [
        ("q01_rollup_quarter", "1a. ROLL-UP: Tháng -> Quý"),
        ("q02_rollup_year", "1b. ROLL-UP: Quý -> Năm"),
        ("q03_drilldown_may2025_daily", "2a. DRILL-DOWN: Tháng 05/2025 -> Từng Ngày"),
        ("q04_drilldown_dow_timeofday", "2b. DRILL-DOWN: Thứ trong tuần x Khung giờ (BR-04)"),
        ("q05_slice_manhattan_monthly", "3. SLICE: Cố định Quận Manhattan theo 24 tháng"),
        ("q06_dice_4dim_2025", "4a. DICE: 4 chiều (2025, Manhattan/Queens, CMT/VTS, Credit/Cash)"),
        ("q07_dice_br02_hourly_8am", "4b. DICE / BR-02: Doanh thu Manhattan x Vendor lúc 08h sáng (2025)"),
        ("q08_pivot_duckdb_borough_month", "5a. PIVOT (DuckDB native): Borough x 12 Tháng (2025)"),
        ("q09_pivot_casewhen_borough_quarter", "5b. PIVOT (SQL CASE WHEN): Borough x 4 Quý (2025)"),
    ]
    assert len(stmts) == len(labels), f"Expected {len(labels)} OLAP statements, found {len(stmts)}"

    results = []
    for (slug, title), stmt in zip(labels, stmts):
        cols, dicts, ms = fetch_dicts(con, stmt)
        csv_path = OLAP_CSV_DIR / f"{slug}.csv"
        write_csv(csv_path, cols, dicts)
        results.append(
            {
                "id": slug,
                "title": title,
                "elapsed_ms": ms,
                "row_count": len(dicts),
                "columns": cols,
                "csv_file": csv_path.relative_to(ROOT).as_posix(),
                "sample_rows": dicts[:15],
            }
        )
        print(f"  [OLAP] {title:65s} | rows={len(dicts):4d} | {ms:6.2f} ms")
    return results


def run_13_requirements_analytics(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    out: dict[str, Any] = {}

    # --- BR-01: Trips & Passengers by Year -> Month (+ Missing Rate) ---
    _, out["br01_yearly"], _ = fetch_dicts(
        con,
        """
        SELECT
            year,
            trip_count,
            recorded_passengers,
            missing_passenger_trips,
            ROUND(100.0 * missing_passenger_trips / NULLIF(trip_count, 0), 2) AS missing_passenger_pct,
            ROUND(recorded_passengers * 1.0 / NULLIF(passenger_valid_trips, 0), 3) AS avg_passengers_recorded,
            ROUND(total_amount_sum, 2) AS net_revenue_usd,
            ROUND(gross_total_amount_sum, 2) AS gross_revenue_usd,
            ROUND(total_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 2) AS avg_rev_per_trip
        FROM olap.cube_trip_revenue
        WHERE date_level = 'Year'
          AND location_level = 'All'
          AND vendor_abbr = 'ALL'
          AND payment_type_name = 'ALL'
        ORDER BY year
        """,
    )

    _, out["br01_monthly"], _ = fetch_dicts(
        con,
        """
        SELECT
            year,
            month,
            trip_count,
            recorded_passengers,
            missing_passenger_trips,
            ROUND(100.0 * missing_passenger_trips / NULLIF(trip_count, 0), 2) AS missing_passenger_pct,
            ROUND(total_amount_sum, 2) AS net_revenue_usd,
            ROUND(gross_total_amount_sum, 2) AS gross_revenue_usd,
            ROUND(total_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 2) AS avg_rev_per_trip
        FROM olap.cube_trip_revenue
        WHERE date_level = 'Month'
          AND location_level = 'All'
          AND vendor_abbr = 'ALL'
          AND payment_type_name = 'ALL'
        ORDER BY year, month
        """,
    )

    # --- BR-02: Revenue by Borough & by Vendor ---
    _, out["br02_by_borough_year"], _ = fetch_dicts(
        con,
        """
        SELECT
            year,
            pickup_borough,
            trip_count,
            ROUND(total_amount_sum, 2) AS net_revenue_usd,
            ROUND(gross_total_amount_sum, 2) AS gross_revenue_usd,
            ROUND(total_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 2) AS avg_rev_per_trip
        FROM olap.cube_trip_revenue
        WHERE date_level = 'Year'
          AND location_level = 'Borough'
          AND vendor_abbr = 'ALL'
          AND payment_type_name = 'ALL'
        ORDER BY year, net_revenue_usd DESC
        """,
    )

    _, out["br02_by_vendor_year"], _ = fetch_dicts(
        con,
        """
        SELECT
            year,
            vendor_abbr,
            trip_count,
            ROUND(100.0 * trip_count / SUM(trip_count) OVER (PARTITION BY year), 2) AS trip_share_pct,
            ROUND(total_amount_sum, 2) AS net_revenue_usd,
            ROUND(100.0 * total_amount_sum / SUM(total_amount_sum) OVER (PARTITION BY year), 2) AS rev_share_pct,
            ROUND(total_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 2) AS avg_rev_per_trip
        FROM olap.cube_trip_revenue
        WHERE date_level = 'Year'
          AND location_level = 'All'
          AND vendor_abbr <> 'ALL'
          AND payment_type_name = 'ALL'
        ORDER BY year, net_revenue_usd DESC
        """,
    )

    _, out["br02_top10_zones_overall"], _ = fetch_dicts(
        con,
        """
        SELECT
            pickup_location_id,
            pickup_borough,
            pickup_zone,
            trip_count,
            ROUND(total_amount_sum, 2) AS net_revenue_usd,
            ROUND(total_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 2) AS avg_rev_per_trip
        FROM olap.cube_trip_revenue
        WHERE date_level = 'All'
          AND location_level = 'Zone'
          AND vendor_abbr = 'ALL'
          AND payment_type_name = 'ALL'
        ORDER BY net_revenue_usd DESC
        LIMIT 10
        """,
    )

    # --- BR-03: Trips by Payment Type (Yearly & by Borough) ---
    _, out["br03_payment_yearly"], _ = fetch_dicts(
        con,
        """
        SELECT
            year,
            payment_type_name,
            trip_count,
            ROUND(100.0 * trip_count / SUM(trip_count) OVER (PARTITION BY year), 2) AS trip_share_pct,
            ROUND(total_amount_sum, 2) AS net_revenue_usd
        FROM olap.cube_trip_revenue
        WHERE date_level = 'Year'
          AND location_level = 'All'
          AND vendor_abbr = 'ALL'
          AND payment_type_name <> 'ALL'
        ORDER BY year, trip_count DESC
        """,
    )

    # --- BR-04: Pickup & Dropoff by TimeOfDay and DayOfWeek (2024-2025) ---
    _, out["br04_by_timeofday"], _ = fetch_dicts(
        con,
        """
        SELECT
            event_role,
            time_of_day,
            SUM(event_count) AS total_events,
            ROUND(100.0 * SUM(event_count) / SUM(SUM(event_count)) OVER (PARTITION BY event_role), 2) AS share_pct
        FROM olap.cube_pickup_dropoff_time
        WHERE date_level = 'Year'
          AND year IN (2024, 2025)
          AND time_of_day <> 'ALL'
          AND day_of_week_iso IS NULL
          AND hour IS NULL
          AND day_type <> 'ALL'
        GROUP BY event_role, time_of_day
        ORDER BY event_role, total_events DESC
        """,
    )

    _, out["br04_by_dayofweek"], _ = fetch_dicts(
        con,
        """
        SELECT
            event_role,
            day_of_week_iso,
            day_name,
            SUM(event_count) AS total_events
        FROM olap.cube_pickup_dropoff_time
        WHERE date_level = 'Year'
          AND year IN (2024, 2025)
          AND day_of_week_iso IS NOT NULL
          AND time_of_day = 'ALL'
          AND hour IS NULL
          AND day_type = 'ALL'
        GROUP BY event_role, day_of_week_iso, day_name
        ORDER BY event_role, day_of_week_iso
        """,
    )

    # --- BR-05: Passenger Group, RateCode, Trip Distance Bucket ---
    _, out["br05_passenger_group"], _ = fetch_dicts(
        con,
        """
        SELECT
            passenger_group_name,
            trip_count,
            ROUND(100.0 * trip_count / SUM(trip_count) OVER (), 2) AS share_pct,
            ROUND(trip_distance_sum / NULLIF(distance_valid_trips, 0), 2) AS avg_distance_miles,
            ROUND(total_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 2) AS avg_rev_per_trip
        FROM olap.cube_passenger_rate
        WHERE date_level = 'All'
          AND passenger_group_name <> 'ALL'
          AND rate_code_name = 'ALL'
          AND trip_distance_bucket = 'ALL'
        ORDER BY trip_count DESC
        """,
    )

    _, out["br05_distance_bucket"], _ = fetch_dicts(
        con,
        """
        SELECT
            trip_distance_bucket,
            trip_count,
            ROUND(100.0 * trip_count / SUM(trip_count) OVER (), 2) AS share_pct,
            ROUND(total_amount_sum, 2) AS net_revenue_usd,
            ROUND(total_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 2) AS avg_rev_per_trip
        FROM olap.cube_passenger_rate
        WHERE date_level = 'All'
          AND passenger_group_name = 'ALL'
          AND rate_code_name = 'ALL'
          AND trip_distance_bucket <> 'ALL'
        ORDER BY trip_count DESC
        """,
    )

    # --- BR-06 (6, 7, 8): Top 15 Popular Routes (DENSE_RANK) ---
    _, out["br06_top15_routes"], _ = fetch_dicts(
        con,
        """
        WITH agg AS (
            SELECT
                pickup_location_id, pickup_borough, pickup_zone,
                dropoff_location_id, dropoff_borough, dropoff_zone,
                SUM(route_trip_count) AS total_trips,
                SUM(route_total_revenue) AS total_revenue,
                SUM(total_amount_nonnull_trips) AS nonnull_trips
            FROM olap.agg_routes_monthly
            GROUP BY 1, 2, 3, 4, 5, 6
        )
        SELECT
            DENSE_RANK() OVER (ORDER BY total_trips DESC) AS route_rank,
            pickup_zone || ' (' || pickup_borough || ') -> ' || dropoff_zone || ' (' || dropoff_borough || ')' AS route_label,
            total_trips,
            ROUND(total_revenue, 2) AS total_revenue_usd,
            ROUND(total_revenue / NULLIF(nonnull_trips, 0), 2) AS avg_rev_per_trip
        FROM agg
        ORDER BY route_rank
        LIMIT 15
        """,
    )

    # --- AR-01: Avg Tip % (Credit Card eligible) & Avg Speed (<=80 mph) & Clean Distance by RateCode ---
    _, out["ar01_tip_speed_by_ratecode"], _ = fetch_dicts(
        con,
        """
        WITH clean_dist AS (
            SELECT
                r.RateCodeName AS rate_code_name,
                ROUND(AVG(f.trip_distance_miles) FILTER (WHERE f.is_speed_eligible), 2) AS avg_distance_clean_miles
            FROM dds.Fact_Taxi_Trip f
            JOIN dds.Dim_RateCode r ON f.RateCodeKey = r.RateCodeKey
            GROUP BY r.RateCodeName
        )
        SELECT
            c.rate_code_name,
            c.trip_count,
            c.tip_eligible_trips,
            ROUND(c.tip_pct_sum / NULLIF(c.tip_eligible_trips, 0), 2) AS avg_tip_pct,
            c.speed_eligible_trips,
            ROUND(c.speed_mph_sum / NULLIF(c.speed_eligible_trips, 0), 2) AS avg_speed_mph,
            cd.avg_distance_clean_miles AS avg_distance_miles,
            ROUND(c.total_amount_sum / NULLIF(c.total_amount_nonnull_trips, 0), 2) AS avg_rev_per_trip
        FROM olap.cube_passenger_rate c
        LEFT JOIN clean_dist cd ON cd.rate_code_name = c.rate_code_name
        WHERE c.date_level = 'All'
          AND c.passenger_group_name = 'ALL'
          AND c.rate_code_name <> 'ALL'
          AND c.trip_distance_bucket = 'ALL'
        ORDER BY c.trip_count DESC
        """,
    )

    # --- AR-02: May vs June Revenue Decomposition (2024 & 2025) ---
    _, out["ar02_may_vs_june"], _ = fetch_dicts(
        con,
        """
        WITH m AS (
            SELECT
                c.year,
                c.month,
                c.trip_count AS q,
                c.total_amount_sum AS rev,
                c.total_amount_sum / NULLIF(c.total_amount_nonnull_trips, 0) AS rpt,
                c.fare_amount_sum / NULLIF(c.fare_amount_nonnull_trips, 0) AS avg_fare,
                c.tip_amount_sum / NULLIF(c.total_amount_nonnull_trips, 0) AS avg_tip,
                c.cbd_congestion_fee_sum / NULLIF(c.total_amount_nonnull_trips, 0) AS avg_cbd,
                (SELECT COUNT(*) FROM dds.Dim_Date d WHERE d.Year = c.year AND d.Month = c.month) AS cal_days,
                (SELECT COUNT(*) FROM dds.Dim_Date d WHERE d.Year = c.year AND d.Month = c.month AND d.IsWeekend) AS weekend_days,
                (SELECT COUNT(*) FROM dds.Dim_Date d WHERE d.Year = c.year AND d.Month = c.month AND d.IsHoliday) AS holidays
            FROM olap.cube_trip_revenue c
            WHERE c.date_level = 'Month'
              AND c.location_level = 'All'
              AND c.vendor_abbr = 'ALL'
              AND c.payment_type_name = 'ALL'
              AND c.month IN (5, 6)
        )
        SELECT
            m5.year,
            m5.q AS may_trips,
            m6.q AS june_trips,
            m6.q - m5.q AS delta_trips,
            ROUND(100.0 * (m6.q - m5.q) / m5.q, 2) AS delta_trips_pct,
            ROUND(m5.rev, 2) AS may_revenue_usd,
            ROUND(m6.rev, 2) AS june_revenue_usd,
            ROUND(m6.rev - m5.rev, 2) AS delta_revenue_usd,
            ROUND(100.0 * (m6.rev - m5.rev) / m5.rev, 2) AS delta_revenue_pct,
            ROUND(m5.rpt, 4) AS may_rpt,
            ROUND(m6.rpt, 4) AS june_rpt,
            ROUND(m6.rpt - m5.rpt, 4) AS delta_rpt,
            -- Exact 3-term Revenue Decomposition: ΔR = Volume + Price + Interaction
            ROUND((m6.q - m5.q) * m5.rpt, 2) AS volume_effect_usd,
            ROUND(m5.q * (m6.rpt - m5.rpt), 2) AS price_effect_usd,
            ROUND((m6.q - m5.q) * (m6.rpt - m5.rpt), 2) AS interaction_effect_usd,
            -- Daily normalized comparison (31 days May vs 30 days June)
            m5.cal_days AS may_days,
            m6.cal_days AS june_days,
            m5.weekend_days AS may_weekends,
            m6.weekend_days AS june_weekends,
            ROUND(m5.rev / m5.cal_days, 2) AS may_rev_per_day,
            ROUND(m6.rev / m6.cal_days, 2) AS june_rev_per_day,
            ROUND(100.0 * ((m6.rev / m6.cal_days) - (m5.rev / m5.cal_days)) / (m5.rev / m5.cal_days), 2) AS rev_per_day_pct_change
        FROM m m5
        JOIN m m6 ON m5.year = m6.year AND m5.month = 5 AND m6.month = 6
        ORDER BY m5.year
        """,
    )

    # --- AR-03: Revenue-per-Trip (RPT) Component Breakdown (2024 vs 2025 & High-RPT vs Low-RPT months) ---
    _, out["ar03_rpt_components_yearly"], _ = fetch_dicts(
        con,
        """
        SELECT
            year,
            trip_count,
            ROUND(total_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 4)            AS rpt_total,
            ROUND(fare_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 4)             AS rpt_fare,
            ROUND(tip_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 4)              AS rpt_tip,
            ROUND(tolls_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 4)            AS rpt_tolls,
            ROUND(extra_sum / NULLIF(total_amount_nonnull_trips, 0), 4)                   AS rpt_extra,
            ROUND(mta_tax_sum / NULLIF(total_amount_nonnull_trips, 0), 4)                 AS rpt_mta_tax,
            ROUND(improvement_surcharge_sum / NULLIF(total_amount_nonnull_trips, 0), 4)   AS rpt_improvement,
            ROUND(congestion_surcharge_sum / NULLIF(total_amount_nonnull_trips, 0), 4)    AS rpt_congestion,
            ROUND(airport_fee_sum / NULLIF(total_amount_nonnull_trips, 0), 4)             AS rpt_airport_fee,
            ROUND(COALESCE(cbd_congestion_fee_sum, 0) / NULLIF(total_amount_nonnull_trips, 0), 4) AS rpt_cbd_fee,
            ROUND(trip_distance_sum / NULLIF(distance_valid_trips, 0), 3)                 AS avg_distance_miles,
            ROUND(duration_minutes_sum / NULLIF(duration_valid_trips, 0), 2)              AS avg_duration_min
        FROM olap.cube_trip_revenue
        WHERE date_level = 'Year'
          AND location_level = 'All'
          AND vendor_abbr = 'ALL'
          AND payment_type_name = 'ALL'
        ORDER BY year
        """,
    )

    _, out["ar03_rpt_components_monthly"], _ = fetch_dicts(
        con,
        """
        SELECT
            year, month, trip_count,
            ROUND(total_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 3) AS rpt_total,
            ROUND(fare_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 3) AS rpt_fare,
            ROUND(tip_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 3) AS rpt_tip,
            ROUND(tolls_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 3) AS rpt_tolls,
            ROUND(extra_sum / NULLIF(total_amount_nonnull_trips, 0), 3) AS rpt_extra,
            ROUND(congestion_surcharge_sum / NULLIF(total_amount_nonnull_trips, 0), 3) AS rpt_congestion,
            ROUND(airport_fee_sum / NULLIF(total_amount_nonnull_trips, 0), 3) AS rpt_airport_fee,
            ROUND(COALESCE(cbd_congestion_fee_sum, 0) / NULLIF(total_amount_nonnull_trips, 0), 3) AS rpt_cbd_fee
        FROM olap.cube_trip_revenue
        WHERE date_level = 'Month'
          AND location_level = 'All'
          AND vendor_abbr = 'ALL'
          AND payment_type_name = 'ALL'
        ORDER BY year, month
        """,
    )

    # --- AR-04: MoM & YoY Comparison (24 Months, NULL for out-of-range periods) ---
    _, out["ar04_mom_yoy"], _ = fetch_dicts(
        con,
        """
        WITH m AS (
            SELECT
                year, month,
                trip_count,
                ROUND(total_amount_sum, 2) AS net_revenue_usd,
                ROUND(total_amount_sum / NULLIF(total_amount_nonnull_trips, 0), 2) AS rpt
            FROM olap.cube_trip_revenue
            WHERE date_level = 'Month'
              AND location_level = 'All'
              AND vendor_abbr = 'ALL'
              AND payment_type_name = 'ALL'
        ),
        calc AS (
            SELECT
                year, month, trip_count, net_revenue_usd, rpt,
                LAG(trip_count, 1) OVER (ORDER BY year, month) AS prev_m_trips,
                LAG(net_revenue_usd, 1) OVER (ORDER BY year, month) AS prev_m_rev,
                LAG(trip_count, 12) OVER (ORDER BY year, month) AS prev_y_trips,
                LAG(net_revenue_usd, 12) OVER (ORDER BY year, month) AS prev_y_rev
            FROM m
        )
        SELECT
            year, month, trip_count, net_revenue_usd, rpt,
            CASE WHEN prev_m_trips IS NULL THEN NULL ELSE ROUND(100.0 * (trip_count - prev_m_trips) / prev_m_trips, 2) END AS trips_mom_pct,
            CASE WHEN prev_m_rev   IS NULL THEN NULL ELSE ROUND(100.0 * (net_revenue_usd - prev_m_rev) / prev_m_rev, 2) END AS rev_mom_pct,
            CASE WHEN prev_y_trips IS NULL THEN NULL ELSE ROUND(100.0 * (trip_count - prev_y_trips) / prev_y_trips, 2) END AS trips_yoy_pct,
            CASE WHEN prev_y_rev   IS NULL THEN NULL ELSE ROUND(100.0 * (net_revenue_usd - prev_y_rev) / prev_y_rev, 2) END AS rev_yoy_pct
        FROM calc
        ORDER BY year, month
        """,
    )

    # --- AR-05a: Spatial GIS Summary (263 polygons vs 264/265 missing polygon) ---
    _, out["ar05a_spatial_coverage"], _ = fetch_dicts(
        con,
        """
        SELECT
            HasPolygonGeometry,
            COUNT(DISTINCT LocationID) AS unique_zones,
            SUM(pickup_count) AS total_pickups,
            SUM(dropoff_count) AS total_dropoffs,
            ROUND(SUM(pickup_revenue), 2) AS total_pickup_revenue_usd
        FROM olap.agg_zone_spatial
        WHERE year IN (2024, 2025)
        GROUP BY HasPolygonGeometry
        ORDER BY HasPolygonGeometry DESC
        """,
    )

    # --- AR-05b: 24-Hour Trend (Weekday vs Weekend) ---
    _, out["ar05b_hourly_weekday_vs_weekend"], _ = fetch_dicts(
        con,
        """
        SELECT
            hour,
            SUM(event_count) FILTER (WHERE event_role = 'Pickup'  AND day_type = 'Weekday') AS pickup_weekday,
            SUM(event_count) FILTER (WHERE event_role = 'Pickup'  AND day_type = 'Weekend') AS pickup_weekend,
            SUM(event_count) FILTER (WHERE event_role = 'Dropoff' AND day_type = 'Weekday') AS dropoff_weekday,
            SUM(event_count) FILTER (WHERE event_role = 'Dropoff' AND day_type = 'Weekend') AS dropoff_weekend
        FROM olap.cube_pickup_dropoff_time
        WHERE date_level = 'Year'
          AND year IN (2024, 2025)
          AND hour IS NOT NULL
          AND time_of_day = 'ALL'
          AND day_of_week_iso IS NULL
          AND day_type IN ('Weekday', 'Weekend')
        GROUP BY hour
        ORDER BY hour
        """,
    )

    return out


def build_markdown_summary(olap_res: list[dict[str, Any]], a: dict[str, Any]) -> str:
    y24 = a["br01_yearly"][0]
    y25 = a["br01_yearly"][1]
    may24, may25 = a["ar02_may_vs_june"][0], a["ar02_may_vs_june"][1]
    r24, r25 = a["ar03_rpt_components_yearly"][0], a["ar03_rpt_components_yearly"][1]

    lines = [
        "# Kết quả Thực thi OLAP & Phân tích Định lượng 13 Yêu cầu (89.888.448 Chuyến 2024–2025)",
        "",
        "Tài liệu được sinh tự động trực tiếp từ `data/duckdb/warehouse.duckdb` (`read_only=True`) nhằm đối chiếu số liệu với Power BI Dashboard và đưa vào Báo cáo Giai đoạn 3.",
        "",
        "## 1. Kết quả Thực thi 9 Truy vấn OLAP (5 Phép toán OLAP + BR-02 theo Giờ)",
        "",
        "| Truy vấn | Số dòng trả về | Thời gian (ms) | Tệp CSV minh chứng |",
        "|---|---:|---:|---|",
    ]
    for r in olap_res:
        lines.append(f"| {r['title']} | {r['row_count']:,} | {r['elapsed_ms']:.2f} | `{r['csv_file']}` |")

    lines += [
        "",
        "## 2. Tổng quan Năm 2024 vs 2025 (BR-01 & AR-04)",
        "",
        f"- **Năm 2024:** `{y24['trip_count']:,}` chuyến | Hành khách ghi nhận: `{y24['recorded_passengers']:,}` | Thiếu hành khách: `{y24['missing_passenger_pct']}%` | Doanh thu Net: `${y24['net_revenue_usd']:,.2f}` | RPT: `${y24['avg_rev_per_trip']:.2f}`",
        f"- **Năm 2025:** `{y25['trip_count']:,}` chuyến | Hành khách ghi nhận: `{y25['recorded_passengers']:,}` | Thiếu hành khách: `{y25['missing_passenger_pct']}%` | Doanh thu Net: `${y25['net_revenue_usd']:,.2f}` | RPT: `${y25['avg_rev_per_trip']:.2f}`",
        f"- **Tăng trưởng YoY (2025 vs 2024):** Số chuyến `{100.0*(y25['trip_count']-y24['trip_count'])/y24['trip_count']:+.2f}%` | Doanh thu Net `{100.0*(y25['net_revenue_usd']-y24['net_revenue_usd'])/y24['net_revenue_usd']:+.2f}%`",
        "",
        "## 3. Phân tích Chuyên sâu Tháng 5 vs Tháng 6 (AR-02)",
        "",
        "| Năm | Chuyến T5 | Chuyến T6 | Chênh chuyến | Doanh thu T5 ($) | Doanh thu T6 ($) | Δ Doanh thu ($) | Hiệu ứng Sản lượng ($) | Hiệu ứng Giá/Chuyến ($) | Tương tác ($) | DT/ngày T5→T6 |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in (may24, may25):
        lines.append(
            f"| {m['year']} | {m['may_trips']:,} | {m['june_trips']:,} | {m['delta_trips_pct']:+.2f}% | "
            f"{m['may_revenue_usd']:,.2f} | {m['june_revenue_usd']:,.2f} | {m['delta_revenue_usd']:+,.2f} ({m['delta_revenue_pct']:+.2f}%) | "
            f"{m['volume_effect_usd']:+,.2f} | {m['price_effect_usd']:+,.2f} | {m['interaction_effect_usd']:+,.2f} | "
            f"{m['rev_per_day_pct_change']:+.2f}% |"
        )

    lines += [
        "",
        "## 4. Phân rã Động lực Doanh thu/Chuyến (RPT) 2024 vs 2025 (AR-03)",
        "",
        "| Thành phần tiền (USD/chuyến) | Năm 2024 | Năm 2025 | Chênh lệch (2025 − 2024) |",
        "|---|---:|---:|---:|",
    ]
    comp_labels = [
        ("rpt_total", "**Tổng doanh thu/chuyến (RPT)**"),
        ("rpt_fare", "Tiền cước gốc (`fare_amount`)"),
        ("rpt_tip", "Tiền tip (`tip_amount`)"),
        ("rpt_cbd_fee", "**Phí tắc nghẽn trung tâm mới (`cbd_congestion_fee`)**"),
        ("rpt_congestion", "Phụ phí tắc nghẽn NYS (`congestion_surcharge`)"),
        ("rpt_extra", "Phụ phí giờ cao điểm/đêm (`extra`)"),
        ("rpt_tolls", "Phí cầu đường (`tolls_amount`)"),
        ("rpt_airport_fee", "Phí sân bay (`airport_fee`)"),
        ("rpt_improvement", "Phụ phí cải thiện (`improvement_surcharge`)"),
        ("rpt_mta_tax", "Thuế MTA (`mta_tax`)"),
    ]
    for key, label in comp_labels:
        v24, v25 = float(r24[key]), float(r25[key])
        lines.append(f"| {label} | {v24:.4f} | {v25:.4f} | {v25 - v24:+.4f} |")

    lines += [
        "",
        "## 5. So sánh % Tip (Thẻ) & Tốc độ Trung bình theo RateCode (AR-01)",
        "",
        "| Biểu giá cước (RateCode) | Tổng chuyến | Chuyến đủ ĐK Tip | % Tip TB (Thẻ) | Chuyến đủ ĐK Tốc độ | Tốc độ TB (mph) | Cự ly TB (mile) | RPT ($) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in a["ar01_tip_speed_by_ratecode"]:
        tip_str = f"{r['avg_tip_pct']:.2f}%" if r["avg_tip_pct"] is not None else "N/A"
        spd_str = f"{r['avg_speed_mph']:.2f}" if r["avg_speed_mph"] is not None else "N/A"
        lines.append(
            f"| {r['rate_code_name']} | {r['trip_count']:,} | {r['tip_eligible_trips']:,} | {tip_str} | "
            f"{r['speed_eligible_trips']:,} | {spd_str} | {r['avg_distance_miles'] or 0:.2f} | {r['avg_rev_per_trip'] or 0:.2f} |"
        )

    lines += [
        "",
        "## 6. Top 10 Tuyến đường Phổ biến nhất 2024–2025 (BR-06 / Basic 7)",
        "",
        "| Hạng | Tuyến đường (Pickup -> Dropoff) | Số chuyến | Tổng Doanh thu ($) | RPT ($) |",
        "|---:|---|---:|---:|---:|",
    ]
    for r in a["br06_top15_routes"][:10]:
        lines.append(
            f"| {r['route_rank']} | {r['route_label']} | {r['total_trips']:,} | {r['total_revenue_usd']:,.2f} | {r['avg_rev_per_trip']:.2f} |"
        )

    return "\n".join(lines) + "\n"


def main() -> int:
    EV_DIR.mkdir(parents=True, exist_ok=True)
    OLAP_CSV_DIR.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        print("=== 1. RUNNING 9 OLAP OPERATIONS QUERIES ON 89.89M-ROW WAREHOUSE ===")
        olap_res = run_olap_demo_queries(con)

        print("\n=== 2. COMPUTING FULL 13-REQUIREMENT ANALYTICS (BR-01..06 & AR-01..05) ===")
        analytics = run_13_requirements_analytics(con)
    finally:
        con.close()

    (EV_DIR / "olap_operations_results.json").write_text(
        json.dumps(olap_res, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
    )
    (EV_DIR / "phase3_analytics_13_requirements.json").write_text(
        json.dumps(analytics, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
    )
    md = build_markdown_summary(olap_res, analytics)
    (EV_DIR / "PHASE3_ANALYTICS_INSIGHTS.md").write_text(md, encoding="utf-8")

    print("\n[PASS] Phase 3 Milestone 2 analytics & OLAP evidence exported successfully!")
    print(f"  - {(EV_DIR / 'olap_operations_results.json').relative_to(ROOT).as_posix()}")
    print(f"  - {(EV_DIR / 'phase3_analytics_13_requirements.json').relative_to(ROOT).as_posix()}")
    print(f"  - {(EV_DIR / 'PHASE3_ANALYTICS_INSIGHTS.md').relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
