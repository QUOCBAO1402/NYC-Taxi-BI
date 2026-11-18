-- ==============================================================================
-- Script: 07_dim_passenger_group.sql
-- Mô tả: Tạo bảng Chiều Phân nhóm Hành khách (dds.Dim_PassengerGroup)
--        phục vụ Yêu cầu cơ bản số 5 và phân tích hành vi đi xe.
-- Schema: dds
-- ==============================================================================

USE NYC_Taxi_DW;
GO

IF OBJECT_ID('dds.Dim_PassengerGroup', 'U') IS NOT NULL
BEGIN
    IF OBJECT_ID('dds.FK_Fact_PassengerGroup', 'F') IS NOT NULL
        ALTER TABLE dds.Fact_Taxi_Trip DROP CONSTRAINT FK_Fact_PassengerGroup;

    DROP TABLE dds.Dim_PassengerGroup;
    PRINT 'Đã xóa bảng dds.Dim_PassengerGroup cũ.';
END
GO

CREATE TABLE dds.Dim_PassengerGroup (
    PassengerGroupKey                   INT IDENTITY(1,1) NOT NULL,
    GroupCode                           VARCHAR(30)     NOT NULL, -- solo, group_2_4, group_5_plus, zero_or_unspecified, missing, out_of_range
    GroupName                           VARCHAR(50)     NOT NULL,
    MinPassengers                       TINYINT         NOT NULL,
    MaxPassengers                       TINYINT         NOT NULL,
    CONSTRAINT PK_Dim_PassengerGroup PRIMARY KEY CLUSTERED (PassengerGroupKey),
    CONSTRAINT UQ_Dim_PassengerGroup_GroupCode UNIQUE (GroupCode)
);
GO

-- Nạp dữ liệu danh mục tĩnh
SET IDENTITY_INSERT dds.Dim_PassengerGroup ON;

INSERT INTO dds.Dim_PassengerGroup (PassengerGroupKey, GroupCode, GroupName, MinPassengers, MaxPassengers)
VALUES 
    (-1, 'unknown',               'Unknown / Unspecified',       0,   0),
    (1,  'solo',                  '1 Hành khách (Solo)',         1,   1),
    (2,  'group_2_4',             'Nhóm 2–4 Hành khách',         2,   4),
    (3,  'group_5_plus',          'Nhóm từ 5 Hành khách trở lên',5,  99),
    (4,  'zero_or_unspecified',   'Ghi nhận 0 Hành khách',       0,   0),
    (5,  'missing',               'Khuyết thông tin (NULL)',     0,   0),
    (6,  'out_of_range',          'Số lượng ngoài chuẩn (>6)',   7,  99);

SET IDENTITY_INSERT dds.Dim_PassengerGroup OFF;
GO

PRINT 'Đã tạo và nạp dữ liệu dds.Dim_PassengerGroup thành công (7 dòng bao gồm Unknown).';
GO
