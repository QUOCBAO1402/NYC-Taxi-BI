-- ==============================================================================
-- Script: verify_dds_integrity.sql (DuckDB)
-- Mô tả: Bộ kiểm thử toàn vẹn dữ liệu tầng DDS (16 bài test tự động):
--        • Test 1      : TripKey duy nhất & không NULL
--        • Test 2.1–2.10: Toàn vẹn tham chiếu ĐẦY ĐỦ 10 Khóa ngoại
--        • Test 3      : Đầy đủ bản ghi mặc định Unknown (-1) trên cả 7 Dim
--        • Test 4.1–4.3: Tính nhất quán logic của is_valid_for_kpi,
--                        is_tip_eligible, is_speed_eligible
--        • Test 5      : Nhất quán HasPolygonGeometry <=> GeometryGeoJSON IS NOT NULL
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
    SELECT 'T04.1', 'is_valid_for_kpi rows obey positive money/distance/duration & <=80 mph', COUNT(*)
    FROM dds.Fact_Taxi_Trip
    WHERE is_valid_for_kpi
      AND (
          total_amount_usd IS NULL OR total_amount_usd <= 0
          OR trip_distance_miles IS NULL OR trip_distance_miles <= 0
          OR duration_seconds IS NULL OR duration_seconds <= 0
          OR speed_mph IS NULL OR speed_mph > 80.0
      )

    UNION ALL
    -- Test 4.2: Tính nhất quán của cờ is_tip_eligible (chỉ thẻ tín dụng PaymentTypeID = 1)
    SELECT 'T04.2', 'is_tip_eligible rows are Credit Card with fare>0 & tip>=0', COUNT(*)
    FROM dds.Fact_Taxi_Trip f
    JOIN dds.Dim_PaymentType p ON f.PaymentTypeKey = p.PaymentTypeKey
    WHERE f.is_tip_eligible
      AND (p.PaymentTypeID <> 1 OR f.fare_amount_usd IS NULL OR f.fare_amount_usd <= 0 OR f.tip_amount_usd IS NULL OR f.tip_amount_usd < 0)

    UNION ALL
    -- Test 4.3: Tính nhất quán của cờ is_speed_eligible
    SELECT 'T04.3', 'is_speed_eligible rows have distance>0, duration>0 & speed<=80 mph', COUNT(*)
    FROM dds.Fact_Taxi_Trip
    WHERE is_speed_eligible
      AND (
          trip_distance_miles IS NULL OR trip_distance_miles <= 0
          OR duration_seconds IS NULL OR duration_seconds <= 0
          OR speed_mph IS NULL OR speed_mph > 80.0
      )

    UNION ALL
    -- Test 5: Nhất quán giữa cờ HasPolygonGeometry và cột GeometryGeoJSON trong Dim_Location
    SELECT 'T05', 'Dim_Location HasPolygonGeometry matches GeometryGeoJSON IS NOT NULL', COUNT(*)
    FROM dds.Dim_Location
    WHERE HasPolygonGeometry <> (GeometryGeoJSON IS NOT NULL)
)
SELECT
    test_id,
    test_name,
    violation_count,
    CASE WHEN violation_count = 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM checks
ORDER BY test_id;
