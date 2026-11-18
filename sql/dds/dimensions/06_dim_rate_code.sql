-- ==============================================================================
-- Script: 06_dim_rate_code.sql
-- Mô tả: Tạo bảng Chiều Biểu giá Cước (dds.Dim_RateCode)
--        quản lý các mã biểu cước của TLC (1-6, 99) và cờ cước cố định (IsFlatRate).
-- Schema: dds
-- ==============================================================================

USE NYC_Taxi_DW;
GO

IF OBJECT_ID('dds.Dim_RateCode', 'U') IS NOT NULL
BEGIN
    IF OBJECT_ID('dds.FK_Fact_RateCode', 'F') IS NOT NULL
        ALTER TABLE dds.Fact_Taxi_Trip DROP CONSTRAINT FK_Fact_RateCode;

    DROP TABLE dds.Dim_RateCode;
    PRINT 'Đã xóa bảng dds.Dim_RateCode cũ.';
END
GO

CREATE TABLE dds.Dim_RateCode (
    RateCodeKey                         INT IDENTITY(1,1) NOT NULL,
    RateCodeID                          INT             NOT NULL, -- Mã TLC gốc (1-6, 99, -1)
    RateCodeName                        VARCHAR(100)    NOT NULL,
    IsFlatRate                          BIT             NOT NULL, -- 1: Cước cố định (JFK), 0: Cước theo đồng hồ
    CONSTRAINT PK_Dim_RateCode PRIMARY KEY CLUSTERED (RateCodeKey),
    CONSTRAINT UQ_Dim_RateCode_RateCodeID UNIQUE (RateCodeID)
);
GO

-- Nạp dữ liệu danh mục tĩnh
SET IDENTITY_INSERT dds.Dim_RateCode ON;

INSERT INTO dds.Dim_RateCode (RateCodeKey, RateCodeID, RateCodeName, IsFlatRate)
VALUES 
    (-1, -1, 'Unknown / Missing Rate Code', 0),
    (1,   1, 'Standard rate', 0),
    (2,   2, 'JFK (Flat Rate)', 1),
    (3,   3, 'Newark', 0),
    (4,   4, 'Nassau or Westchester', 0),
    (5,   5, 'Negotiated fare', 0),
    (6,   6, 'Group ride', 0),
    (7,  99, 'Null or Unknown rate', 0);

SET IDENTITY_INSERT dds.Dim_RateCode OFF;
GO

PRINT 'Đã tạo và nạp dữ liệu dds.Dim_RateCode thành công (8 dòng bao gồm Unknown).';
GO
