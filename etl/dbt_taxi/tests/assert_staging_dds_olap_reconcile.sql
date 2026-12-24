-- Singular dbt test: fails if Stage <-> DDS Fact <-> OLAP tables reconciliation exceeds tolerance (<= 0.01 USD)
WITH stg AS (
    SELECT
        COUNT(*)                                 AS row_count,
        COALESCE(SUM(total_amount_usd), 0)       AS total_amount_sum,
        COALESCE(SUM(fare_amount_usd), 0)        AS fare_amount_sum,
        COALESCE(SUM(tip_amount_usd), 0)         AS tip_amount_sum,
        COALESCE(SUM(tolls_amount_usd), 0)       AS tolls_amount_sum,
        COALESCE(SUM(cbd_congestion_fee_usd), 0) AS cbd_fee_sum
    FROM {{ source('stage', 'yellow_tripdata') }}
),
dds_fact AS (
    SELECT
        COUNT(*)                                 AS row_count,
        COALESCE(SUM(total_amount_usd), 0)       AS total_amount_sum,
        COALESCE(SUM(fare_amount_usd), 0)        AS fare_amount_sum,
        COALESCE(SUM(tip_amount_usd), 0)         AS tip_amount_sum,
        COALESCE(SUM(tolls_amount_usd), 0)       AS tolls_amount_sum,
        COALESCE(SUM(cbd_congestion_fee_usd), 0) AS cbd_fee_sum
    FROM {{ ref('fact_taxi_trip') }}
),
olap_grand AS (
    SELECT
        COALESCE(SUM(trip_count), 0)       AS row_count,
        COALESCE(SUM(total_amount_sum), 0) AS total_amount_sum
    FROM {{ ref('cube_trip_revenue') }}
    WHERE date_level = 'All'
      AND location_level = 'All'
      AND vendor_abbr = 'ALL'
      AND payment_type_name = 'ALL'
),
agg_daily AS (
    SELECT COALESCE(SUM(trip_count), 0) AS row_count, COALESCE(SUM(total_amount_sum), 0) AS total_amount_sum
    FROM {{ ref('agg_revenue_daily_borough_vendor') }}
),
agg_hourly AS (
    SELECT COALESCE(SUM(trip_count), 0) AS row_count
    FROM {{ ref('agg_revenue_location_vendor_hourly') }}
),
agg_routes AS (
    SELECT COALESCE(SUM(route_trip_count), 0) AS row_count
    FROM {{ ref('agg_routes_monthly') }}
),
cube_pr AS (
    SELECT COALESCE(SUM(trip_count), 0) AS row_count
    FROM {{ ref('cube_passenger_rate') }}
    WHERE date_level = 'All'
      AND pickup_borough = 'ALL'
      AND passenger_group_name = 'ALL'
      AND rate_code_name = 'ALL'
      AND trip_distance_bucket = 'ALL'
),
agg_spatial AS (
    SELECT COALESCE(SUM(pickup_count), 0) AS row_count
    FROM {{ ref('agg_zone_spatial') }}
),
-- R15/R16: all eight grouping bits set, exactly one total per role.
event_totals AS (
    SELECT event_role, CASE WHEN count(*)=1 THEN max(event_count) END AS n
    FROM {{ ref('cube_pickup_dropoff_time') }}
    WHERE date_level='All' AND grouping_id=255
    GROUP BY event_role
),
metrics AS (
    SELECT 'R01' AS check_id, CAST(stg.row_count AS DOUBLE) AS left_val, CAST(dds_fact.row_count AS DOUBLE) AS right_val, 0.0 AS tol FROM stg, dds_fact
    UNION ALL SELECT 'R02', stg.total_amount_sum, dds_fact.total_amount_sum, 0.01 FROM stg, dds_fact
    UNION ALL SELECT 'R03', stg.fare_amount_sum,  dds_fact.fare_amount_sum,  0.01 FROM stg, dds_fact
    UNION ALL SELECT 'R04', stg.tip_amount_sum,   dds_fact.tip_amount_sum,   0.01 FROM stg, dds_fact
    UNION ALL SELECT 'R05', stg.tolls_amount_sum, dds_fact.tolls_amount_sum, 0.01 FROM stg, dds_fact
    UNION ALL SELECT 'R06', stg.cbd_fee_sum,      dds_fact.cbd_fee_sum,      0.01 FROM stg, dds_fact
    UNION ALL SELECT 'R07', CAST(dds_fact.row_count AS DOUBLE), CAST(olap_grand.row_count AS DOUBLE), 0.0 FROM dds_fact, olap_grand
    UNION ALL SELECT 'R08', dds_fact.total_amount_sum, olap_grand.total_amount_sum, 0.01 FROM dds_fact, olap_grand
    UNION ALL SELECT 'R09', CAST(dds_fact.row_count AS DOUBLE), CAST(agg_daily.row_count AS DOUBLE), 0.0 FROM dds_fact, agg_daily
    UNION ALL SELECT 'R10', dds_fact.total_amount_sum, agg_daily.total_amount_sum, 0.01 FROM dds_fact, agg_daily
    UNION ALL SELECT 'R11', CAST(dds_fact.row_count AS DOUBLE), CAST(agg_hourly.row_count AS DOUBLE), 0.0 FROM dds_fact, agg_hourly
    UNION ALL SELECT 'R12', CAST(dds_fact.row_count AS DOUBLE), CAST(agg_routes.row_count AS DOUBLE), 0.0 FROM dds_fact, agg_routes
    UNION ALL SELECT 'R13', CAST(dds_fact.row_count AS DOUBLE), CAST(cube_pr.row_count AS DOUBLE), 0.0 FROM dds_fact, cube_pr
    UNION ALL SELECT 'R14', CAST(dds_fact.row_count AS DOUBLE), CAST(agg_spatial.row_count AS DOUBLE), 0.0 FROM dds_fact, agg_spatial
    UNION ALL
    SELECT role_id, CAST(dds_fact.row_count AS DOUBLE),
           CAST(coalesce(event_totals.n, -1) AS DOUBLE), 0.0
    FROM dds_fact CROSS JOIN (VALUES ('R15','Pickup'),('R16','Dropoff')) AS roles(role_id,role_name)
    LEFT JOIN event_totals ON event_role = role_name
)
SELECT check_id, left_val, right_val, ABS(left_val - right_val) AS abs_delta, tol
FROM metrics
WHERE ABS(left_val - right_val) > tol
