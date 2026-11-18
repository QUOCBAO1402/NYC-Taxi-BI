-- ==============================================================================
-- Script: 01_create_indexes.sql
-- Mô tả: Khởi tạo các chỉ mục (Indexes) trên tầng DDS nhằm tối ưu hiệu năng
--        truy vấn cho các phép JOIN, lọc theo thời gian, vị trí và tổng hợp OLAP.
-- Mục tiêu: Đáp ứng tốc độ truy vấn phân tích trên tập dữ liệu ~90 triệu dòng.
-- Schema: dds
-- ==============================================================================

USE NYC_Taxi_DW;
GO

PRINT 'Bắt đầu tạo các chỉ mục Nonclustered trên bảng Fact dds.Fact_Taxi_Trip...';

-- 1. Chỉ mục theo Ngày đón và Vùng đón (Hỗ trợ Yêu cầu 1, 2, 4, 6)
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_Fact_PickupDate_Location' AND object_id = OBJECT_ID('dds.Fact_Taxi_Trip'))
BEGIN
    CREATE NONCLUSTERED INDEX IX_Fact_PickupDate_Location
    ON dds.Fact_Taxi_Trip (PickupDateKey, PickupLocationKey)
    INCLUDE (fare_amount_usd, total_amount_usd, passenger_count, trip_distance_miles);
    PRINT 'Đã tạo chỉ mục IX_Fact_PickupDate_Location.';
END
GO

-- 2. Chỉ mục theo Ngày trả và Vùng trả (Hỗ trợ Yêu cầu 4, 6)
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_Fact_DropoffDate_Location' AND object_id = OBJECT_ID('dds.Fact_Taxi_Trip'))
BEGIN
    CREATE NONCLUSTERED INDEX IX_Fact_DropoffDate_Location
    ON dds.Fact_Taxi_Trip (DropoffDateKey, DropoffLocationKey)
    INCLUDE (fare_amount_usd, total_amount_usd);
    PRINT 'Đã tạo chỉ mục IX_Fact_DropoffDate_Location.';
END
GO

-- 3. Chỉ mục theo Giờ đón (Hỗ trợ Yêu cầu 4: Phân tích khung giờ cao điểm)
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_Fact_PickupTime' AND object_id = OBJECT_ID('dds.Fact_Taxi_Trip'))
BEGIN
    CREATE NONCLUSTERED INDEX IX_Fact_PickupTime
    ON dds.Fact_Taxi_Trip (PickupTimeKey)
    INCLUDE (PickupDateKey, total_amount_usd);
    PRINT 'Đã tạo chỉ mục IX_Fact_PickupTime.';
END
GO

-- 4. Chỉ mục theo Nhà cung cấp và Ngày (Hỗ trợ Yêu cầu 2: Doanh thu theo Vendor)
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_Fact_Vendor_Date' AND object_id = OBJECT_ID('dds.Fact_Taxi_Trip'))
BEGIN
    CREATE NONCLUSTERED INDEX IX_Fact_Vendor_Date
    ON dds.Fact_Taxi_Trip (VendorKey, PickupDateKey)
    INCLUDE (fare_amount_usd, total_amount_usd);
    PRINT 'Đã tạo chỉ mục IX_Fact_Vendor_Date.';
END
GO

-- 5. Chỉ mục theo Hình thức thanh toán (Hỗ trợ Yêu cầu 3 & Yêu cầu Nâng cao 1: % Tip thẻ)
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_Fact_PaymentType' AND object_id = OBJECT_ID('dds.Fact_Taxi_Trip'))
BEGIN
    CREATE NONCLUSTERED INDEX IX_Fact_PaymentType
    ON dds.Fact_Taxi_Trip (PaymentTypeKey, PickupDateKey)
    INCLUDE (tip_amount_usd, fare_amount_usd, total_amount_usd);
    PRINT 'Đã tạo chỉ mục IX_Fact_PaymentType.';
END
GO

-- 6. Chỉ mục theo Biểu giá cước (Hỗ trợ Yêu cầu 5 & Yêu cầu Nâng cao 1: Tốc độ theo RateCode)
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_Fact_RateCode' AND object_id = OBJECT_ID('dds.Fact_Taxi_Trip'))
BEGIN
    CREATE NONCLUSTERED INDEX IX_Fact_RateCode
    ON dds.Fact_Taxi_Trip (RateCodeKey)
    INCLUDE (trip_distance_miles, duration_minutes, speed_mph, tip_amount_usd, fare_amount_usd);
    PRINT 'Đã tạo chỉ mục IX_Fact_RateCode.';
END
GO

-- 7. Chỉ mục theo Phân nhóm hành khách (Hỗ trợ Yêu cầu 5)
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_Fact_PassengerGroup' AND object_id = OBJECT_ID('dds.Fact_Taxi_Trip'))
BEGIN
    CREATE NONCLUSTERED INDEX IX_Fact_PassengerGroup
    ON dds.Fact_Taxi_Trip (PassengerGroupKey, RateCodeKey)
    INCLUDE (trip_distance_miles, total_amount_usd);
    PRINT 'Đã tạo chỉ mục IX_Fact_PassengerGroup.';
END
GO

-- 8. TÙY CHỌN NÂNG CAO: Nonclustered Columnstore Index (NCCI)
-- Lưu ý: Chỉ áp dụng trên SQL Server Enterprise/Developer hoặc Azure SQL để tăng tốc độ phân tích 10x-50x.
-- Nếu phiên bản SQL Server hỗ trợ Columnstore, bỏ comment đoạn script dưới đây:
/*
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'NCCI_Fact_Taxi_Trip' AND object_id = OBJECT_ID('dds.Fact_Taxi_Trip'))
BEGIN
    CREATE NONCLUSTERED COLUMNSTORE INDEX NCCI_Fact_Taxi_Trip
    ON dds.Fact_Taxi_Trip (
        PickupDateKey, DropoffDateKey, PickupTimeKey, DropoffTimeKey,
        PickupLocationKey, DropoffLocationKey, VendorKey, PaymentTypeKey, RateCodeKey, PassengerGroupKey,
        passenger_count, trip_distance_miles, fare_amount_usd, extra_usd, mta_tax_usd,
        tip_amount_usd, tolls_amount_usd, improvement_surcharge_usd, congestion_surcharge_usd,
        airport_fee_usd, cbd_congestion_fee_usd, total_amount_usd,
        duration_minutes, speed_mph, is_valid_for_kpi
    );
    PRINT 'Đã tạo chỉ mục Columnstore NCCI_Fact_Taxi_Trip.';
END
*/
GO

PRINT 'Hoàn thành khởi tạo các chỉ mục trên dds.Fact_Taxi_Trip.';
GO
