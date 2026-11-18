-- ==============================================================================
-- Script: 03_stg_taxi_zone_lookup.sql
-- Mô tả: Tạo bảng Staging lưu trữ dữ liệu danh mục vùng Taxi NYC
--        nạp từ tệp taxi_zone_lookup_clean.csv (265 dòng).
-- Schema: stg
-- ==============================================================================

USE NYC_Taxi_DW;
GO

IF OBJECT_ID('stg.taxi_zone_lookup', 'U') IS NOT NULL
BEGIN
    DROP TABLE stg.taxi_zone_lookup;
    PRINT 'Đã xóa bảng stg.taxi_zone_lookup cũ.';
END
GO

CREATE TABLE stg.taxi_zone_lookup (
    LocationID                          INT             NULL,
    Borough                             VARCHAR(50)     NULL,
    Zone                                VARCHAR(100)    NULL,
    service_zone                        VARCHAR(50)     NULL,
    stg_loaded_at                       DATETIME2(0)    NOT NULL DEFAULT SYSDATETIME()
);
GO

PRINT 'Đã tạo bảng stg.taxi_zone_lookup thành công.';
GO
