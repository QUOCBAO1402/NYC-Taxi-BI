{{ config(materialized='table', schema='olap', alias='agg_revenue_daily_borough_vendor') }}

-- Bảng tổng hợp BR-02: Doanh thu theo Ngày cụ thể × Quận (Borough) × Vendor
SELECT
    d.Year                                                                    AS year,
    d.Month                                                                   AS month,
    d.FullDate                                                                AS full_date,
    l.Borough                                                                 AS pickup_borough,
    v.VendorAbbreviation                                                      AS vendor_abbr,
    COUNT(*)                                                                  AS trip_count,
    COUNT(f.total_amount_usd)                                                 AS total_amount_nonnull_trips,
    SUM(f.total_amount_usd)                                                   AS total_amount_sum,
    COALESCE(SUM(f.total_amount_usd) FILTER (WHERE f.total_amount_usd > 0), 0) AS gross_total_amount_sum,
    SUM(f.fare_amount_usd)                                                    AS fare_amount_sum
FROM {{ ref('fact_taxi_trip') }} f
JOIN {{ ref('dim_date') }}       d ON f.PickupDateKey     = d.DateKey
JOIN {{ ref('dim_location') }}   l ON f.PickupLocationKey = l.LocationKey
JOIN {{ ref('dim_vendor') }}     v ON f.VendorKey         = v.VendorKey
GROUP BY 1, 2, 3, 4, 5
