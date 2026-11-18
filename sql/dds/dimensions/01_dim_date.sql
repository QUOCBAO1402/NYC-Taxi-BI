-- ==============================================================================
-- Script: 01_dim_date.sql
-- Mô tả: Tạo bảng Chiều Ngày (dds.Dim_Date) và sinh dữ liệu đầy đủ
--        cho 2 năm 2024–2025 (731 ngày) cùng bản ghi mặc định Unknown (-1).
-- Schema: dds
-- ==============================================================================

USE NYC_Taxi_DW;
GO

IF OBJECT_ID('dds.Dim_Date', 'U') IS NOT NULL
BEGIN
    -- Xóa khóa ngoại ở Fact trước nếu có
    IF OBJECT_ID('dds.FK_Fact_PickupDate', 'F') IS NOT NULL
        ALTER TABLE dds.Fact_Taxi_Trip DROP CONSTRAINT FK_Fact_PickupDate;
    IF OBJECT_ID('dds.FK_Fact_DropoffDate', 'F') IS NOT NULL
        ALTER TABLE dds.Fact_Taxi_Trip DROP CONSTRAINT FK_Fact_DropoffDate;
        
    DROP TABLE dds.Dim_Date;
    PRINT 'Đã xóa bảng dds.Dim_Date cũ.';
END
GO

CREATE TABLE dds.Dim_Date (
    DateKey                             INT             NOT NULL, -- YYYYMMDD hoặc -1
    FullDate                            DATE            NOT NULL,
    [Year]                              SMALLINT        NOT NULL,
    [Quarter]                           TINYINT         NOT NULL,
    QuarterName                         VARCHAR(10)     NOT NULL, -- 'Q1/2024'
    [Month]                             TINYINT         NOT NULL,
    MonthName                           VARCHAR(20)     NOT NULL, -- 'January', 'Tháng 1'
    YearMonth                           VARCHAR(7)      NOT NULL, -- '2024-01'
    [Day]                               TINYINT         NOT NULL,
    DayOfWeek                           TINYINT         NOT NULL, -- 1: Chủ Nhật ... 7: Thứ Bảy
    DayName                             VARCHAR(20)     NOT NULL, -- 'Monday', 'Thứ Hai'
    IsWeekend                           BIT             NOT NULL, -- 1: Thứ 7 / CN, 0: Ngày thường
    IsHoliday                           BIT             NOT NULL DEFAULT 0,
    CONSTRAINT PK_Dim_Date PRIMARY KEY CLUSTERED (DateKey)
);
GO

-- Nạp bản ghi mặc định Unknown (-1)
INSERT INTO dds.Dim_Date (DateKey, FullDate, [Year], [Quarter], QuarterName, [Month], MonthName, YearMonth, [Day], DayOfWeek, DayName, IsWeekend, IsHoliday)
VALUES (-1, '1900-01-01', 1900, 0, 'Unknown', 0, 'Unknown', '1900-00', 0, 0, 'Unknown', 0, 0);
GO

-- Sinh dữ liệu cho toàn bộ các ngày từ 2024-01-01 đến 2025-12-31
DECLARE @StartDate DATE = '2024-01-01';
DECLARE @EndDate DATE = '2025-12-31';

WITH DateCTE AS (
    SELECT @StartDate AS CurrentDate
    UNION ALL
    SELECT DATEADD(DAY, 1, CurrentDate)
    FROM DateCTE
    WHERE CurrentDate < @EndDate
)
INSERT INTO dds.Dim_Date (
    DateKey,
    FullDate,
    [Year],
    [Quarter],
    QuarterName,
    [Month],
    MonthName,
    YearMonth,
    [Day],
    DayOfWeek,
    DayName,
    IsWeekend,
    IsHoliday
)
SELECT
    CAST(CONVERT(VARCHAR(8), CurrentDate, 112) AS INT) AS DateKey,
    CurrentDate AS FullDate,
    YEAR(CurrentDate) AS [Year],
    DATEPART(QUARTER, CurrentDate) AS [Quarter],
    'Q' + CAST(DATEPART(QUARTER, CurrentDate) AS VARCHAR(1)) + '/' + CAST(YEAR(CurrentDate) AS VARCHAR(4)) AS QuarterName,
    MONTH(CurrentDate) AS [Month],
    DATENAME(MONTH, CurrentDate) AS MonthName,
    FORMAT(CurrentDate, 'yyyy-MM') AS YearMonth,
    DAY(CurrentDate) AS [Day],
    DATEPART(WEEKDAY, CurrentDate) AS DayOfWeek,
    DATENAME(WEEKDAY, CurrentDate) AS DayName,
    CASE WHEN DATEPART(WEEKDAY, CurrentDate) IN (1, 7) THEN 1 ELSE 0 END AS IsWeekend,
    0 AS IsHoliday
FROM DateCTE
OPTION (MAXRECURSION 1000);
GO

PRINT 'Đã tạo và sinh dữ liệu dds.Dim_Date thành công (732 dòng bao gồm Unknown).';
GO
