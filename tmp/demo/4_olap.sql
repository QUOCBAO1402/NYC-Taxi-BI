-- Ban rut gon; ban day du 9 cau nam o olap/queries/01_olap_operations_demo.sql

-- @ 1. ROLL-UP: gom tháng thành quý
SELECT year AS nam, quarter AS quy, trip_count AS so_chuyen, ROUND(total_amount_sum, 2) AS doanh_thu
FROM olap.cube_trip_revenue
WHERE date_level = 'Quarter' AND location_level = 'All' AND vendor_abbr = 'ALL' AND payment_type_name = 'ALL'
ORDER BY year, quarter;

-- @ 2. DRILL-DOWN: mở tháng 5/2025 ra từng ngày (7 ngày đầu)
SELECT full_date AS ngay, event_count AS so_chuyen, ROUND(total_amount_sum, 2) AS doanh_thu
FROM olap.cube_pickup_dropoff_time
WHERE event_role = 'Pickup' AND date_level = 'Day' AND year = 2025 AND month = 5
  AND day_of_week_iso IS NULL AND day_type = 'ALL' AND time_of_day = 'ALL' AND hour IS NULL
ORDER BY full_date LIMIT 7;

-- @ 3. SLICE: một điều kiện, quận = Manhattan (6 tháng đầu 2025)
SELECT year AS nam, month AS thang, pickup_borough AS quan_don, trip_count AS so_chuyen, ROUND(total_amount_sum, 2) AS doanh_thu
FROM olap.cube_trip_revenue
WHERE date_level = 'Month' AND location_level = 'Borough' AND pickup_borough = 'Manhattan'
  AND vendor_abbr = 'ALL' AND payment_type_name = 'ALL' AND year = 2025
ORDER BY month LIMIT 6;

-- @ 4. DICE: nhiều điều kiện cùng lúc (tháng 1/2025, 2 quận, 2 hãng, 2 cách trả tiền)
SELECT month AS thang, pickup_borough AS quan_don, vendor_abbr AS hang, payment_type_name AS thanh_toan,
       trip_count AS so_chuyen, ROUND(total_amount_sum, 2) AS doanh_thu
FROM olap.cube_trip_revenue
WHERE date_level = 'Month' AND location_level = 'Borough' AND year = 2025 AND month = 1
  AND pickup_borough IN ('Manhattan', 'Queens')
  AND vendor_abbr IN ('CMT', 'VTS / Curb')
  AND payment_type_name IN ('Credit card', 'Cash')
ORDER BY pickup_borough, vendor_abbr, payment_type_name;

-- @ 5. PIVOT: xoay quý thành cột (năm 2025, USD)
SELECT pickup_borough AS quan_don,
       ROUND(SUM(CASE WHEN quarter = 1 THEN total_amount_sum ELSE 0 END), 0) AS q1,
       ROUND(SUM(CASE WHEN quarter = 2 THEN total_amount_sum ELSE 0 END), 0) AS q2,
       ROUND(SUM(CASE WHEN quarter = 3 THEN total_amount_sum ELSE 0 END), 0) AS q3,
       ROUND(SUM(CASE WHEN quarter = 4 THEN total_amount_sum ELSE 0 END), 0) AS q4,
       ROUND(SUM(total_amount_sum), 0) AS ca_nam
FROM olap.cube_trip_revenue
WHERE date_level = 'Quarter' AND location_level = 'Borough' AND year = 2025
  AND vendor_abbr = 'ALL' AND payment_type_name = 'ALL'
GROUP BY pickup_borough ORDER BY ca_nam DESC;
