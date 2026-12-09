-- ==============================================================================
-- Script: 01_olap_cubes.sql (DuckDB OLAP Layer — Chuẩn Seminar Topic 3)
-- Mô tả: Xây dựng tầng OLAP Cube (schema: olap) từ kho dữ liệu DDS bằng các
--        toán tử SQL OLAP của DuckDB: ROLLUP(), CUBE(), GROUPING SETS(),
--        GROUPING() và GROUPING_ID().
--        Bao gồm:
--          • 3 OLAP Cube chuyên đề:
--              1. olap.cube_trip_revenue        (giữ pickup_location_id tránh gộp
--                 vùng trùng tên Corona/Governor's Island; đủ mẫu số tính AVG)
--              2. olap.cube_pickup_dropoff_time (đủ DayOfWeekISO/DayName cho BR-04
--                 & Heatmap Thứ x Khung giờ; đủ mẫu số)
--              3. olap.cube_passenger_rate      (đủ mẫu số tip, speed, distance, total)
--          • 4 bảng tổng hợp chuyên dụng cho Power BI:
--              4. olap.agg_revenue_location_vendor_hourly  (BR-02 theo Giờ x Vùng x Vendor)
--              5. olap.agg_revenue_daily_borough_vendor    (BR-02 theo Ngày x Quận x Vendor)
--              6. olap.agg_routes_monthly                  (BR-06 Top N tuyến)
--              7. olap.agg_zone_spatial                    (AR-05a Bản đồ GIS)
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS olap;

-- ------------------------------------------------------------------------------
-- CUBE 1: olap.cube_trip_revenue
-- Phục vụ: BR-02, BR-03, AR-02 (T5 vs T6), AR-03 (Thành phần doanh thu/chuyến),
--          AR-04 (MoM/YoY), AR-05b (Ma trận Borough x Tháng) & 5 phép toán OLAP.
-- Lưu ý: Dùng cặp (pickup_location_id, pickup_zone) trong ROLLUP để không gộp
--        nhầm các LocationID trùng tên (Corona: 56/57; Governor's Island: 103/104/105).
--        Lưu đủ cột đếm mẫu số (nonnull/valid) để tính AVG chuẩn (6/2, không 6/3).
-- ------------------------------------------------------------------------------
CREATE OR REPLACE TABLE olap.cube_trip_revenue AS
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
    FROM dds.Fact_Taxi_Trip f
    JOIN dds.Dim_Date        d ON f.PickupDateKey     = d.DateKey
    JOIN dds.Dim_Location    l ON f.PickupLocationKey = l.LocationKey
    JOIN dds.Dim_Vendor      v ON f.VendorKey         = v.VendorKey
    JOIN dds.Dim_PaymentType p ON f.PaymentTypeKey    = p.PaymentTypeKey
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
    -- Số đếm tổng & mẫu số hợp lệ (chống lệch trung bình khi có NULL)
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
    -- Tổng độ đo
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
    CUBE (vendor_abbr, payment_type_name);

-- ------------------------------------------------------------------------------
-- CUBE 2: olap.cube_pickup_dropoff_time
-- Phục vụ: BR-01 (Ngày -> Tháng -> Năm), BR-04 (Lượt đón/trả theo khung giờ,
--          thứ trong tuần DayOfWeekISO, tháng), AR-05b (Xu hướng 24 giờ & Heatmap).
-- Lưu ý: Vai trò Dropoff có 774 lượt trả sang đầu 01/2026; khi báo cáo 2 năm
--        2024–2025 lọc thêm WHERE year IN (2024, 2025).
-- ------------------------------------------------------------------------------
CREATE OR REPLACE TABLE olap.cube_pickup_dropoff_time AS
WITH events AS (
    SELECT
        'Pickup' AS event_role,
        d.Year AS year, d.Quarter AS quarter, d.Month AS month, d.FullDate AS full_date,
        d.DayOfWeekISO AS day_of_week_iso, d.DayName AS day_name, d.IsWeekend AS is_weekend,
        t.TimeOfDay AS time_of_day, t.Hour AS hour,
        f.passenger_count, f.total_amount_usd
    FROM dds.Fact_Taxi_Trip f
    JOIN dds.Dim_Date d ON f.PickupDateKey = d.DateKey
    JOIN dds.Dim_Time t ON f.PickupTimeKey = t.TimeKey
    UNION ALL
    SELECT
        'Dropoff' AS event_role,
        d.Year AS year, d.Quarter AS quarter, d.Month AS month, d.FullDate AS full_date,
        d.DayOfWeekISO AS day_of_week_iso, d.DayName AS day_name, d.IsWeekend AS is_weekend,
        t.TimeOfDay AS time_of_day, t.Hour AS hour,
        f.passenger_count, f.total_amount_usd
    FROM dds.Fact_Taxi_Trip f
    JOIN dds.Dim_Date d ON f.DropoffDateKey = d.DateKey
    JOIN dds.Dim_Time t ON f.DropoffTimeKey = t.TimeKey
)
SELECT
    event_role,
    CASE
        WHEN GROUPING(full_date) = 0 THEN 'Day'
        WHEN GROUPING(month)     = 0 THEN 'Month'
        WHEN GROUPING(quarter)   = 0 THEN 'Quarter'
        WHEN GROUPING(year)      = 0 THEN 'Year'
        ELSE 'All'
    END AS date_level,
    year, quarter, month, full_date,
    day_of_week_iso,
    CASE WHEN GROUPING(day_of_week_iso) = 1 THEN 'ALL' ELSE day_name END AS day_name,
    CASE WHEN GROUPING(is_weekend)      = 1 THEN 'ALL' ELSE CASE WHEN is_weekend THEN 'Weekend' ELSE 'Weekday' END END AS day_type,
    CASE WHEN GROUPING(time_of_day)     = 1 THEN 'ALL' ELSE time_of_day END AS time_of_day,
    hour,
    GROUPING_ID(year, quarter, month, full_date, day_of_week_iso, time_of_day, hour, is_weekend) AS grouping_id,
    COUNT(*)                                                                AS event_count,
    COUNT(*) FILTER (WHERE passenger_count >= 0)                            AS passenger_valid_events,
    COALESCE(SUM(passenger_count) FILTER (WHERE passenger_count >= 0), 0)   AS recorded_passengers,
    COUNT(*) FILTER (WHERE passenger_count IS NULL)                         AS missing_passenger_events,
    COUNT(total_amount_usd)                                                 AS total_amount_nonnull_events,
    SUM(total_amount_usd)                                                   AS total_amount_sum
FROM events
GROUP BY
    event_role,
    ROLLUP (year, quarter, month, full_date),
    GROUPING SETS (
        (time_of_day, hour, is_weekend),
        (time_of_day, day_of_week_iso, day_name),
        (time_of_day, is_weekend),
        (hour, is_weekend),
        (day_of_week_iso, day_name),
        ()
    );

-- ------------------------------------------------------------------------------
-- CUBE 3: olap.cube_passenger_rate
-- Phục vụ: BR-05 (Nhóm hành khách x Loại cước x Khoảng cách) &
--          AR-01 (Tỷ lệ Tip trung bình thẻ & Tốc độ trung bình theo RateCode).
-- ------------------------------------------------------------------------------
CREATE OR REPLACE TABLE olap.cube_passenger_rate AS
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
    FROM dds.Fact_Taxi_Trip f
    JOIN dds.Dim_Date           d ON f.PickupDateKey     = d.DateKey
    JOIN dds.Dim_Location       l ON f.PickupLocationKey = l.LocationKey
    JOIN dds.Dim_PassengerGroup g ON f.PassengerGroupKey = g.PassengerGroupKey
    JOIN dds.Dim_RateCode       r ON f.RateCodeKey       = r.RateCodeKey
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
    CUBE (passenger_group_name, rate_code_name, trip_distance_bucket);

-- ------------------------------------------------------------------------------
-- BẢNG TỔNG HỢP CHUYÊN DỤNG CHO BR-02 (Giờ & Ngày x Khu vực x Vendor)
-- ------------------------------------------------------------------------------
-- 4a. Doanh thu theo Tháng x Khu vực (Borough/Zone) x Vendor x Giờ trong ngày
CREATE OR REPLACE TABLE olap.agg_revenue_location_vendor_hourly AS
SELECT
    d.Year                                                  AS year,
    d.Month                                                 AS month,
    l.Borough                                               AS pickup_borough,
    l.LocationID                                            AS pickup_location_id,
    l.Zone                                                  AS pickup_zone,
    v.VendorAbbreviation                                    AS vendor_abbr,
    t.TimeOfDay                                             AS time_of_day,
    t.Hour                                                  AS hour,
    COUNT(*)                                                AS trip_count,
    COUNT(f.total_amount_usd)                               AS total_amount_nonnull_trips,
    SUM(f.total_amount_usd)                                 AS total_amount_sum,
    COALESCE(SUM(f.total_amount_usd) FILTER (WHERE f.total_amount_usd > 0), 0) AS gross_total_amount_sum,
    SUM(f.fare_amount_usd)                                  AS fare_amount_sum
FROM dds.Fact_Taxi_Trip f
JOIN dds.Dim_Date     d ON f.PickupDateKey     = d.DateKey
JOIN dds.Dim_Time     t ON f.PickupTimeKey     = t.TimeKey
JOIN dds.Dim_Location l ON f.PickupLocationKey = l.LocationKey
JOIN dds.Dim_Vendor   v ON f.VendorKey         = v.VendorKey
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8;

-- 4b. Doanh thu, Số chuyến & Hành khách theo từng Ngày cụ thể x Quận (Borough) x Vendor
CREATE OR REPLACE TABLE olap.agg_revenue_daily_borough_vendor AS
SELECT
    d.Year                                                  AS year,
    d.Month                                                 AS month,
    d.FullDate                                              AS full_date,
    l.Borough                                               AS pickup_borough,
    v.VendorAbbreviation                                    AS vendor_abbr,
    COUNT(*)                                                AS trip_count,
    COUNT(*) FILTER (WHERE f.passenger_count >= 0)          AS passenger_valid_trips,
    COALESCE(SUM(f.passenger_count) FILTER (WHERE f.passenger_count >= 0), 0) AS recorded_passengers,
    COUNT(*) FILTER (WHERE f.passenger_count IS NULL)       AS missing_passenger_trips,
    COUNT(f.total_amount_usd)                               AS total_amount_nonnull_trips,
    SUM(f.total_amount_usd)                                 AS total_amount_sum,
    COALESCE(SUM(f.total_amount_usd) FILTER (WHERE f.total_amount_usd > 0), 0) AS gross_total_amount_sum,
    SUM(f.fare_amount_usd)                                  AS fare_amount_sum
FROM dds.Fact_Taxi_Trip f
JOIN dds.Dim_Date     d ON f.PickupDateKey     = d.DateKey
JOIN dds.Dim_Location l ON f.PickupLocationKey = l.LocationKey
JOIN dds.Dim_Vendor   v ON f.VendorKey         = v.VendorKey
GROUP BY 1, 2, 3, 4, 5;

-- ------------------------------------------------------------------------------
-- BẢNG TỔNG HỢP BỔ TRỢ CHO POWER BI: Tuyến đường Top N & Bản đồ Không gian GIS
-- ------------------------------------------------------------------------------
CREATE OR REPLACE TABLE olap.agg_routes_monthly AS
SELECT
    d.Year              AS year,
    d.Month             AS month,
    lp.LocationID       AS pickup_location_id,
    lp.Borough          AS pickup_borough,
    lp.Zone             AS pickup_zone,
    ld.LocationID       AS dropoff_location_id,
    ld.Borough          AS dropoff_borough,
    ld.Zone             AS dropoff_zone,
    COUNT(*)            AS route_trip_count,
    COUNT(f.total_amount_usd) AS total_amount_nonnull_trips,
    SUM(f.total_amount_usd)   AS route_total_revenue
FROM dds.Fact_Taxi_Trip f
JOIN dds.Dim_Date     d  ON f.PickupDateKey      = d.DateKey
JOIN dds.Dim_Location lp ON f.PickupLocationKey  = lp.LocationKey
JOIN dds.Dim_Location ld ON f.DropoffLocationKey = ld.LocationKey
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8;

CREATE OR REPLACE TABLE olap.agg_zone_spatial AS
WITH pu AS (
    SELECT d.Year AS year, d.Month AS month, f.PickupLocationKey AS LocationKey,
           COUNT(*) AS pickup_count, SUM(f.total_amount_usd) AS pickup_revenue
    FROM dds.Fact_Taxi_Trip f
    JOIN dds.Dim_Date d ON f.PickupDateKey = d.DateKey
    GROUP BY 1, 2, 3
),
do_agg AS (
    SELECT d.Year AS year, d.Month AS month, f.DropoffLocationKey AS LocationKey,
           COUNT(*) AS dropoff_count
    FROM dds.Fact_Taxi_Trip f
    JOIN dds.Dim_Date d ON f.DropoffDateKey = d.DateKey
    GROUP BY 1, 2, 3
)
SELECT
    COALESCE(pu.year, do_agg.year)   AS year,
    COALESCE(pu.month, do_agg.month) AS month,
    l.LocationID,
    l.Borough,
    l.Zone,
    l.HasPolygonGeometry,
    COALESCE(pu.pickup_count, 0)     AS pickup_count,
    COALESCE(do_agg.dropoff_count, 0) AS dropoff_count,
    COALESCE(pu.pickup_revenue, 0.0) AS pickup_revenue
FROM pu
FULL OUTER JOIN do_agg
  ON pu.year = do_agg.year AND pu.month = do_agg.month AND pu.LocationKey = do_agg.LocationKey
JOIN dds.Dim_Location l
  ON l.LocationKey = COALESCE(pu.LocationKey, do_agg.LocationKey);
