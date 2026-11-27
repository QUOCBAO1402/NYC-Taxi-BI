-- ==============================================================================
-- Script: 01_dim_date.sql (DuckDB)
-- Mô tả: Tạo bảng Chiều Ngày (dds.Dim_Date) và sinh dữ liệu từ 2024-01-01 đến
--        2026-01-31 (762 ngày, bảo toàn các chuyến đón 31/12/2025 trả rạng sáng
--        01/01/2026) cùng bản ghi mặc định Unknown (-1) = tổng 763 dòng.
-- Schema: dds
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS dds;

DROP TABLE IF EXISTS dds.Dim_Date;

CREATE TABLE dds.Dim_Date (
    DateKey                             INTEGER         PRIMARY KEY, -- YYYYMMDD hoặc -1
    FullDate                            DATE            NOT NULL,
    Year                                SMALLINT        NOT NULL,
    Quarter                             TINYINT         NOT NULL,
    QuarterName                         VARCHAR(10)     NOT NULL,    -- 'Q1/2024'
    Month                               TINYINT         NOT NULL,
    MonthName                           VARCHAR(20)     NOT NULL,    -- 'January'..'December'
    YearMonth                           VARCHAR(7)      NOT NULL,    -- '2024-01'
    Day                                 TINYINT         NOT NULL,
    DayOfWeekISO                        TINYINT         NOT NULL,    -- 1=Thứ Hai .. 7=Chủ Nhật
    DayName                             VARCHAR(20)     NOT NULL,
    IsWeekend                           BOOLEAN         NOT NULL,
    IsHoliday                           BOOLEAN         NOT NULL DEFAULT FALSE
);

-- Bản ghi mặc định Unknown (-1)
INSERT INTO dds.Dim_Date
VALUES (-1, DATE '1900-01-01', 1900, 0, 'Unknown', 0, 'Unknown', '1900-00', 0, 0, 'Unknown', FALSE, FALSE);

-- Sinh tự động 762 ngày từ 2024-01-01 đến 2026-01-31 bằng generate_series của DuckDB
INSERT INTO dds.Dim_Date
SELECT
    CAST(strftime(d, '%Y%m%d') AS INTEGER)                              AS DateKey,
    CAST(d AS DATE)                                                     AS FullDate,
    CAST(EXTRACT(YEAR FROM d) AS SMALLINT)                              AS Year,
    CAST(EXTRACT(QUARTER FROM d) AS TINYINT)                            AS Quarter,
    'Q' || CAST(EXTRACT(QUARTER FROM d) AS VARCHAR) || '/' || CAST(EXTRACT(YEAR FROM d) AS VARCHAR) AS QuarterName,
    CAST(EXTRACT(MONTH FROM d) AS TINYINT)                              AS Month,
    strftime(d, '%B')                                                   AS MonthName,
    strftime(d, '%Y-%m')                                                AS YearMonth,
    CAST(EXTRACT(DAY FROM d) AS TINYINT)                                AS Day,
    CAST(EXTRACT(ISODOW FROM d) AS TINYINT)                             AS DayOfWeekISO,
    strftime(d, '%A')                                                   AS DayName,
    EXTRACT(ISODOW FROM d) IN (6, 7)                                    AS IsWeekend,
    -- Các ngày lễ liên bang cố định phổ biến tại NYC (có thể mở rộng danh mục lễ động)
    (strftime(d, '%m-%d') IN ('01-01', '06-19', '07-04', '11-11', '12-25')) AS IsHoliday
FROM generate_series(DATE '2024-01-01', DATE '2026-01-31', INTERVAL 1 DAY) AS t(d);
