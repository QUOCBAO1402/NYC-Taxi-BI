{{ config(materialized='table', schema='olap', alias='agg_revenue_daily_borough_vendor') }}

-- Bảng tổng hợp BR-01 (Ngày -> Tháng -> Năm) & BR-02: Doanh thu, Số chuyến & Hành khách theo Ngày × Quận × Vendor
SELECT
    d.Year                                                                    AS year,
    d.Month                                                                   AS month,
    d.FullDate                                                                AS full_date,
    l.Borough                                                                 AS pickup_borough,
    v.VendorAbbreviation                                                      AS vendor_abbr,
    COUNT(*)                                                                  AS trip_count,
    COUNT(*) FILTER (WHERE f.passenger_count >= 0)                            AS passenger_valid_trips,
    COALESCE(SUM(f.passenger_count) FILTER (WHERE f.passenger_count >= 0), 0) AS recorded_passengers,
    COUNT(*) FILTER (WHERE f.passenger_count IS NULL)                         AS missing_passenger_trips,
    COUNT(f.total_amount_usd)                                                 AS total_amount_nonnull_trips,
    SUM(f.total_amount_usd)                                                   AS total_amount_sum,
    COALESCE(SUM(f.total_amount_usd) FILTER (WHERE f.total_amount_usd > 0), 0) AS gross_total_amount_sum,
    SUM(f.fare_amount_usd)                                                    AS fare_amount_sum,
    COALESCE(SUM(f.total_amount_usd) FILTER (WHERE contains(COALESCE(f.quality_flags, ''), 'extreme_total')), 0) AS extreme_total_amount_sum
FROM {{ ref('fact_taxi_trip') }} f
JOIN {{ ref('dim_date') }}       d ON f.PickupDateKey     = d.DateKey
JOIN {{ ref('dim_location') }}   l ON f.PickupLocationKey = l.LocationKey
JOIN {{ ref('dim_vendor') }}     v ON f.VendorKey         = v.VendorKey
GROUP BY 1, 2, 3, 4, 5
