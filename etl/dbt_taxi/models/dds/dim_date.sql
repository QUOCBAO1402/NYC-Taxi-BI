{{ config(materialized='table', schema='dds', alias='Dim_Date') }}

-- Chiều Ngày (2024-01-01 đến 2026-01-31 + Unknown -1 = 763 dòng)
WITH unknown_row AS (
    SELECT
        CAST(-1 AS INTEGER)            AS DateKey,
        DATE '1900-01-01'              AS FullDate,
        CAST(1900 AS SMALLINT)         AS Year,
        CAST(0 AS TINYINT)             AS Quarter,
        CAST('Unknown' AS VARCHAR(10)) AS QuarterName,
        CAST(0 AS TINYINT)             AS Month,
        CAST('Unknown' AS VARCHAR(20)) AS MonthName,
        CAST('1900-00' AS VARCHAR(7))  AS YearMonth,
        CAST(0 AS TINYINT)             AS Day,
        CAST(0 AS TINYINT)             AS DayOfWeekISO,
        CAST('Unknown' AS VARCHAR(20)) AS DayName,
        FALSE                          AS IsWeekend,
        FALSE                          AS IsHoliday
),
calendar AS (
    SELECT
        CAST(strftime(d, '%Y%m%d') AS INTEGER)                              AS DateKey,
        CAST(d AS DATE)                                                     AS FullDate,
        CAST(EXTRACT(YEAR FROM d) AS SMALLINT)                              AS Year,
        CAST(EXTRACT(QUARTER FROM d) AS TINYINT)                            AS Quarter,
        CAST('Q' || CAST(EXTRACT(QUARTER FROM d) AS VARCHAR) || '/' || CAST(EXTRACT(YEAR FROM d) AS VARCHAR) AS VARCHAR(10)) AS QuarterName,
        CAST(EXTRACT(MONTH FROM d) AS TINYINT)                              AS Month,
        CAST(strftime(d, '%B') AS VARCHAR(20))                              AS MonthName,
        CAST(strftime(d, '%Y-%m') AS VARCHAR(7))                            AS YearMonth,
        CAST(EXTRACT(DAY FROM d) AS TINYINT)                                AS Day,
        CAST(EXTRACT(ISODOW FROM d) AS TINYINT)                             AS DayOfWeekISO,
        CAST(strftime(d, '%A') AS VARCHAR(20))                              AS DayName,
        EXTRACT(ISODOW FROM d) IN (6, 7)                                    AS IsWeekend,
        (
            strftime(d, '%m-%d') IN ('01-01', '06-19', '07-04', '11-11', '12-25')
            OR CAST(d AS DATE) IN (
                -- 2024 floating federal holidays: MLK, Presidents', Memorial, Labor, Columbus, Thanksgiving
                DATE '2024-01-15', DATE '2024-02-19', DATE '2024-05-27',
                DATE '2024-09-02', DATE '2024-10-14', DATE '2024-11-28',
                -- 2025 floating federal holidays
                DATE '2025-01-20', DATE '2025-02-17', DATE '2025-05-26',
                DATE '2025-09-01', DATE '2025-10-13', DATE '2025-11-27',
                -- 2026-01 floating federal holiday (MLK Day)
                DATE '2026-01-19'
            )
        )                                                                   AS IsHoliday
    FROM generate_series(DATE '2024-01-01', DATE '2026-01-31', INTERVAL 1 DAY) AS t(d)
)
SELECT * FROM unknown_row
UNION ALL
SELECT * FROM calendar
ORDER BY DateKey
