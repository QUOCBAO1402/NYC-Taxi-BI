-- @ 1. Khối OLAP nhỏ hơn Fact bao nhiêu lần?
SELECT (SELECT COUNT(*) FROM dds.Fact_Taxi_Trip)      AS so_dong_fact,
       (SELECT COUNT(*) FROM olap.cube_trip_revenue)  AS so_dong_cube,
       ROUND((SELECT COUNT(*) FROM dds.Fact_Taxi_Trip) * 1.0 / (SELECT COUNT(*) FROM olap.cube_trip_revenue), 0) AS nho_hon_bao_nhieu_lan;

-- @ 2. Khối đã có sẵn tổng ở mọi mức thời gian và địa điểm
SELECT date_level, location_level, COUNT(*) AS so_dong
FROM olap.cube_trip_revenue
GROUP BY date_level, location_level
ORDER BY date_level, location_level;

-- @ 3. Doanh thu từng năm: cộng từ Fact
SELECT d.Year AS nam, COUNT(*) AS so_chuyen, ROUND(SUM(f.total_amount_usd), 2) AS doanh_thu
FROM dds.Fact_Taxi_Trip f JOIN dds.Dim_Date d ON f.PickupDateKey = d.DateKey
GROUP BY d.Year ORDER BY d.Year;

-- @ 4. Cùng câu hỏi đó: tra từ khối OLAP
SELECT year AS nam, trip_count AS so_chuyen, ROUND(total_amount_sum, 2) AS doanh_thu
FROM olap.cube_trip_revenue
WHERE date_level = 'Year' AND location_level = 'All' AND vendor_abbr = 'ALL' AND payment_type_name = 'ALL'
ORDER BY year;
