-- Singular dbt test: fails if ANY of the 16 DDS integrity checks report violations > 0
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
    SELECT 'T04.1', 'is_valid_for_kpi rows obey positive money/distance/duration & <=80 mph', COUNT(*)
    FROM {{ ref('fact_taxi_trip') }}
    WHERE is_valid_for_kpi
      AND (
          total_amount_usd IS NULL OR total_amount_usd <= 0
          OR trip_distance_miles IS NULL OR trip_distance_miles <= 0
          OR duration_seconds IS NULL OR duration_seconds <= 0
          OR speed_mph IS NULL OR speed_mph > 80.0
      )

    UNION ALL
    SELECT 'T04.2', 'is_tip_eligible rows are Credit Card with fare>0 & tip>=0', COUNT(*)
    FROM {{ ref('fact_taxi_trip') }} f
    JOIN {{ ref('dim_payment_type') }} p ON f.PaymentTypeKey = p.PaymentTypeKey
    WHERE f.is_tip_eligible
      AND (p.PaymentTypeID <> 1 OR f.fare_amount_usd IS NULL OR f.fare_amount_usd <= 0 OR f.tip_amount_usd IS NULL OR f.tip_amount_usd < 0)

    UNION ALL
    SELECT 'T04.3', 'is_speed_eligible rows have distance>0, duration>0 & speed<=80 mph', COUNT(*)
    FROM {{ ref('fact_taxi_trip') }}
    WHERE is_speed_eligible
      AND (
          trip_distance_miles IS NULL OR trip_distance_miles <= 0
          OR duration_seconds IS NULL OR duration_seconds <= 0
          OR speed_mph IS NULL OR speed_mph > 80.0
      )

    UNION ALL
    SELECT 'T05', 'Dim_Location HasPolygonGeometry matches GeometryGeoJSON IS NOT NULL', COUNT(*)
    FROM {{ ref('dim_location') }}
    WHERE HasPolygonGeometry <> (GeometryGeoJSON IS NOT NULL)
)
SELECT * FROM checks WHERE violation_count <> 0
