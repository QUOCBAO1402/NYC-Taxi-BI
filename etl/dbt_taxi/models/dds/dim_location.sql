{{ config(materialized='table', schema='dds', alias='Dim_Location') }}

-- Chiều Địa lý Vùng Taxi NYC (265 vùng TLC + Unknown -1 = 266 dòng; 263 TRUE / 3 FALSE HasPolygonGeometry)
WITH unknown_row AS (
    SELECT
        CAST(-1 AS INTEGER)                 AS LocationKey,
        CAST(-1 AS INTEGER)                 AS LocationID,
        CAST('Unknown' AS VARCHAR(50))      AS Borough,
        CAST('Unknown Zone' AS VARCHAR(100)) AS Zone,
        CAST('N/A' AS VARCHAR(50))          AS ServiceZone,
        FALSE                               AS HasPolygonGeometry,
        CAST(NULL AS VARCHAR)               AS GeometryGeoJSON
),
zones AS (
    SELECT
        CAST(ROW_NUMBER() OVER (ORDER BY l.location_id) AS INTEGER)      AS LocationKey,
        CAST(l.location_id AS INTEGER)                                   AS LocationID,
        CAST(COALESCE(NULLIF(TRIM(l.borough), ''), 'Unknown') AS VARCHAR(50))  AS Borough,
        CAST(COALESCE(NULLIF(TRIM(l.zone), ''), 'Unknown') AS VARCHAR(100))    AS Zone,
        CAST(COALESCE(NULLIF(TRIM(l.service_zone), ''), 'N/A') AS VARCHAR(50)) AS ServiceZone,
        (b.geometry_geojson IS NOT NULL)                                 AS HasPolygonGeometry,
        b.geometry_geojson                                               AS GeometryGeoJSON
    FROM {{ source('stage', 'taxi_zone_lookup') }} l
    LEFT JOIN {{ source('stage', 'taxi_zone_boundary') }} b
           ON b.location_id = l.location_id
    WHERE l.location_id IS NOT NULL
)
SELECT * FROM unknown_row
UNION ALL
SELECT * FROM zones
ORDER BY LocationKey
