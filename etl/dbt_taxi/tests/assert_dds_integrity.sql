-- Singular dbt test: T03-T05 of tests/data-quality/verify_dds_integrity.sql (T01-T02 live in schema.yml)
WITH checks AS (
    SELECT 'T03' AS test_id, 'All 7 Dimensions contain Unknown (-1) sentinel' AS test_name,
        7 - (
            (SELECT COUNT(*) FROM {{ ref('dim_date') }}            WHERE DateKey = -1) +
            (SELECT COUNT(*) FROM {{ ref('dim_time') }}            WHERE TimeKey = -1 AND Hour = -1) +
            (SELECT COUNT(*) FROM {{ ref('dim_location') }}        WHERE LocationKey = -1) +
            (SELECT COUNT(*) FROM {{ ref('dim_vendor') }}          WHERE VendorKey = -1) +
            (SELECT COUNT(*) FROM {{ ref('dim_payment_type') }}    WHERE PaymentTypeKey = -1) +
            (SELECT COUNT(*) FROM {{ ref('dim_rate_code') }}       WHERE RateCodeKey = -1) +
            (SELECT COUNT(*) FROM {{ ref('dim_passenger_group') }} WHERE PassengerGroupKey = -1)
        ) AS violation_count

    UNION ALL
    -- Kiểm hai chiều: cờ phải bằng đúng kết quả tính lại (bắt cả trường hợp cờ bị gán FALSE hàng loạt)
    SELECT 'T04.1', 'is_valid_for_kpi equals recomputed rule (money, distance, duration, A01, F04)', COUNT(*)
    FROM {{ ref('fact_taxi_trip') }}
    WHERE is_valid_for_kpi IS DISTINCT FROM COALESCE(
        total_amount_usd > 0 AND trip_distance_miles > 0 AND duration_seconds > 0
        AND speed_mph <= (SELECT COALESCE(MAX(threshold_value) FILTER (WHERE is_enabled), 'infinity'::DOUBLE) FROM {{ source('etl', 'dq_rules') }} WHERE rule_code = 'A01_SPEED_OVER_80_MPH')
        AND total_amount_usd <= (SELECT COALESCE(MAX(threshold_value) FILTER (WHERE is_enabled), 'infinity'::DOUBLE) FROM {{ source('etl', 'dq_rules') }} WHERE rule_code = 'F04_EXTREME_TOTAL'), FALSE)

    UNION ALL
    SELECT 'T04.2', 'is_tip_eligible equals recomputed rule (Credit Card, fare > 0, tip >= 0)', COUNT(*)
    FROM {{ ref('fact_taxi_trip') }} f
    JOIN {{ ref('dim_payment_type') }} p ON f.PaymentTypeKey = p.PaymentTypeKey
    WHERE f.is_tip_eligible IS DISTINCT FROM COALESCE(
        p.PaymentTypeID = 1 AND f.fare_amount_usd > 0 AND f.tip_amount_usd >= 0, FALSE)

    UNION ALL
    SELECT 'T04.3', 'is_speed_eligible equals recomputed rule (distance, duration, A01)', COUNT(*)
    FROM {{ ref('fact_taxi_trip') }}
    WHERE is_speed_eligible IS DISTINCT FROM COALESCE(
        trip_distance_miles > 0 AND duration_seconds > 0
        AND speed_mph <= (SELECT COALESCE(MAX(threshold_value) FILTER (WHERE is_enabled), 'infinity'::DOUBLE) FROM {{ source('etl', 'dq_rules') }} WHERE rule_code = 'A01_SPEED_OVER_80_MPH'), FALSE)

    UNION ALL
    SELECT 'T05', 'Dim_Location HasPolygonGeometry matches GeometryGeoJSON IS NOT NULL', COUNT(*)
    FROM {{ ref('dim_location') }}
    WHERE HasPolygonGeometry <> (GeometryGeoJSON IS NOT NULL)
)
SELECT * FROM checks WHERE violation_count <> 0
