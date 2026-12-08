{{ config(materialized='table', schema='olap', alias='agg_routes_monthly') }}

-- Bảng tổng hợp BR-06: Top N tuyến đường phổ biến (PickupZone -> DropoffZone) theo tháng
SELECT
    d.Year                    AS year,
    d.Month                   AS month,
    lp.LocationID             AS pickup_location_id,
    lp.Borough                AS pickup_borough,
    lp.Zone                   AS pickup_zone,
    ld.LocationID             AS dropoff_location_id,
    ld.Borough                AS dropoff_borough,
    ld.Zone                   AS dropoff_zone,
    COUNT(*)                  AS route_trip_count,
    COUNT(f.total_amount_usd) AS total_amount_nonnull_trips,
    SUM(f.total_amount_usd)   AS route_total_revenue
FROM {{ ref('fact_taxi_trip') }} f
JOIN {{ ref('dim_date') }}       d  ON f.PickupDateKey      = d.DateKey
JOIN {{ ref('dim_location') }}   lp ON f.PickupLocationKey  = lp.LocationKey
JOIN {{ ref('dim_location') }}   ld ON f.DropoffLocationKey = ld.LocationKey
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
