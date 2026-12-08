{{ config(materialized='table', schema='dds', alias='Dim_Time') }}

-- Chiều Thời gian trong ngày (1.440 phút 00:00-23:59 + Unknown -1 với Hour=-1 = 1.441 dòng)
WITH unknown_row AS (
    SELECT
        CAST(-1 AS INTEGER)            AS TimeKey,
        CAST(NULL AS TIME)             AS TimeValue,
        CAST(-1 AS TINYINT)            AS Hour,
        CAST(-1 AS TINYINT)            AS Minute,
        CAST('Unknown' AS VARCHAR(7))  AS TimeLabel,
        CAST('Unknown' AS VARCHAR(30)) AS TimeOfDay,
        FALSE                          AS IsRushHour
),
minutes AS (
    SELECT
        CAST(m // 60 AS TINYINT) AS hr,
        CAST(m % 60 AS TINYINT)  AS mn
    FROM range(0, 1440) AS t(m)
),
day_minutes AS (
    SELECT
        CAST(hr AS INTEGER) * 100 + CAST(mn AS INTEGER)                     AS TimeKey,
        make_time(hr, mn, 0)                                                AS TimeValue,
        hr                                                                  AS Hour,
        mn                                                                  AS Minute,
        CAST(lpad(CAST(hr AS VARCHAR), 2, '0') || ':' || lpad(CAST(mn AS VARCHAR), 2, '0') AS VARCHAR(7)) AS TimeLabel,
        CAST(
            CASE
                WHEN hr BETWEEN 0 AND 5   THEN 'Early Morning (00:00-05:59)'
                WHEN hr BETWEEN 6 AND 9   THEN 'Morning Rush (06:00-09:59)'
                WHEN hr BETWEEN 10 AND 15 THEN 'Midday (10:00-15:59)'
                WHEN hr BETWEEN 16 AND 19 THEN 'Evening Rush (16:00-19:59)'
                ELSE 'Night (20:00-23:59)'
            END AS VARCHAR(30)
        )                                                                   AS TimeOfDay,
        (hr BETWEEN 6 AND 9) OR (hr BETWEEN 16 AND 19)                      AS IsRushHour
    FROM minutes
)
SELECT * FROM unknown_row
UNION ALL
SELECT * FROM day_minutes
ORDER BY TimeKey
