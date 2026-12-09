{{ config(materialized='table', schema='olap', alias='cube_passenger_rate') }}

-- CUBE 3: olap.cube_passenger_rate (BR-05 & AR-01 Weighted Tip % / Weighted Speed / Clean Distance)
-- Bổ sung:
--   1. ROLLUP(pickup_borough) để Slicer Quận đón trên Trang 3 Power BI lọc xuyên suốt toàn trang.
--   2. Các cột tổng additive cho Weighted Tip % = SUM(tip)/SUM(fare) và Weighted Speed = SUM(dist)/SUM(hours)
--      tránh nổ outlier 136.44% / 327.28% từ AVG(tip/fare) khi fare_amount = $0.01.
--   3. clean_distance_sum lọc is_speed_eligible để tránh ngoại lệ GPS 398,608 dặm làm lệch quãng đường TB.
WITH base AS (
    SELECT
        d.Year                  AS year,
        d.Month                 AS month,
        l.Borough               AS pickup_borough,
        g.GroupName             AS passenger_group_name,
        r.RateCodeName          AS rate_code_name,
        f.trip_distance_bucket,
        f.trip_distance_miles,
        f.duration_seconds,
        f.fare_amount_usd,
        f.tip_amount_usd,
        f.total_amount_usd,
        f.is_tip_eligible,
        CASE WHEN f.is_tip_eligible THEN 100.0 * f.tip_amount_usd / f.fare_amount_usd ELSE NULL END AS tip_pct,
        f.is_speed_eligible,
        f.speed_mph
    FROM {{ ref('fact_taxi_trip') }}      f
    JOIN {{ ref('dim_date') }}            d ON f.PickupDateKey     = d.DateKey
    JOIN {{ ref('dim_location') }}        l ON f.PickupLocationKey = l.LocationKey
    JOIN {{ ref('dim_passenger_group') }} g ON f.PassengerGroupKey = g.PassengerGroupKey
    JOIN {{ ref('dim_rate_code') }}       r ON f.RateCodeKey       = r.RateCodeKey
)
SELECT
    CASE
        WHEN GROUPING(month) = 0 THEN 'Month'
        WHEN GROUPING(year)  = 0 THEN 'Year'
        ELSE 'All'
    END AS date_level,
    year,
    month,
    CASE WHEN GROUPING(pickup_borough)       = 1 THEN 'ALL' ELSE COALESCE(pickup_borough, 'Unknown') END AS pickup_borough,
    CASE WHEN GROUPING(passenger_group_name) = 1 THEN 'ALL' ELSE passenger_group_name END AS passenger_group_name,
    CASE WHEN GROUPING(rate_code_name)       = 1 THEN 'ALL' ELSE rate_code_name       END AS rate_code_name,
    CASE WHEN GROUPING(trip_distance_bucket) = 1 THEN 'ALL' ELSE trip_distance_bucket END AS trip_distance_bucket,
    GROUPING_ID(year, month, pickup_borough, passenger_group_name, rate_code_name, trip_distance_bucket) AS grouping_id,
    COUNT(*)                                                                AS trip_count,
    COUNT(*) FILTER (WHERE is_tip_eligible)                                 AS tip_eligible_trips,
    COALESCE(SUM(tip_amount_usd)  FILTER (WHERE is_tip_eligible), 0.0)      AS tip_eligible_tip_sum,
    COALESCE(SUM(fare_amount_usd) FILTER (WHERE is_tip_eligible), 0.0)      AS tip_eligible_fare_sum,
    SUM(tip_pct) FILTER (WHERE is_tip_eligible)                             AS tip_pct_sum,
    COUNT(*) FILTER (WHERE is_speed_eligible)                               AS speed_eligible_trips,
    COALESCE(SUM(trip_distance_miles) FILTER (WHERE is_speed_eligible), 0.0) AS speed_eligible_distance_sum,
    COALESCE(SUM(duration_seconds)    FILTER (WHERE is_speed_eligible), 0.0) AS speed_eligible_duration_sec_sum,
    SUM(speed_mph) FILTER (WHERE is_speed_eligible)                         AS speed_mph_sum,
    COUNT(*) FILTER (WHERE trip_distance_miles >= 0)                        AS distance_valid_trips,
    SUM(trip_distance_miles) FILTER (WHERE trip_distance_miles >= 0)        AS trip_distance_sum,
    COUNT(*) FILTER (WHERE is_speed_eligible)                               AS clean_distance_trips,
    COALESCE(SUM(trip_distance_miles) FILTER (WHERE is_speed_eligible), 0.0) AS clean_distance_sum,
    COUNT(total_amount_usd)                                                 AS total_amount_nonnull_trips,
    SUM(total_amount_usd)                                                   AS total_amount_sum
FROM base
GROUP BY
    ROLLUP (year, month),
    ROLLUP (pickup_borough),
    CUBE (passenger_group_name, rate_code_name, trip_distance_bucket)
