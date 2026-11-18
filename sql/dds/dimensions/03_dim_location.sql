-- ==============================================================================
-- Script: 03_dim_location.sql
-- Mô tả: Tạo bảng Chiều Địa lý Vùng Taxi NYC (dds.Dim_Location)
--        quản lý 265 LocationID, phân cấp Borough -> Zone, cờ hình học polygon
--        và bản ghi mặc định Unknown (-1).
-- Schema: dds
-- ==============================================================================

USE NYC_Taxi_DW;
GO

IF OBJECT_ID('dds.Dim_Location', 'U') IS NOT NULL
BEGIN
    IF OBJECT_ID('dds.FK_Fact_PickupLocation', 'F') IS NOT NULL
        ALTER TABLE dds.Fact_Taxi_Trip DROP CONSTRAINT FK_Fact_PickupLocation;
    IF OBJECT_ID('dds.FK_Fact_DropoffLocation', 'F') IS NOT NULL
        ALTER TABLE dds.Fact_Taxi_Trip DROP CONSTRAINT FK_Fact_DropoffLocation;

    DROP TABLE dds.Dim_Location;
    PRINT 'Đã xóa bảng dds.Dim_Location cũ.';
END
GO

CREATE TABLE dds.Dim_Location (
    LocationKey                         INT IDENTITY(1,1) NOT NULL,
    LocationID                          INT             NOT NULL, -- Mã TLC gốc (1 đến 265, -1: Unknown)
    Borough                             VARCHAR(50)     NOT NULL, -- Manhattan, Brooklyn, Queens, Bronx, Staten Island,...
    Zone                                VARCHAR(100)    NOT NULL, -- Tên vùng cụ thể
    ServiceZone                         VARCHAR(50)     NOT NULL, -- Yellow Zone, Boro Zone, Airports, EWR,...
    HasPolygonGeometry                  BIT             NOT NULL, -- 1: Có polygon (263 zone), 0: Không có (264, 265)
    CONSTRAINT PK_Dim_Location PRIMARY KEY CLUSTERED (LocationKey),
    CONSTRAINT UQ_Dim_Location_LocationID UNIQUE (LocationID)
);
GO

-- Nạp bản ghi mặc định Unknown (-1)
SET IDENTITY_INSERT dds.Dim_Location ON;
INSERT INTO dds.Dim_Location (LocationKey, LocationID, Borough, Zone, ServiceZone, HasPolygonGeometry)
VALUES (-1, -1, 'Unknown', 'Unknown Zone', 'N/A', 0);
SET IDENTITY_INSERT dds.Dim_Location OFF;
GO

-- Nạp dữ liệu từ Staging (hoặc kịch bản seed mồi cho 265 vùng)
-- Lưu ý: Khi chạy pipeline, dữ liệu được MERGE từ stg.taxi_zone_lookup
IF OBJECT_ID('stg.taxi_zone_lookup', 'U') IS NOT NULL AND EXISTS (SELECT 1 FROM stg.taxi_zone_lookup)
BEGIN
    INSERT INTO dds.Dim_Location (LocationID, Borough, Zone, ServiceZone, HasPolygonGeometry)
    SELECT 
        LocationID,
        ISNULL(NULLIF(RTRIM(LTRIM(Borough)), ''), 'Unknown'),
        ISNULL(NULLIF(RTRIM(LTRIM(Zone)), ''), 'Unknown'),
        ISNULL(NULLIF(RTRIM(LTRIM(service_zone)), ''), 'N/A'),
        CASE WHEN LocationID IN (264, 265) THEN 0 ELSE 1 END AS HasPolygonGeometry
    FROM stg.taxi_zone_lookup
    WHERE LocationID IS NOT NULL
    ORDER BY LocationID;

    PRINT 'Đã nạp 265 vùng taxi từ stg.taxi_zone_lookup vào dds.Dim_Location.';
END
GO

PRINT 'Đã tạo bảng dds.Dim_Location thành công.';
GO
