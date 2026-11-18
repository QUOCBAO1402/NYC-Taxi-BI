-- ==============================================================================
-- Script: 02_dim_time.sql
-- Mô tả: Tạo bảng Chiều Thời gian trong ngày (dds.Dim_Time) và sinh 1.440 phút
--        cùng các khung giờ (TimeOfDay) và cờ giờ cao điểm (IsRushHour).
-- Schema: dds
-- ==============================================================================

USE NYC_Taxi_DW;
GO

IF OBJECT_ID('dds.Dim_Time', 'U') IS NOT NULL
BEGIN
    IF OBJECT_ID('dds.FK_Fact_PickupTime', 'F') IS NOT NULL
        ALTER TABLE dds.Fact_Taxi_Trip DROP CONSTRAINT FK_Fact_PickupTime;
    IF OBJECT_ID('dds.FK_Fact_DropoffTime', 'F') IS NOT NULL
        ALTER TABLE dds.Fact_Taxi_Trip DROP CONSTRAINT FK_Fact_DropoffTime;

    DROP TABLE dds.Dim_Time;
    PRINT 'Đã xóa bảng dds.Dim_Time cũ.';
END
GO

CREATE TABLE dds.Dim_Time (
    TimeKey                             INT             NOT NULL, -- HHMM (0 đến 2359) hoặc -1
    TimeValue                           TIME(0)         NOT NULL,
    [Hour]                              TINYINT         NOT NULL, -- 0 đến 23
    [Minute]                            TINYINT         NOT NULL, -- 0 đến 59
    TimeOfDay                           VARCHAR(30)     NOT NULL, -- Sáng sớm, Cao điểm sáng, Trưa, Cao điểm chiều, Tối
    IsRushHour                          BIT             NOT NULL, -- 1: Giờ cao điểm, 0: Bình thường
    CONSTRAINT PK_Dim_Time PRIMARY KEY CLUSTERED (TimeKey)
);
GO

-- Nạp bản ghi mặc định Unknown (-1)
INSERT INTO dds.Dim_Time (TimeKey, TimeValue, [Hour], [Minute], TimeOfDay, IsRushHour)
VALUES (-1, '00:00:00', 0, 0, 'Unknown', 0);
GO

-- Sinh 1.440 phút trong ngày
WITH Numbers AS (
    SELECT TOP (1440) ROW_NUMBER() OVER (ORDER BY (SELECT NULL)) - 1 AS MinuteIndex
    FROM sys.all_columns a CROSS JOIN sys.all_columns b
),
TimeData AS (
    SELECT
        MinuteIndex,
        MinuteIndex / 60 AS [Hour],
        MinuteIndex % 60 AS [Minute],
        TIMEFROMPARTS(MinuteIndex / 60, MinuteIndex % 60, 0, 0, 0) AS TimeValue
    FROM Numbers
)
INSERT INTO dds.Dim_Time (
    TimeKey,
    TimeValue,
    [Hour],
    [Minute],
    TimeOfDay,
    IsRushHour
)
SELECT
    ([Hour] * 100) + [Minute] AS TimeKey,
    TimeValue,
    [Hour],
    [Minute],
    CASE 
        WHEN [Hour] BETWEEN 0 AND 5 THEN 'Early Morning (00:00-05:59)'
        WHEN [Hour] BETWEEN 6 AND 9 THEN 'Morning Rush (06:00-09:59)'
        WHEN [Hour] BETWEEN 10 AND 15 THEN 'Midday (10:00-15:59)'
        WHEN [Hour] BETWEEN 16 AND 19 THEN 'Evening Rush (16:00-19:59)'
        ELSE 'Night (20:00-23:59)'
    END AS TimeOfDay,
    CASE 
        WHEN ([Hour] BETWEEN 6 AND 9) OR ([Hour] BETWEEN 16 AND 19) THEN 1 
        ELSE 0 
    END AS IsRushHour
FROM TimeData;
GO

PRINT 'Đã tạo và sinh dữ liệu dds.Dim_Time thành công (1.441 dòng bao gồm Unknown).';
GO
