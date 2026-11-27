-- ==============================================================================
-- Script: 01_olap_operations_demo.sql (DuckDB — Chuẩn Seminar Topic 3)
-- Mô tả: Minh họa đầy đủ 5 phép toán OLAP kinh điển trên tầng olap.cube_*:
--        1. ROLL-UP    (Cuộn chi tiết Tháng -> Quý -> Năm)
--        2. DRILL-DOWN (Khoan sâu từ Quý/Tháng xuống từng Ngày hoặc từng Zone)
--        3. SLICE      (Cắt lát cố định 1 chiều: Quận Manhattan hoặc 1 Vendor)
--        4. DICE       (Lọc đồng thời nhiều chiều: Năm, Quận, Vendor, Thanh toán)
--        5. PIVOT      (Xoay trục: Cách 1 dùng DuckDB PIVOT, Cách 2 dùng CASE WHEN)
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- 1. PHÉP ROLL-UP: Cuộn tổng doanh thu và số chuyến từ mức Tháng lên Quý & Năm
-- ------------------------------------------------------------------------------
-- 1a. Mức Quý
SELECT year, quarter, trip_count, total_amount_sum
FROM olap.cube_trip_revenue
WHERE date_level = 'Quarter'
  AND location_level = 'All'
  AND vendor_abbr = 'ALL'
  AND payment_type_name = 'ALL'
ORDER BY year, quarter;

-- 1b. Mức Năm
SELECT year, trip_count, total_amount_sum
FROM olap.cube_trip_revenue
WHERE date_level = 'Year'
  AND location_level = 'All'
  AND vendor_abbr = 'ALL'
  AND payment_type_name = 'ALL'
ORDER BY year;

-- ------------------------------------------------------------------------------
-- 2. PHÉP DRILL-DOWN: Khoan sâu từ Tháng 05/2025 xuống từng Ngày (Pickup)
-- ------------------------------------------------------------------------------
SELECT year, month, full_date, event_count AS pickup_trips, total_amount_sum
FROM olap.cube_pickup_dropoff_time
WHERE event_role = 'Pickup'
  AND date_level = 'Day'
  AND year = 2025 AND month = 5
  AND day_type = 'ALL' AND time_of_day = 'ALL' AND hour IS NULL
ORDER BY full_date;

-- ------------------------------------------------------------------------------
-- 3. PHÉP SLICE: Cắt lát cố định 1 chiều (Quận Manhattan) theo từng tháng
-- ------------------------------------------------------------------------------
SELECT year, month, pickup_borough, trip_count, total_amount_sum
FROM olap.cube_trip_revenue
WHERE date_level = 'Month'
  AND location_level = 'Borough'
  AND pickup_borough = 'Manhattan'
  AND vendor_abbr = 'ALL'
  AND payment_type_name = 'ALL'
ORDER BY year, month;

-- ------------------------------------------------------------------------------
-- 4. PHÉP DICE: Lọc đồng thời trên 4 chiều (Năm 2025, 2 Quận, 2 Vendor, 2 Thanh toán)
-- ------------------------------------------------------------------------------
SELECT year, month, pickup_borough, vendor_abbr, payment_type_name,
       trip_count, total_amount_sum
FROM olap.cube_trip_revenue
WHERE date_level = 'Month'
  AND location_level = 'Borough'
  AND year = 2025
  AND pickup_borough IN ('Manhattan', 'Queens')
  AND vendor_abbr IN ('CMT', 'VTS / Curb')
  AND payment_type_name IN ('Credit card', 'Cash')
ORDER BY month, pickup_borough, vendor_abbr, payment_type_name;

-- ------------------------------------------------------------------------------
-- 5. PHÉP PIVOT (Xoay trục dữ liệu: Hàng = Borough, Cột = Tháng — phục vụ AR-05b)
-- ------------------------------------------------------------------------------
-- Cách 1: Cú pháp PIVOT gốc của DuckDB (Seminar Topic 3 DuckDB trang 7)
PIVOT (
    SELECT pickup_borough, month, total_amount_sum
    FROM olap.cube_trip_revenue
    WHERE date_level = 'Month'
      AND location_level = 'Borough'
      AND year = 2025
      AND vendor_abbr = 'ALL'
      AND payment_type_name = 'ALL'
)
ON month
USING SUM(total_amount_sum)
GROUP BY pickup_borough
ORDER BY pickup_borough;

-- Cách 2: SQL chuẩn dùng CASE WHEN (tương thích mọi hệ quản trị)
SELECT
    pickup_borough,
    SUM(CASE WHEN quarter = 1 THEN total_amount_sum ELSE 0 END) AS q1_revenue,
    SUM(CASE WHEN quarter = 2 THEN total_amount_sum ELSE 0 END) AS q2_revenue,
    SUM(CASE WHEN quarter = 3 THEN total_amount_sum ELSE 0 END) AS q3_revenue,
    SUM(CASE WHEN quarter = 4 THEN total_amount_sum ELSE 0 END) AS q4_revenue,
    SUM(total_amount_sum)                                       AS total_year_revenue
FROM olap.cube_trip_revenue
WHERE date_level = 'Quarter'
  AND location_level = 'Borough'
  AND year = 2025
  AND vendor_abbr = 'ALL'
  AND payment_type_name = 'ALL'
GROUP BY pickup_borough
ORDER BY total_year_revenue DESC;
