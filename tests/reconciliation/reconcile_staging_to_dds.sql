-- ==============================================================================
-- Script: reconcile_staging_to_dds.sql (DuckDB)
-- Mô tả: Đối soát toàn diện giữa 3 tầng:
--        • stage.yellow_tripdata  <->  dds.Fact_Taxi_Trip  (Số dòng & 5 khoản tiền)
--        • dds.Fact_Taxi_Trip     <->  olap.cube_trip_revenue (Grand Total)
--        Đã sửa triệt để lỗi CROSS JOIN + SUM bằng các CTE tổng hợp độc lập.
--        Ngưỡng sai số tiền tệ cho phép: <= 0.01 USD (sai số số thực IEEE-754).
-- ==============================================================================

WITH stg AS (
    SELECT
        COUNT(*)                           AS row_count,
        COALESCE(SUM(total_amount_usd), 0) AS total_amount_sum,
        COALESCE(SUM(fare_amount_usd), 0)  AS fare_amount_sum,
        COALESCE(SUM(tip_amount_usd), 0)   AS tip_amount_sum,
        COALESCE(SUM(tolls_amount_usd), 0) AS tolls_amount_sum,
        COALESCE(SUM(cbd_congestion_fee_usd), 0) AS cbd_fee_sum
    FROM stage.yellow_tripdata
),
dds_fact AS (
    SELECT
        COUNT(*)                           AS row_count,
        COALESCE(SUM(total_amount_usd), 0) AS total_amount_sum,
        COALESCE(SUM(fare_amount_usd), 0)  AS fare_amount_sum,
        COALESCE(SUM(tip_amount_usd), 0)   AS tip_amount_sum,
        COALESCE(SUM(tolls_amount_usd), 0) AS tolls_amount_sum,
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
metrics AS (
    SELECT 'R01' AS check_id, 'Row count (Stage vs DDS Fact)'          AS metric,
           CAST(stg.row_count AS DOUBLE) AS left_val, CAST(dds_fact.row_count AS DOUBLE) AS right_val,
           0.0 AS tolerance
    FROM stg, dds_fact

    UNION ALL
    SELECT 'R02', 'Total Amount USD (Stage vs DDS Fact)',
           stg.total_amount_sum, dds_fact.total_amount_sum, 0.01
    FROM stg, dds_fact

    UNION ALL
    SELECT 'R03', 'Fare Amount USD (Stage vs DDS Fact)',
           stg.fare_amount_sum, dds_fact.fare_amount_sum, 0.01
    FROM stg, dds_fact

    UNION ALL
    SELECT 'R04', 'Tip Amount USD (Stage vs DDS Fact)',
           stg.tip_amount_sum, dds_fact.tip_amount_sum, 0.01
    FROM stg, dds_fact

    UNION ALL
    SELECT 'R05', 'Tolls Amount USD (Stage vs DDS Fact)',
           stg.tolls_amount_sum, dds_fact.tolls_amount_sum, 0.01
    FROM stg, dds_fact

    UNION ALL
    SELECT 'R06', 'CBD Congestion Fee USD (Stage vs DDS Fact)',
           stg.cbd_fee_sum, dds_fact.cbd_fee_sum, 0.01
    FROM stg, dds_fact

    UNION ALL
    SELECT 'R07', 'Row count (DDS Fact vs OLAP Cube Grand Total)',
           CAST(dds_fact.row_count AS DOUBLE), CAST(olap_grand.row_count AS DOUBLE), 0.0
    FROM dds_fact, olap_grand

    UNION ALL
    SELECT 'R08', 'Total Amount USD (DDS Fact vs OLAP Cube Grand Total)',
           dds_fact.total_amount_sum, olap_grand.total_amount_sum, 0.01
    FROM dds_fact, olap_grand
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
