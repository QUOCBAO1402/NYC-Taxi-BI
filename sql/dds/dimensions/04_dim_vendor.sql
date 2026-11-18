-- ==============================================================================
-- Script: 04_dim_vendor.sql
-- Mô tả: Tạo bảng Chiều Nhà cung cấp TPEP (dds.Dim_Vendor)
--        quản lý các mã đối tác TLC (1: CMT, 2: Curb/VTS, 6: Myle, 7: Helix).
-- Schema: dds
-- ==============================================================================

USE NYC_Taxi_DW;
GO

IF OBJECT_ID('dds.Dim_Vendor', 'U') IS NOT NULL
BEGIN
    IF OBJECT_ID('dds.FK_Fact_Vendor', 'F') IS NOT NULL
        ALTER TABLE dds.Fact_Taxi_Trip DROP CONSTRAINT FK_Fact_Vendor;

    DROP TABLE dds.Dim_Vendor;
    PRINT 'Đã xóa bảng dds.Dim_Vendor cũ.';
END
GO

CREATE TABLE dds.Dim_Vendor (
    VendorKey                           INT IDENTITY(1,1) NOT NULL,
    VendorID                            INT             NOT NULL, -- Mã TLC gốc (1, 2, 6, 7, -1)
    VendorName                          VARCHAR(100)    NOT NULL,
    VendorAbbreviation                  VARCHAR(20)     NOT NULL, -- CMT, VTS/Curb, Myle, Helix
    CONSTRAINT PK_Dim_Vendor PRIMARY KEY CLUSTERED (VendorKey),
    CONSTRAINT UQ_Dim_Vendor_VendorID UNIQUE (VendorID)
);
GO

-- Nạp dữ liệu danh mục tĩnh
SET IDENTITY_INSERT dds.Dim_Vendor ON;

INSERT INTO dds.Dim_Vendor (VendorKey, VendorID, VendorName, VendorAbbreviation)
VALUES 
    (-1, -1, 'Unknown Vendor', 'Unknown'),
    (1,   1, 'Creative Mobile Technologies, LLC', 'CMT'),
    (2,   2, 'Curb Mobility, LLC (VeriFone / VTS)', 'VTS / Curb'),
    (3,   6, 'Myle Technologies Inc', 'Myle'),
    (4,   7, 'Helix', 'Helix');

SET IDENTITY_INSERT dds.Dim_Vendor OFF;
GO

PRINT 'Đã tạo và nạp dữ liệu dds.Dim_Vendor thành công (5 dòng bao gồm Unknown).';
GO
