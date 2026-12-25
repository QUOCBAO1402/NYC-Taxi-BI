{{ config(materialized='table', schema='dds', alias='Dim_Date') }}

-- Chiều Ngày: [SCOPE_START_DATE, SCOPE_END_DATE + 30 ngày] + Unknown -1 (mặc định đến 2026-01-31 = 763 dòng)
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
            -- Floating US federal holidays, valid for any year
            OR (month(d) = 1  AND isodow(d) = 1 AND day(d) BETWEEN 15 AND 21)  -- MLK: 3rd Monday
            OR (month(d) = 2  AND isodow(d) = 1 AND day(d) BETWEEN 15 AND 21)  -- Presidents: 3rd Monday
            OR (month(d) = 5  AND isodow(d) = 1 AND day(d) >= 25)              -- Memorial: last Monday
            OR (month(d) = 9  AND isodow(d) = 1 AND day(d) <= 7)               -- Labor: 1st Monday
            OR (month(d) = 10 AND isodow(d) = 1 AND day(d) BETWEEN 8 AND 14)   -- Columbus: 2nd Monday
            OR (month(d) = 11 AND isodow(d) = 4 AND day(d) BETWEEN 22 AND 28)  -- Thanksgiving: 4th Thursday
        )                                                                   AS IsHoliday
    FROM generate_series(
        CAST('{{ env_var("SCOPE_START_DATE", "2024-01-01 00:00:00") }}' AS DATE),
        CAST('{{ env_var("SCOPE_END_DATE", "2026-01-01 00:00:00") }}' AS DATE) + INTERVAL 30 DAY,
        INTERVAL 1 DAY
    ) AS t(d)
)
SELECT * FROM unknown_row
UNION ALL
SELECT * FROM calendar
ORDER BY DateKey
