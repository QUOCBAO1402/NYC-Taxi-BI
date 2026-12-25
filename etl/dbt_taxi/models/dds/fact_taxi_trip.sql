{{ config(materialized='table', schema='dds', alias='Fact_Taxi_Trip') }}

-- Bảng Fact trung tâm: Grain = 1 cuốc xe Yellow Taxi hoàn tất sau cách ly & dedup (~89.888.448 dòng)
-- Lưu ý hiệu năng 90M dòng trên RAM 4GB: bỏ ORDER BY toàn bảng nặng RAM nếu không cần,
-- hoặc nhóm tự nhiên theo thứ tự file tháng (2024-01 -> 2025-12) giúp Zone Map DuckDB lọc ngày cực nhanh.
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
        END AS calc_passenger_group_code,
        -- Ngưỡng A01/F04 lấy từ etl.dq_rules qua cờ đã gắn ở Staging, không viết cứng tại DDS
        contains(COALESCE(s.quality_flags, ''), 'speed_over_')   AS has_speed_flag,
        contains(COALESCE(s.quality_flags, ''), 'extreme_total') AS has_extreme_total_flag
    FROM {{ source('stage', 'yellow_tripdata') }} s
)
SELECT
    CAST(sha256(s.source_file || '/' || CAST(s.source_row_number AS VARCHAR)) AS VARCHAR(64)) AS TripKey,

    -- 10 Khóa ngoại NOT NULL (mặc định -1 khi thiếu/không khớp)
    COALESCE(dp.DateKey, -1)           AS PickupDateKey,
    COALESCE(dd.DateKey, -1)           AS DropoffDateKey,
    COALESCE(tp.TimeKey, -1)           AS PickupTimeKey,
    COALESCE(td.TimeKey, -1)           AS DropoffTimeKey,
    COALESCE(lp.LocationKey, -1)       AS PickupLocationKey,
    COALESCE(ld.LocationKey, -1)       AS DropoffLocationKey,
    COALESCE(v.VendorKey, -1)          AS VendorKey,
    COALESCE(p.PaymentTypeKey, -1)     AS PaymentTypeKey,
    COALESCE(r.RateCodeKey, -1)        AS RateCodeKey,
    COALESCE(g.PassengerGroupKey, -1)  AS PassengerGroupKey,

    -- Base Measures
    s.passenger_count,
    s.trip_distance_miles,
    CAST(
        CASE
            WHEN s.trip_distance_miles IS NULL OR s.trip_distance_miles <= 0 THEN 'Invalid/Zero'
            WHEN s.trip_distance_miles < 1  THEN '< 1 mile'
            WHEN s.trip_distance_miles < 3  THEN '1-3 miles'
            WHEN s.trip_distance_miles < 5  THEN '3-5 miles'
            WHEN s.trip_distance_miles <= 10 THEN '5-10 miles'
            ELSE '> 10 miles'
        END AS VARCHAR(30)
    )                                  AS trip_distance_bucket,
    s.fare_amount_usd,
    s.extra_usd,
    s.mta_tax_usd,
    s.tip_amount_usd,
    s.tolls_amount_usd,
    s.improvement_surcharge_usd,
    s.congestion_surcharge_usd,
    s.airport_fee_usd,
    s.cbd_congestion_fee_usd,
    s.total_amount_usd,

    -- Derived Measures
    s.calc_duration_seconds            AS duration_seconds,
    s.calc_duration_seconds / 60.0     AS duration_minutes,
    s.calc_speed_mph                   AS speed_mph,

    -- Degenerate Dimension, Business Flags & Lineage
    CAST(LEFT(TRIM(s.store_and_forward_flag), 1) AS VARCHAR(1)) AS store_and_forward_flag,
    COALESCE(s.source_has_cbd_column, FALSE)                    AS source_has_cbd_column,
    COALESCE(s.payment_type = 1 AND s.fare_amount_usd > 0 AND s.tip_amount_usd >= 0, FALSE) AS is_tip_eligible,
    COALESCE(s.trip_distance_miles > 0 AND s.calc_duration_seconds > 0 AND NOT s.has_speed_flag, FALSE) AS is_speed_eligible,
    COALESCE(s.total_amount_usd > 0 AND s.trip_distance_miles > 0 AND s.calc_duration_seconds > 0 AND NOT s.has_speed_flag AND NOT s.has_extreme_total_flag, FALSE) AS is_valid_for_kpi,
    s.quality_flags,
    s.source_file,
    s.source_row_number,
    CURRENT_TIMESTAMP                  AS dw_loaded_at
FROM staged s
LEFT JOIN {{ ref('dim_date') }}            dp ON dp.DateKey = CAST(strftime(s.pickup_datetime, '%Y%m%d') AS INTEGER)
LEFT JOIN {{ ref('dim_date') }}            dd ON dd.DateKey = CAST(strftime(s.dropoff_datetime, '%Y%m%d') AS INTEGER)
LEFT JOIN {{ ref('dim_time') }}            tp ON tp.TimeKey = (EXTRACT(HOUR FROM s.pickup_datetime)::INTEGER * 100 + EXTRACT(MINUTE FROM s.pickup_datetime)::INTEGER)
LEFT JOIN {{ ref('dim_time') }}            td ON td.TimeKey = (EXTRACT(HOUR FROM s.dropoff_datetime)::INTEGER * 100 + EXTRACT(MINUTE FROM s.dropoff_datetime)::INTEGER)
LEFT JOIN {{ ref('dim_location') }}        lp ON lp.LocationID = s.pickup_location_id
LEFT JOIN {{ ref('dim_location') }}        ld ON ld.LocationID = s.dropoff_location_id
LEFT JOIN {{ ref('dim_vendor') }}          v  ON v.VendorID = s.vendor_id
LEFT JOIN {{ ref('dim_payment_type') }}    p  ON p.PaymentTypeID = s.payment_type
LEFT JOIN {{ ref('dim_rate_code') }}       r  ON r.RateCodeID = s.rate_code_id
LEFT JOIN {{ ref('dim_passenger_group') }} g  ON g.GroupCode = s.calc_passenger_group_code
