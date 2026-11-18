-- ==============================================================================
-- Script: verify_dds_integrity.sql
-- Mô tả: Bộ kịch bản kiểm thử toàn vẹn dữ liệu (Data Integrity Test Suite)
--        trên mô hình kho dữ liệu đa chiều dds.Fact_Taxi_Trip và 7 Dimensions.
-- Thư mục: tests/data-quality/
-- ==============================================================================

USE NYC_Taxi_DW;
GO

PRINT '==============================================================================';
PRINT 'BẮT ĐẦU KIỂM THỬ TOÀN VẸN DỮ LIỆU TẦNG DDS (REFERENTIAL INTEGRITY CHECKS)';
PRINT '==============================================================================';

DECLARE @FailedChecks INT = 0;
DECLARE @ErrorCount BIGINT = 0;

-- ------------------------------------------------------------------------------
-- TEST 1: Kiểm tra khóa chính TripKey không trùng lặp và không NULL
-- ------------------------------------------------------------------------------
SELECT @ErrorCount = COUNT(*) - COUNT(DISTINCT TripKey)
FROM dds.Fact_Taxi_Trip;

IF @ErrorCount = 0
    PRINT '[PASS] Test 1: TripKey là duy nhất tuyệt đối (Không trùng lặp).';
ELSE
BEGIN
    PRINT '[FAIL] Test 1: Phát hiện ' + CAST(@ErrorCount AS VARCHAR(20)) + ' dòng TripKey bị trùng lặp!';
    SET @FailedChecks = @FailedChecks + 1;
END;

-- ------------------------------------------------------------------------------
-- TEST 2: Kiểm tra toàn vẹn tham chiếu 10 Khóa ngoại (No Orphan Foreign Keys)
-- ------------------------------------------------------------------------------
-- 2.1. PickupDateKey
SELECT @ErrorCount = COUNT(*)
FROM dds.Fact_Taxi_Trip f
LEFT JOIN dds.Dim_Date d ON f.PickupDateKey = d.DateKey
WHERE d.DateKey IS NULL;

IF @ErrorCount = 0
    PRINT '[PASS] Test 2.1: 100% PickupDateKey khớp với Dim_Date.';
ELSE
BEGIN
    PRINT '[FAIL] Test 2.1: Có ' + CAST(@ErrorCount AS VARCHAR(20)) + ' dòng mồ côi PickupDateKey!';
    SET @FailedChecks = @FailedChecks + 1;
END;

-- 2.2. DropoffDateKey
SELECT @ErrorCount = COUNT(*)
FROM dds.Fact_Taxi_Trip f
LEFT JOIN dds.Dim_Date d ON f.DropoffDateKey = d.DateKey
WHERE d.DateKey IS NULL;

IF @ErrorCount = 0
    PRINT '[PASS] Test 2.2: 100% DropoffDateKey khớp với Dim_Date.';
ELSE
BEGIN
    PRINT '[FAIL] Test 2.2: Có ' + CAST(@ErrorCount AS VARCHAR(20)) + ' dòng mồ côi DropoffDateKey!';
    SET @FailedChecks = @FailedChecks + 1;
END;

-- 2.3. PickupLocationKey
SELECT @ErrorCount = COUNT(*)
FROM dds.Fact_Taxi_Trip f
LEFT JOIN dds.Dim_Location l ON f.PickupLocationKey = l.LocationKey
WHERE l.LocationKey IS NULL;

IF @ErrorCount = 0
    PRINT '[PASS] Test 2.3: 100% PickupLocationKey khớp với Dim_Location.';
ELSE
BEGIN
    PRINT '[FAIL] Test 2.3: Có ' + CAST(@ErrorCount AS VARCHAR(20)) + ' dòng mồ côi PickupLocationKey!';
    SET @FailedChecks = @FailedChecks + 1;
END;

-- 2.4. DropoffLocationKey
SELECT @ErrorCount = COUNT(*)
FROM dds.Fact_Taxi_Trip f
LEFT JOIN dds.Dim_Location l ON f.DropoffLocationKey = l.LocationKey
WHERE l.LocationKey IS NULL;

IF @ErrorCount = 0
    PRINT '[PASS] Test 2.4: 100% DropoffLocationKey khớp với Dim_Location.';
ELSE
BEGIN
    PRINT '[FAIL] Test 2.4: Có ' + CAST(@ErrorCount AS VARCHAR(20)) + ' dòng mồ côi DropoffLocationKey!';
    SET @FailedChecks = @FailedChecks + 1;
END;

-- 2.5. VendorKey
SELECT @ErrorCount = COUNT(*)
FROM dds.Fact_Taxi_Trip f
LEFT JOIN dds.Dim_Vendor v ON f.VendorKey = v.VendorKey
WHERE v.VendorKey IS NULL;

IF @ErrorCount = 0
    PRINT '[PASS] Test 2.5: 100% VendorKey khớp với Dim_Vendor.';
ELSE
BEGIN
    PRINT '[FAIL] Test 2.5: Có ' + CAST(@ErrorCount AS VARCHAR(20)) + ' dòng mồ côi VendorKey!';
    SET @FailedChecks = @FailedChecks + 1;
END;

-- 2.6. PaymentTypeKey
SELECT @ErrorCount = COUNT(*)
FROM dds.Fact_Taxi_Trip f
LEFT JOIN dds.Dim_PaymentType p ON f.PaymentTypeKey = p.PaymentTypeKey
WHERE p.PaymentTypeKey IS NULL;

IF @ErrorCount = 0
    PRINT '[PASS] Test 2.6: 100% PaymentTypeKey khớp với Dim_PaymentType.';
ELSE
BEGIN
    PRINT '[FAIL] Test 2.6: Có ' + CAST(@ErrorCount AS VARCHAR(20)) + ' dòng mồ côi PaymentTypeKey!';
    SET @FailedChecks = @FailedChecks + 1;
END;

-- 2.7. RateCodeKey
SELECT @ErrorCount = COUNT(*)
FROM dds.Fact_Taxi_Trip f
LEFT JOIN dds.Dim_RateCode r ON f.RateCodeKey = r.RateCodeKey
WHERE r.RateCodeKey IS NULL;

IF @ErrorCount = 0
    PRINT '[PASS] Test 2.7: 100% RateCodeKey khớp với Dim_RateCode.';
ELSE
BEGIN
    PRINT '[FAIL] Test 2.7: Có ' + CAST(@ErrorCount AS VARCHAR(20)) + ' dòng mồ côi RateCodeKey!';
    SET @FailedChecks = @FailedChecks + 1;
END;

-- 2.8. PassengerGroupKey
SELECT @ErrorCount = COUNT(*)
FROM dds.Fact_Taxi_Trip f
LEFT JOIN dds.Dim_PassengerGroup g ON f.PassengerGroupKey = g.PassengerGroupKey
WHERE g.PassengerGroupKey IS NULL;

IF @ErrorCount = 0
    PRINT '[PASS] Test 2.8: 100% PassengerGroupKey khớp với Dim_PassengerGroup.';
ELSE
BEGIN
    PRINT '[FAIL] Test 2.8: Có ' + CAST(@ErrorCount AS VARCHAR(20)) + ' dòng mồ côi PassengerGroupKey!';
    SET @FailedChecks = @FailedChecks + 1;
END;

-- ------------------------------------------------------------------------------
-- TEST 3: Kiểm tra sự tồn tại của dòng Unknown (-1) ở tất cả các Dimension
-- ------------------------------------------------------------------------------
IF EXISTS (SELECT 1 FROM dds.Dim_Date WHERE DateKey = -1)
   AND EXISTS (SELECT 1 FROM dds.Dim_Time WHERE TimeKey = -1)
   AND EXISTS (SELECT 1 FROM dds.Dim_Location WHERE LocationKey = -1)
   AND EXISTS (SELECT 1 FROM dds.Dim_Vendor WHERE VendorKey = -1)
   AND EXISTS (SELECT 1 FROM dds.Dim_PaymentType WHERE PaymentTypeKey = -1)
   AND EXISTS (SELECT 1 FROM dds.Dim_RateCode WHERE RateCodeKey = -1)
   AND EXISTS (SELECT 1 FROM dds.Dim_PassengerGroup WHERE PassengerGroupKey = -1)
    PRINT '[PASS] Test 3: Đầy đủ bản ghi mặc định Unknown (-1) trên cả 7 bảng Dimension.';
ELSE
BEGIN
    PRINT '[FAIL] Test 3: Thiếu bản ghi mặc định Unknown (-1) ở một số bảng Dimension!';
    SET @FailedChecks = @FailedChecks + 1;
END;

-- ------------------------------------------------------------------------------
-- TEST 4: Kiểm tra tính hợp lệ của các cuốc xe có cờ is_valid_for_kpi = 1
-- ------------------------------------------------------------------------------
SELECT @ErrorCount = COUNT(*)
FROM dds.Fact_Taxi_Trip
WHERE is_valid_for_kpi = 1
  AND (total_amount_usd <= 0 OR trip_distance_miles <= 0 OR duration_seconds <= 0 OR speed_mph > 80);

IF @ErrorCount = 0
    PRINT '[PASS] Test 4: Toàn bộ cuốc xe is_valid_for_kpi = 1 thỏa mãn miền giá trị hợp lệ.';
ELSE
BEGIN
    PRINT '[FAIL] Test 4: Có ' + CAST(@ErrorCount AS VARCHAR(20)) + ' cuốc is_valid_for_kpi = 1 vi phạm điều kiện logic!';
    SET @FailedChecks = @FailedChecks + 1;
END;

-- ------------------------------------------------------------------------------
-- TỔNG KẾT
-- ------------------------------------------------------------------------------
PRINT '==============================================================================';
IF @FailedChecks = 0
    PRINT 'KẾT QUẢ KIỂM THỬ: TẤT CẢ CÁC BÀI TEST ĐÃ ĐẠT (PASS 100%).';
ELSE
    PRINT 'KẾT QUẢ KIỂM THỬ: CÓ ' + CAST(@FailedChecks AS VARCHAR(10)) + ' BÀI TEST BỊ LỖI (FAIL)!';
PRINT '==============================================================================';
GO
