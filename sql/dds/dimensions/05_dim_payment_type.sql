-- ==============================================================================
-- Script: 05_dim_payment_type.sql
-- Mô tả: Tạo bảng Chiều Hình thức Thanh toán (dds.Dim_PaymentType)
--        quản lý 7 mã thanh toán của TLC (0 đến 6) và bản ghi Unknown (-1).
-- Schema: dds
-- ==============================================================================

USE NYC_Taxi_DW;
GO

IF OBJECT_ID('dds.Dim_PaymentType', 'U') IS NOT NULL
BEGIN
    IF OBJECT_ID('dds.FK_Fact_PaymentType', 'F') IS NOT NULL
        ALTER TABLE dds.Fact_Taxi_Trip DROP CONSTRAINT FK_Fact_PaymentType;

    DROP TABLE dds.Dim_PaymentType;
    PRINT 'Đã xóa bảng dds.Dim_PaymentType cũ.';
END
GO

CREATE TABLE dds.Dim_PaymentType (
    PaymentTypeKey                      INT IDENTITY(1,1) NOT NULL,
    PaymentTypeID                       INT             NOT NULL, -- Mã TLC gốc (0 đến 6, -1)
    PaymentTypeName                     VARCHAR(50)     NOT NULL, -- Tên hiển thị
    IsDigitalPayment                    BIT             NOT NULL, -- 1: Thẻ tín dụng/Flex fare, 0: Tiền mặt/khác
    CONSTRAINT PK_Dim_PaymentType PRIMARY KEY CLUSTERED (PaymentTypeKey),
    CONSTRAINT UQ_Dim_PaymentType_PaymentTypeID UNIQUE (PaymentTypeID)
);
GO

-- Nạp dữ liệu danh mục tĩnh
SET IDENTITY_INSERT dds.Dim_PaymentType ON;

INSERT INTO dds.Dim_PaymentType (PaymentTypeKey, PaymentTypeID, PaymentTypeName, IsDigitalPayment)
VALUES 
    (-1, -1, 'Unknown Payment Type', 0),
    (1,   0, 'Flex Fare trip', 1),
    (2,   1, 'Credit card', 1),
    (3,   2, 'Cash', 0),
    (4,   3, 'No charge', 0),
    (5,   4, 'Dispute', 0),
    (6,   5, 'Unknown', 0),
    (7,   6, 'Voided trip', 0);

SET IDENTITY_INSERT dds.Dim_PaymentType OFF;
GO

PRINT 'Đã tạo và nạp dữ liệu dds.Dim_PaymentType thành công (8 dòng bao gồm Unknown).';
GO
