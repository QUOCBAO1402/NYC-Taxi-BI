-- ==============================================================================
-- Script: reconcile_staging_to_dds.sql (DuckDB)
-- Mô tả: Đối soát toàn diện 16 tiêu chí xuyên suốt Stage <-> DDS Fact <-> 7 bảng OLAP:
--        • R01–R06: stage.yellow_tripdata <-> dds.Fact_Taxi_Trip (Số dòng & 5 khoản tiền)
--        • R07–R08: dds.Fact_Taxi_Trip <-> olap.cube_trip_revenue (Grand Total)
--        • R09–R10: dds.Fact_Taxi_Trip <-> olap.agg_revenue_daily_borough_vendor
--        • R11    : dds.Fact_Taxi_Trip <-> olap.agg_revenue_location_vendor_hourly
--        • R12    : dds.Fact_Taxi_Trip <-> olap.agg_routes_monthly
--        • R13    : dds.Fact_Taxi_Trip <-> olap.cube_passenger_rate (Grand Total)
--        • R14    : dds.Fact_Taxi_Trip <-> olap.agg_zone_spatial (Total Pickups)
--        Ngưỡng sai số tiền tệ cho phép: <= 0.01 USD (sai số số thực IEEE-754).
-- ==============================================================================

WITH stg AS (
    SELECT
        COUNT(*)                                 AS row_count,
        COALESCE(SUM(total_amount_usd), 0)       AS total_amount_sum,
        COALESCE(SUM(fare_amount_usd), 0)        AS fare_amount_sum,
        COALESCE(SUM(tip_amount_usd), 0)         AS tip_amount_sum,
        COALESCE(SUM(tolls_amount_usd), 0)       AS tolls_amount_sum,
        COALESCE(SUM(cbd_congestion_fee_usd), 0) AS cbd_fee_sum
    FROM stage.yellow_tripdata
),
dds_fact AS (
    SELECT
        COUNT(*)                                 AS row_count,
        COALESCE(SUM(total_amount_usd), 0)       AS total_amount_sum,
        COALESCE(SUM(fare_amount_usd), 0)        AS fare_amount_sum,
        COALESCE(SUM(tip_amount_usd), 0)         AS tip_amount_sum,
        COALESCE(SUM(tolls_amount_usd), 0)       AS tolls_amount_sum,
        COALESCE(SUM(cbd_congestion_fee_usd), 0) AS cbd_fee_sum
    FROM dds.Fact_Taxi_Trip
),
olap_grand AS (
    SELECT
        COALESCE(SUM(trip_count), 0)       AS row_count,
        COALESCE(SUM(total_amount_sum), 0) AS total_amount_sum
    FROM olap.cube_trip_revenue
    WHERE date_level = 'All'
      AND location_level = 'All'
      AND vendor_abbr = 'ALL'
      AND payment_type_name = 'ALL'
),
agg_daily AS (
    SELECT
        COALESCE(SUM(trip_count), 0)       AS row_count,
        COALESCE(SUM(total_amount_sum), 0) AS total_amount_sum
    FROM olap.agg_revenue_daily_borough_vendor
),
agg_hourly AS (
    SELECT COALESCE(SUM(trip_count), 0) AS row_count
    FROM olap.agg_revenue_location_vendor_hourly
),
agg_routes AS (
    SELECT COALESCE(SUM(route_trip_count), 0) AS row_count
    FROM olap.agg_routes_monthly
),
cube_pr AS (
    SELECT COALESCE(SUM(trip_count), 0) AS row_count
    FROM olap.cube_passenger_rate
    WHERE date_level = 'All'
      AND pickup_borough = 'ALL'
      AND passenger_group_name = 'ALL'
      AND rate_code_name = 'ALL'
      AND trip_distance_bucket = 'ALL'
),
agg_spatial AS (
    SELECT COALESCE(SUM(pickup_count), 0) AS row_count
    FROM olap.agg_zone_spatial
),
-- R15/R16: all eight grouping bits set, exactly one total per role.
event_totals AS (
    SELECT event_role, CASE WHEN count(*)=1 THEN max(event_count) END AS n
    FROM olap.cube_pickup_dropoff_time
    WHERE date_level='All' AND grouping_id=255
    GROUP BY event_role
),
metrics AS (
    SELECT 'R01' AS check_id, 'Row count (Stage vs DDS Fact)' AS metric,
           CAST(stg.row_count AS DOUBLE) AS left_val, CAST(dds_fact.row_count AS DOUBLE) AS right_val, 0.0 AS tolerance
    FROM stg, dds_fact

    UNION ALL
    SELECT 'R02', 'Total Amount USD (Stage vs DDS Fact)', stg.total_amount_sum, dds_fact.total_amount_sum, 0.01 FROM stg, dds_fact

    UNION ALL
    SELECT 'R03', 'Fare Amount USD (Stage vs DDS Fact)', stg.fare_amount_sum, dds_fact.fare_amount_sum, 0.01 FROM stg, dds_fact

    UNION ALL
    SELECT 'R04', 'Tip Amount USD (Stage vs DDS Fact)', stg.tip_amount_sum, dds_fact.tip_amount_sum, 0.01 FROM stg, dds_fact

    UNION ALL
    SELECT 'R05', 'Tolls Amount USD (Stage vs DDS Fact)', stg.tolls_amount_sum, dds_fact.tolls_amount_sum, 0.01 FROM stg, dds_fact

    UNION ALL
    SELECT 'R06', 'CBD Congestion Fee USD (Stage vs DDS Fact)', stg.cbd_fee_sum, dds_fact.cbd_fee_sum, 0.01 FROM stg, dds_fact

    UNION ALL
    SELECT 'R07', 'Row count (DDS Fact vs cube_trip_revenue Grand Total)',
           CAST(dds_fact.row_count AS DOUBLE), CAST(olap_grand.row_count AS DOUBLE), 0.0 FROM dds_fact, olap_grand

    UNION ALL
    SELECT 'R08', 'Total Amount USD (DDS Fact vs cube_trip_revenue Grand Total)',
           dds_fact.total_amount_sum, olap_grand.total_amount_sum, 0.01 FROM dds_fact, olap_grand

    UNION ALL
    SELECT 'R09', 'Row count (DDS Fact vs agg_revenue_daily_borough_vendor)',
           CAST(dds_fact.row_count AS DOUBLE), CAST(agg_daily.row_count AS DOUBLE), 0.0 FROM dds_fact, agg_daily

    UNION ALL
    SELECT 'R10', 'Total Amount USD (DDS Fact vs agg_revenue_daily_borough_vendor)',
           dds_fact.total_amount_sum, agg_daily.total_amount_sum, 0.01 FROM dds_fact, agg_daily

    UNION ALL
    SELECT 'R11', 'Row count (DDS Fact vs agg_revenue_location_vendor_hourly)',
           CAST(dds_fact.row_count AS DOUBLE), CAST(agg_hourly.row_count AS DOUBLE), 0.0 FROM dds_fact, agg_hourly

    UNION ALL
    SELECT 'R12', 'Row count (DDS Fact vs agg_routes_monthly)',
           CAST(dds_fact.row_count AS DOUBLE), CAST(agg_routes.row_count AS DOUBLE), 0.0 FROM dds_fact, agg_routes

    UNION ALL
    SELECT 'R13', 'Row count (DDS Fact vs cube_passenger_rate Grand Total)',
           CAST(dds_fact.row_count AS DOUBLE), CAST(cube_pr.row_count AS DOUBLE), 0.0 FROM dds_fact, cube_pr

    UNION ALL
    SELECT 'R14', 'Pickup count (DDS Fact vs agg_zone_spatial)',
           CAST(dds_fact.row_count AS DOUBLE), CAST(agg_spatial.row_count AS DOUBLE), 0.0 FROM dds_fact, agg_spatial
    UNION ALL
    SELECT role_id, 'DDS Fact vs ' || role_name, CAST(dds_fact.row_count AS DOUBLE),
           CAST(coalesce(event_totals.n, -1) AS DOUBLE), 0.0
    FROM dds_fact CROSS JOIN (VALUES ('R15','Pickup'),('R16','Dropoff')) AS roles(role_id,role_name)
    LEFT JOIN event_totals ON event_role = role_name
)
SELECT
    check_id,
    metric,
    ROUND(left_val, 4)                  AS left_value,
    ROUND(right_val, 4)                 AS right_value,
    ROUND(ABS(left_val - right_val), 6) AS abs_delta,
    tolerance,
    CASE WHEN ABS(left_val - right_val) <= tolerance THEN 'PASS' ELSE 'FAIL' END AS status
FROM metrics
ORDER BY check_id;

