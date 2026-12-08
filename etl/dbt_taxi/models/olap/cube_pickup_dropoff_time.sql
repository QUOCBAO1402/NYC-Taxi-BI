{{ config(materialized='table', schema='olap', alias='cube_pickup_dropoff_time') }}

-- CUBE 2: olap.cube_pickup_dropoff_time (BR-01, BR-04, AR-05b Heatmap & 24h Trend)
WITH events AS (
    SELECT
        'Pickup' AS event_role,
        d.Year AS year, d.Quarter AS quarter, d.Month AS month, d.FullDate AS full_date,
        d.DayOfWeekISO AS day_of_week_iso, d.DayName AS day_name, d.IsWeekend AS is_weekend,
        t.TimeOfDay AS time_of_day, t.Hour AS hour,
        f.passenger_count, f.total_amount_usd
    FROM {{ ref('fact_taxi_trip') }} f
    JOIN {{ ref('dim_date') }}       d ON f.PickupDateKey = d.DateKey
    JOIN {{ ref('dim_time') }}       t ON f.PickupTimeKey = t.TimeKey
    UNION ALL
    SELECT
        'Dropoff' AS event_role,
        d.Year AS year, d.Quarter AS quarter, d.Month AS month, d.FullDate AS full_date,
        d.DayOfWeekISO AS day_of_week_iso, d.DayName AS day_name, d.IsWeekend AS is_weekend,
        t.TimeOfDay AS time_of_day, t.Hour AS hour,
        f.passenger_count, f.total_amount_usd
    FROM {{ ref('fact_taxi_trip') }} f
    JOIN {{ ref('dim_date') }}       d ON f.DropoffDateKey = d.DateKey
    JOIN {{ ref('dim_time') }}       t ON f.DropoffTimeKey = t.TimeKey
)
SELECT
    event_role,
    CASE
        WHEN GROUPING(full_date) = 0 THEN 'Day'
        WHEN GROUPING(month)     = 0 THEN 'Month'
        WHEN GROUPING(quarter)   = 0 THEN 'Quarter'
        WHEN GROUPING(year)      = 0 THEN 'Year'
        ELSE 'All'
    END AS date_level,
    year, quarter, month, full_date,
    day_of_week_iso,
    CASE WHEN GROUPING(day_of_week_iso) = 1 THEN 'ALL' ELSE day_name END AS day_name,
    CASE WHEN GROUPING(is_weekend)      = 1 THEN 'ALL' ELSE CASE WHEN is_weekend THEN 'Weekend' ELSE 'Weekday' END END AS day_type,
    CASE WHEN GROUPING(time_of_day)     = 1 THEN 'ALL' ELSE time_of_day END AS time_of_day,
    hour,
    GROUPING_ID(year, quarter, month, full_date, day_of_week_iso, time_of_day, hour, is_weekend) AS grouping_id,
    COUNT(*)                                                                AS event_count,
    COUNT(*) FILTER (WHERE passenger_count >= 0)                            AS passenger_valid_events,
    COALESCE(SUM(passenger_count) FILTER (WHERE passenger_count >= 0), 0)   AS recorded_passengers,
    COUNT(*) FILTER (WHERE passenger_count IS NULL)                         AS missing_passenger_events,
    COUNT(total_amount_usd)                                                 AS total_amount_nonnull_events,
    SUM(total_amount_usd)                                                   AS total_amount_sum
FROM events
GROUP BY
    event_role,
    ROLLUP (year, quarter, month, full_date),
    GROUPING SETS (
        (time_of_day, hour, is_weekend),
        (time_of_day, day_of_week_iso, day_name),
        (time_of_day, is_weekend),
        (hour, is_weekend),
        (day_of_week_iso, day_name),
        ()
    )
