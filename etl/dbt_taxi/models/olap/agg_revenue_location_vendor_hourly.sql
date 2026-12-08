{{ config(materialized='table', schema='olap', alias='agg_revenue_location_vendor_hourly') }}

-- Bảng tổng hợp BR-02: Doanh thu theo Tháng × Khu vực (Borough/Zone) × Vendor × Giờ
SELECT
    d.Year                                                                    AS year,
    d.Month                                                                   AS month,
    l.Borough                                                                 AS pickup_borough,
    l.LocationID                                                              AS pickup_location_id,
    l.Zone                                                                    AS pickup_zone,
    v.VendorAbbreviation                                                      AS vendor_abbr,
    t.TimeOfDay                                                               AS time_of_day,
    t.Hour                                                                    AS hour,
    COUNT(*)                                                                  AS trip_count,
    COUNT(f.total_amount_usd)                                                 AS total_amount_nonnull_trips,
    SUM(f.total_amount_usd)                                                   AS total_amount_sum,
    COALESCE(SUM(f.total_amount_usd) FILTER (WHERE f.total_amount_usd > 0), 0) AS gross_total_amount_sum,
    SUM(f.fare_amount_usd)                                                    AS fare_amount_sum
FROM {{ ref('fact_taxi_trip') }} f
JOIN {{ ref('dim_date') }}       d ON f.PickupDateKey     = d.DateKey
JOIN {{ ref('dim_time') }}       t ON f.PickupTimeKey     = t.TimeKey
JOIN {{ ref('dim_location') }}   l ON f.PickupLocationKey = l.LocationKey
JOIN {{ ref('dim_vendor') }}     v ON f.VendorKey         = v.VendorKey
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
