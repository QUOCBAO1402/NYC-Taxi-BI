-- ==============================================================================
-- Script: 02_dim_time.sql (DuckDB)
-- Mô tả: Tạo bảng Chiều Thời gian trong ngày (dds.Dim_Time) gồm 1.440 phút
--        (00:00 đến 23:59) + 1 bản ghi Unknown (-1) = 1.441 dòng.
--        Bản ghi Unknown (-1) dùng Hour = -1, Minute = -1 để KHÔNG trộn nhầm
--        vào khung 00:00 đêm (Hour = 0) khi nhóm theo giờ.
-- Schema: dds
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS dds;

DROP TABLE IF EXISTS dds.Dim_Time;

CREATE TABLE dds.Dim_Time (
    TimeKey                             INTEGER         PRIMARY KEY, -- HH*100 + MM (0..2359) hoặc -1
    TimeValue                           TIME            NULL,        -- NULL cho dòng Unknown (-1)
    Hour                                TINYINT         NOT NULL,    -- 0..23, hoặc -1 cho Unknown
    Minute                              TINYINT         NOT NULL,    -- 0..59, hoặc -1 cho Unknown
    TimeLabel                           VARCHAR(7)      NOT NULL,    -- 'HH:MM' hoặc 'Unknown'
    TimeOfDay                           VARCHAR(30)     NOT NULL,    -- 5 khung giờ + 'Unknown'
    IsRushHour                          BOOLEAN         NOT NULL     -- 06:00-09:59 và 16:00-19:59
);

-- Bản ghi mặc định Unknown (-1): tách biệt hoàn toàn với Hour = 0 (00:00 đêm)
INSERT INTO dds.Dim_Time
VALUES (-1, NULL, -1, -1, 'Unknown', 'Unknown', FALSE);

-- Sinh 1.440 phút trong ngày bằng range(0, 1440) của DuckDB
WITH minutes AS (
    SELECT
        CAST(m // 60 AS TINYINT) AS hr,
        CAST(m % 60 AS TINYINT)  AS mn
    FROM range(0, 1440) AS t(m)
)
INSERT INTO dds.Dim_Time
SELECT
    CAST(hr AS INTEGER) * 100 + CAST(mn AS INTEGER)                      AS TimeKey,
    make_time(hr, mn, 0)                                                 AS TimeValue,
    hr                                                                   AS Hour,
    mn                                                                   AS Minute,
    lpad(CAST(hr AS VARCHAR), 2, '0') || ':' || lpad(CAST(mn AS VARCHAR), 2, '0') AS TimeLabel,
    CASE
        WHEN hr BETWEEN 0 AND 5   THEN 'Early Morning (00:00-05:59)'
        WHEN hr BETWEEN 6 AND 9   THEN 'Morning Rush (06:00-09:59)'
        WHEN hr BETWEEN 10 AND 15 THEN 'Midday (10:00-15:59)'
        WHEN hr BETWEEN 16 AND 19 THEN 'Evening Rush (16:00-19:59)'
        ELSE 'Night (20:00-23:59)'
    END                                                                  AS TimeOfDay,
    (hr BETWEEN 6 AND 9) OR (hr BETWEEN 16 AND 19)                       AS IsRushHour
FROM minutes
ORDER BY TimeKey;
