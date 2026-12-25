-- ==============================================================================
-- Script: verify_dds_integrity.sql (DuckDB)
-- Mô tả: Bộ kiểm thử toàn vẹn dữ liệu tầng DDS (26 bài test tự động):
--        • Test 1      : TripKey duy nhất & không NULL
--        • Test 2.1–2.10: Toàn vẹn tham chiếu ĐẦY ĐỦ 10 Khóa ngoại
--        • Test 3      : Đầy đủ bản ghi mặc định Unknown (-1) trên cả 7 Dim
--        • Test 4.1–4.3: Tính nhất quán logic của is_valid_for_kpi,
--                        is_tip_eligible, is_speed_eligible
--        • Test 5      : Nhất quán HasPolygonGeometry <=> GeometryGeoJSON IS NOT NULL
--        • Test 6.1–6.10: Phân phối 10 khóa ngoại trên Fact khớp Staging
-- Đầu ra: Bảng kết quả (test_id, test_name, violation_count, status).
-- ==============================================================================

WITH checks AS (
    -- Test 1: Khóa chính TripKey duy nhất và không NULL
    SELECT
        'T01' AS test_id,
        'TripKey unique and NOT NULL' AS test_name,
        (COUNT(*) - COUNT(DISTINCT TripKey)) + COUNT(*) FILTER (WHERE TripKey IS NULL) AS violation_count
    FROM dds.Fact_Taxi_Trip

    UNION ALL
    -- Test 2.1: FK PickupDateKey -> Dim_Date
    SELECT 'T02.1', 'FK PickupDateKey -> Dim_Date', COUNT(*)
    FROM dds.Fact_Taxi_Trip f
    LEFT JOIN dds.Dim_Date d ON f.PickupDateKey = d.DateKey
    WHERE d.DateKey IS NULL

    UNION ALL
    -- Test 2.2: FK DropoffDateKey -> Dim_Date
    SELECT 'T02.2', 'FK DropoffDateKey -> Dim_Date', COUNT(*)
    FROM dds.Fact_Taxi_Trip f
    LEFT JOIN dds.Dim_Date d ON f.DropoffDateKey = d.DateKey
    WHERE d.DateKey IS NULL

    UNION ALL
    -- Test 2.3: FK PickupTimeKey -> Dim_Time
    SELECT 'T02.3', 'FK PickupTimeKey -> Dim_Time', COUNT(*)
    FROM dds.Fact_Taxi_Trip f
    LEFT JOIN dds.Dim_Time t ON f.PickupTimeKey = t.TimeKey
    WHERE t.TimeKey IS NULL

    UNION ALL
    -- Test 2.4: FK DropoffTimeKey -> Dim_Time
    SELECT 'T02.4', 'FK DropoffTimeKey -> Dim_Time', COUNT(*)
    FROM dds.Fact_Taxi_Trip f
    LEFT JOIN dds.Dim_Time t ON f.DropoffTimeKey = t.TimeKey
    WHERE t.TimeKey IS NULL

    UNION ALL
    -- Test 2.5: FK PickupLocationKey -> Dim_Location
    SELECT 'T02.5', 'FK PickupLocationKey -> Dim_Location', COUNT(*)
    FROM dds.Fact_Taxi_Trip f
    LEFT JOIN dds.Dim_Location l ON f.PickupLocationKey = l.LocationKey
    WHERE l.LocationKey IS NULL

    UNION ALL
    -- Test 2.6: FK DropoffLocationKey -> Dim_Location
    SELECT 'T02.6', 'FK DropoffLocationKey -> Dim_Location', COUNT(*)
    FROM dds.Fact_Taxi_Trip f
    LEFT JOIN dds.Dim_Location l ON f.DropoffLocationKey = l.LocationKey
    WHERE l.LocationKey IS NULL

    UNION ALL
    -- Test 2.7: FK VendorKey -> Dim_Vendor
    SELECT 'T02.7', 'FK VendorKey -> Dim_Vendor', COUNT(*)
    FROM dds.Fact_Taxi_Trip f
    LEFT JOIN dds.Dim_Vendor v ON f.VendorKey = v.VendorKey
    WHERE v.VendorKey IS NULL

    UNION ALL
    -- Test 2.8: FK PaymentTypeKey -> Dim_PaymentType
    SELECT 'T02.8', 'FK PaymentTypeKey -> Dim_PaymentType', COUNT(*)
    FROM dds.Fact_Taxi_Trip f
    LEFT JOIN dds.Dim_PaymentType p ON f.PaymentTypeKey = p.PaymentTypeKey
    WHERE p.PaymentTypeKey IS NULL

    UNION ALL
    -- Test 2.9: FK RateCodeKey -> Dim_RateCode
    SELECT 'T02.9', 'FK RateCodeKey -> Dim_RateCode', COUNT(*)
    FROM dds.Fact_Taxi_Trip f
    LEFT JOIN dds.Dim_RateCode r ON f.RateCodeKey = r.RateCodeKey
    WHERE r.RateCodeKey IS NULL

    UNION ALL
    -- Test 2.10: FK PassengerGroupKey -> Dim_PassengerGroup
    SELECT 'T02.10', 'FK PassengerGroupKey -> Dim_PassengerGroup', COUNT(*)
    FROM dds.Fact_Taxi_Trip f
    LEFT JOIN dds.Dim_PassengerGroup g ON f.PassengerGroupKey = g.PassengerGroupKey
    WHERE g.PassengerGroupKey IS NULL

    UNION ALL
    -- Test 3: Đầy đủ 7 bản ghi mặc định Unknown (-1) trên cả 7 bảng Dimension
    SELECT
        'T03',
        'All 7 Dimensions contain Unknown (-1) sentinel',
        7 - (
            (SELECT COUNT(*) FROM dds.Dim_Date           WHERE DateKey = -1) +
            (SELECT COUNT(*) FROM dds.Dim_Time           WHERE TimeKey = -1 AND Hour = -1) +
            (SELECT COUNT(*) FROM dds.Dim_Location       WHERE LocationKey = -1) +
            (SELECT COUNT(*) FROM dds.Dim_Vendor         WHERE VendorKey = -1) +
            (SELECT COUNT(*) FROM dds.Dim_PaymentType    WHERE PaymentTypeKey = -1) +
            (SELECT COUNT(*) FROM dds.Dim_RateCode       WHERE RateCodeKey = -1) +
            (SELECT COUNT(*) FROM dds.Dim_PassengerGroup WHERE PassengerGroupKey = -1)
        )

    UNION ALL
    -- Test 4.1: Tính nhất quán của cờ is_valid_for_kpi
    -- Kiểm hai chiều: cờ phải bằng đúng kết quả tính lại (bắt cả trường hợp cờ bị gán FALSE hàng loạt)
    SELECT 'T04.1', 'is_valid_for_kpi equals recomputed rule (money, distance, duration, A01, F04)', COUNT(*)
    FROM dds.Fact_Taxi_Trip
    WHERE is_valid_for_kpi IS DISTINCT FROM COALESCE(
        total_amount_usd > 0 AND trip_distance_miles > 0 AND duration_seconds > 0
        AND speed_mph <= (SELECT COALESCE(MAX(threshold_value) FILTER (WHERE is_enabled), 'infinity'::DOUBLE) FROM etl.dq_rules WHERE rule_code = 'A01_SPEED_OVER_80_MPH')
        AND total_amount_usd <= (SELECT COALESCE(MAX(threshold_value) FILTER (WHERE is_enabled), 'infinity'::DOUBLE) FROM etl.dq_rules WHERE rule_code = 'F04_EXTREME_TOTAL'), FALSE)

    UNION ALL
    SELECT 'T04.2', 'is_tip_eligible equals recomputed rule (Credit Card, fare > 0, tip >= 0)', COUNT(*)
    FROM dds.Fact_Taxi_Trip f
    JOIN dds.Dim_PaymentType p ON f.PaymentTypeKey = p.PaymentTypeKey
    WHERE f.is_tip_eligible IS DISTINCT FROM COALESCE(
        p.PaymentTypeID = 1 AND f.fare_amount_usd > 0 AND f.tip_amount_usd >= 0, FALSE)

    UNION ALL
    SELECT 'T04.3', 'is_speed_eligible equals recomputed rule (distance, duration, A01)', COUNT(*)
    FROM dds.Fact_Taxi_Trip
    WHERE is_speed_eligible IS DISTINCT FROM COALESCE(
        trip_distance_miles > 0 AND duration_seconds > 0
        AND speed_mph <= (SELECT COALESCE(MAX(threshold_value) FILTER (WHERE is_enabled), 'infinity'::DOUBLE) FROM etl.dq_rules WHERE rule_code = 'A01_SPEED_OVER_80_MPH'), FALSE)

    UNION ALL
    -- Test 5: Nhất quán giữa cờ HasPolygonGeometry và cột GeometryGeoJSON trong Dim_Location
    SELECT 'T05', 'Dim_Location HasPolygonGeometry matches GeometryGeoJSON IS NOT NULL', COUNT(*)
    FROM dds.Dim_Location
    WHERE HasPolygonGeometry <> (GeometryGeoJSON IS NOT NULL)

    -- Test 6.1–6.10: Phân phối từng khóa ngoại trên Fact phải trùng phân phối tính lại từ Staging.
    -- Ngày và giờ tính trực tiếp từ timestamp, nên ngày nằm ngoài Dim_Date (rơi về -1) cũng bị phát hiện.
    UNION ALL
    SELECT 'T06.1', 'PickupDateKey distribution matches Stage', COALESCE(SUM(ABS(COALESCE(e.n, 0) - COALESCE(a.n, 0))), 0)
    FROM (SELECT COALESCE(CAST(strftime(pickup_datetime, '%Y%m%d') AS INTEGER), -1) AS k, COUNT(*) AS n FROM stage.yellow_tripdata GROUP BY 1) e
    FULL JOIN (SELECT PickupDateKey AS k, COUNT(*) AS n FROM dds.Fact_Taxi_Trip GROUP BY 1) a USING (k)

    UNION ALL
    SELECT 'T06.2', 'DropoffDateKey distribution matches Stage', COALESCE(SUM(ABS(COALESCE(e.n, 0) - COALESCE(a.n, 0))), 0)
    FROM (SELECT COALESCE(CAST(strftime(dropoff_datetime, '%Y%m%d') AS INTEGER), -1) AS k, COUNT(*) AS n FROM stage.yellow_tripdata GROUP BY 1) e
    FULL JOIN (SELECT DropoffDateKey AS k, COUNT(*) AS n FROM dds.Fact_Taxi_Trip GROUP BY 1) a USING (k)

    UNION ALL
    SELECT 'T06.3', 'PickupTimeKey distribution matches Stage', COALESCE(SUM(ABS(COALESCE(e.n, 0) - COALESCE(a.n, 0))), 0)
    FROM (SELECT COALESCE(CAST(EXTRACT(HOUR FROM pickup_datetime) * 100 + EXTRACT(MINUTE FROM pickup_datetime) AS INTEGER), -1) AS k, COUNT(*) AS n FROM stage.yellow_tripdata GROUP BY 1) e
    FULL JOIN (SELECT PickupTimeKey AS k, COUNT(*) AS n FROM dds.Fact_Taxi_Trip GROUP BY 1) a USING (k)

    UNION ALL
    SELECT 'T06.4', 'DropoffTimeKey distribution matches Stage', COALESCE(SUM(ABS(COALESCE(e.n, 0) - COALESCE(a.n, 0))), 0)
    FROM (SELECT COALESCE(CAST(EXTRACT(HOUR FROM dropoff_datetime) * 100 + EXTRACT(MINUTE FROM dropoff_datetime) AS INTEGER), -1) AS k, COUNT(*) AS n FROM stage.yellow_tripdata GROUP BY 1) e
    FULL JOIN (SELECT DropoffTimeKey AS k, COUNT(*) AS n FROM dds.Fact_Taxi_Trip GROUP BY 1) a USING (k)

    UNION ALL
    SELECT 'T06.5', 'PickupLocationKey distribution matches Stage', COALESCE(SUM(ABS(COALESCE(e.n, 0) - COALESCE(a.n, 0))), 0)
    FROM (SELECT COALESCE(d.LocationKey, -1) AS k, SUM(s.n) AS n FROM (SELECT pickup_location_id AS v, COUNT(*) AS n FROM stage.yellow_tripdata GROUP BY 1) s LEFT JOIN dds.Dim_Location d ON d.LocationID = s.v GROUP BY 1) e
    FULL JOIN (SELECT PickupLocationKey AS k, COUNT(*) AS n FROM dds.Fact_Taxi_Trip GROUP BY 1) a USING (k)

    UNION ALL
    SELECT 'T06.6', 'DropoffLocationKey distribution matches Stage', COALESCE(SUM(ABS(COALESCE(e.n, 0) - COALESCE(a.n, 0))), 0)
    FROM (SELECT COALESCE(d.LocationKey, -1) AS k, SUM(s.n) AS n FROM (SELECT dropoff_location_id AS v, COUNT(*) AS n FROM stage.yellow_tripdata GROUP BY 1) s LEFT JOIN dds.Dim_Location d ON d.LocationID = s.v GROUP BY 1) e
    FULL JOIN (SELECT DropoffLocationKey AS k, COUNT(*) AS n FROM dds.Fact_Taxi_Trip GROUP BY 1) a USING (k)

    UNION ALL
    SELECT 'T06.7', 'VendorKey distribution matches Stage', COALESCE(SUM(ABS(COALESCE(e.n, 0) - COALESCE(a.n, 0))), 0)
    FROM (SELECT COALESCE(d.VendorKey, -1) AS k, SUM(s.n) AS n FROM (SELECT vendor_id AS v, COUNT(*) AS n FROM stage.yellow_tripdata GROUP BY 1) s LEFT JOIN dds.Dim_Vendor d ON d.VendorID = s.v GROUP BY 1) e
    FULL JOIN (SELECT VendorKey AS k, COUNT(*) AS n FROM dds.Fact_Taxi_Trip GROUP BY 1) a USING (k)

    UNION ALL
    SELECT 'T06.8', 'PaymentTypeKey distribution matches Stage', COALESCE(SUM(ABS(COALESCE(e.n, 0) - COALESCE(a.n, 0))), 0)
    FROM (SELECT COALESCE(d.PaymentTypeKey, -1) AS k, SUM(s.n) AS n FROM (SELECT payment_type AS v, COUNT(*) AS n FROM stage.yellow_tripdata GROUP BY 1) s LEFT JOIN dds.Dim_PaymentType d ON d.PaymentTypeID = s.v GROUP BY 1) e
    FULL JOIN (SELECT PaymentTypeKey AS k, COUNT(*) AS n FROM dds.Fact_Taxi_Trip GROUP BY 1) a USING (k)

    UNION ALL
    SELECT 'T06.9', 'RateCodeKey distribution matches Stage', COALESCE(SUM(ABS(COALESCE(e.n, 0) - COALESCE(a.n, 0))), 0)
    FROM (SELECT COALESCE(d.RateCodeKey, -1) AS k, SUM(s.n) AS n FROM (SELECT rate_code_id AS v, COUNT(*) AS n FROM stage.yellow_tripdata GROUP BY 1) s LEFT JOIN dds.Dim_RateCode d ON d.RateCodeID = s.v GROUP BY 1) e
    FULL JOIN (SELECT RateCodeKey AS k, COUNT(*) AS n FROM dds.Fact_Taxi_Trip GROUP BY 1) a USING (k)

    UNION ALL
    SELECT 'T06.10', 'PassengerGroupKey distribution matches Stage', COALESCE(SUM(ABS(COALESCE(e.n, 0) - COALESCE(a.n, 0))), 0)
    FROM (SELECT COALESCE(d.PassengerGroupKey, -1) AS k, SUM(s.n) AS n FROM (SELECT CASE WHEN passenger_count IS NULL THEN 'missing' WHEN passenger_count = 0 THEN 'zero_or_unspecified' WHEN passenger_count = 1 THEN 'solo' WHEN passenger_count BETWEEN 2 AND 4 THEN 'group_2_4' WHEN passenger_count BETWEEN 5 AND 6 THEN 'group_5_plus' ELSE 'out_of_range' END AS v, COUNT(*) AS n FROM stage.yellow_tripdata GROUP BY 1) s LEFT JOIN dds.Dim_PassengerGroup d ON d.GroupCode = s.v GROUP BY 1) e
    FULL JOIN (SELECT PassengerGroupKey AS k, COUNT(*) AS n FROM dds.Fact_Taxi_Trip GROUP BY 1) a USING (k)
)
SELECT
    test_id,
    test_name,
    violation_count,
    CASE WHEN violation_count = 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM checks
ORDER BY test_id;
