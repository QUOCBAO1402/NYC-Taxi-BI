{{ config(materialized='table', schema='olap', alias='agg_zone_spatial') }}

-- Bảng tổng hợp AR-05a: Bản đồ GIS không gian (263 polygon + mã 264/265 thiếu polygon)
WITH pu AS (
    SELECT
        d.Year AS year,
        d.Month AS month,
        f.PickupLocationKey AS LocationKey,
        COUNT(*) AS pickup_count,
        SUM(f.total_amount_usd) AS pickup_revenue
    FROM {{ ref('fact_taxi_trip') }} f
    JOIN {{ ref('dim_date') }}       d ON f.PickupDateKey = d.DateKey
    GROUP BY 1, 2, 3
),
do_agg AS (
    SELECT
        d.Year AS year,
        d.Month AS month,
        f.DropoffLocationKey AS LocationKey,
        COUNT(*) AS dropoff_count
    FROM {{ ref('fact_taxi_trip') }} f
    JOIN {{ ref('dim_date') }}       d ON f.DropoffDateKey = d.DateKey
    GROUP BY 1, 2, 3
)
SELECT
    COALESCE(pu.year, do_agg.year)    AS year,
    COALESCE(pu.month, do_agg.month)  AS month,
    l.LocationID,
    l.Borough,
    l.Zone,
    l.HasPolygonGeometry,
    COALESCE(pu.pickup_count, 0)      AS pickup_count,
    COALESCE(do_agg.dropoff_count, 0) AS dropoff_count,
    COALESCE(pu.pickup_revenue, 0.0)  AS pickup_revenue
FROM pu
FULL OUTER JOIN do_agg
  ON pu.year = do_agg.year AND pu.month = do_agg.month AND pu.LocationKey = do_agg.LocationKey
JOIN {{ ref('dim_location') }} l
  ON l.LocationKey = COALESCE(pu.LocationKey, do_agg.LocationKey)
