{{ config(materialized='table', schema='olap', alias='cube_trip_revenue') }}

-- CUBE 1: olap.cube_trip_revenue (BR-02, BR-03, AR-02, AR-03, AR-04, AR-05b & 5 phép toán OLAP)
WITH base AS (
    SELECT
        d.Year                              AS year,
        d.Quarter                           AS quarter,
        d.Month                             AS month,
        l.Borough                           AS pickup_borough,
        l.LocationID                        AS pickup_location_id,
        l.Zone                              AS pickup_zone,
        v.VendorAbbreviation                AS vendor_abbr,
        p.PaymentTypeName                   AS payment_type_name,
        f.passenger_count,
        f.total_amount_usd,
        f.fare_amount_usd,
        f.tip_amount_usd,
        f.tolls_amount_usd,
        f.extra_usd,
        f.mta_tax_usd,
        f.improvement_surcharge_usd,
        f.congestion_surcharge_usd,
        f.airport_fee_usd,
        f.cbd_congestion_fee_usd,
        f.trip_distance_miles,
        f.duration_minutes,
        f.is_speed_eligible,
        f.is_valid_for_kpi
    FROM {{ ref('fact_taxi_trip') }}   f
    JOIN {{ ref('dim_date') }}         d ON f.PickupDateKey     = d.DateKey
    JOIN {{ ref('dim_location') }}     l ON f.PickupLocationKey = l.LocationKey
    JOIN {{ ref('dim_vendor') }}       v ON f.VendorKey         = v.VendorKey
    JOIN {{ ref('dim_payment_type') }} p ON f.PaymentTypeKey    = p.PaymentTypeKey
)
SELECT
    CASE
        WHEN GROUPING(month)   = 0 THEN 'Month'
        WHEN GROUPING(quarter) = 0 THEN 'Quarter'
        WHEN GROUPING(year)    = 0 THEN 'Year'
        ELSE 'All'
    END                                     AS date_level,
    year,
    quarter,
    month,
    CASE
        WHEN GROUPING(pickup_location_id) = 0 THEN 'Zone'
        WHEN GROUPING(pickup_borough)     = 0 THEN 'Borough'
        ELSE 'All'
    END                                     AS location_level,
    CASE WHEN GROUPING(pickup_borough)     = 1 THEN 'ALL' ELSE COALESCE(pickup_borough, 'Unknown') END AS pickup_borough,
    pickup_location_id,
    CASE WHEN GROUPING(pickup_location_id) = 1 THEN 'ALL' ELSE COALESCE(pickup_zone, 'Unknown')    END AS pickup_zone,
    CASE WHEN GROUPING(vendor_abbr)        = 1 THEN 'ALL' ELSE COALESCE(vendor_abbr, 'Unknown')    END AS vendor_abbr,
    CASE WHEN GROUPING(payment_type_name)  = 1 THEN 'ALL' ELSE COALESCE(payment_type_name, 'Unknown') END AS payment_type_name,
    GROUPING_ID(year, quarter, month, pickup_borough, pickup_location_id, vendor_abbr, payment_type_name) AS grouping_id,
    COUNT(*)                                                                AS trip_count,
    COUNT(*) FILTER (WHERE is_valid_for_kpi)                                AS valid_kpi_trips,
    COUNT(*) FILTER (WHERE passenger_count >= 0)                            AS passenger_valid_trips,
    COALESCE(SUM(passenger_count) FILTER (WHERE passenger_count >= 0), 0)   AS recorded_passengers,
    COUNT(*) FILTER (WHERE passenger_count IS NULL)                         AS missing_passenger_trips,
    COUNT(total_amount_usd)                                                 AS total_amount_nonnull_trips,
    COUNT(fare_amount_usd)                                                  AS fare_amount_nonnull_trips,
    COUNT(congestion_surcharge_usd)                                         AS congestion_nonnull_trips,
    COUNT(airport_fee_usd)                                                  AS airport_fee_nonnull_trips,
    COUNT(cbd_congestion_fee_usd)                                           AS cbd_nonnull_trips,
    COUNT(*) FILTER (WHERE trip_distance_miles >= 0)                        AS distance_valid_trips,
    COUNT(*) FILTER (WHERE duration_minutes >= 0)                           AS duration_valid_trips,
    COUNT(*) FILTER (WHERE is_speed_eligible)                               AS clean_distance_trips,
    SUM(total_amount_usd)                                                   AS total_amount_sum,
    COALESCE(SUM(total_amount_usd) FILTER (WHERE total_amount_usd > 0), 0)  AS gross_total_amount_sum,
    SUM(fare_amount_usd)                                                    AS fare_amount_sum,
    SUM(tip_amount_usd)                                                     AS tip_amount_sum,
    SUM(tolls_amount_usd)                                                   AS tolls_amount_sum,
    SUM(extra_usd)                                                          AS extra_sum,
    SUM(mta_tax_usd)                                                        AS mta_tax_sum,
    SUM(improvement_surcharge_usd)                                          AS improvement_surcharge_sum,
    SUM(congestion_surcharge_usd)                                           AS congestion_surcharge_sum,
    SUM(airport_fee_usd)                                                    AS airport_fee_sum,
    SUM(cbd_congestion_fee_usd)                                             AS cbd_congestion_fee_sum,
    SUM(trip_distance_miles) FILTER (WHERE trip_distance_miles >= 0)        AS trip_distance_sum,
    SUM(duration_minutes)    FILTER (WHERE duration_minutes >= 0)           AS duration_minutes_sum,
    SUM(trip_distance_miles) FILTER (WHERE is_speed_eligible)               AS clean_distance_sum,
    SUM(duration_minutes)    FILTER (WHERE is_speed_eligible)               AS clean_duration_minutes_sum
FROM base
GROUP BY
    ROLLUP (year, quarter, month),
    ROLLUP (pickup_borough, (pickup_location_id, pickup_zone)),
    CUBE (vendor_abbr, payment_type_name)
