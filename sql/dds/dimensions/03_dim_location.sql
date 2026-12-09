-- ==============================================================================
-- Script: 03_dim_location.sql (DuckDB)
-- Mô tả: Tạo bảng Chiều Địa lý Vùng Taxi NYC (dds.Dim_Location) gồm 265 vùng
--        từ stage.taxi_zone_lookup kết nối hình học từ stage.taxi_zone_boundary
--        cùng bản ghi Unknown (-1) = tổng 266 dòng.
--        HasPolygonGeometry chỉ TRUE khi GeometryGeoJSON thực sự khác NULL
--        (đảm bảo nhất quán 100%, không báo sai khi thiếu dữ liệu hình học).
-- Schema: dds
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS dds;

DROP TABLE IF EXISTS dds.Dim_Location;

CREATE TABLE dds.Dim_Location (
    LocationKey                         INTEGER         PRIMARY KEY, -- Surrogate Key (-1, 1..265)
    LocationID                          INTEGER         UNIQUE NOT NULL,
    Borough                             VARCHAR(50)     NOT NULL,
    Zone                                VARCHAR(100)    NOT NULL,
    ServiceZone                         VARCHAR(50)     NOT NULL,
    HasPolygonGeometry                  BOOLEAN         NOT NULL,    -- TRUE <=> GeometryGeoJSON IS NOT NULL
    GeometryGeoJSON                     VARCHAR         NULL         -- WGS84 (EPSG:4326) GeoJSON
);

-- Bản ghi mặc định Unknown (-1)
INSERT INTO dds.Dim_Location
VALUES (-1, -1, 'Unknown', 'Unknown Zone', 'N/A', FALSE, NULL);

-- Nạp 265 vùng từ stage.taxi_zone_lookup (LEFT JOIN stage.taxi_zone_boundary)
INSERT INTO dds.Dim_Location
SELECT
    CAST(l.location_id AS INTEGER)                                       AS LocationKey,
    l.location_id                                                        AS LocationID,
    COALESCE(NULLIF(TRIM(l.borough), ''), 'Unknown')                     AS Borough,
    COALESCE(NULLIF(TRIM(l.zone), ''), 'Unknown')                        AS Zone,
    COALESCE(NULLIF(TRIM(l.service_zone), ''), 'N/A')                    AS ServiceZone,
    (b.geometry_geojson IS NOT NULL)                                     AS HasPolygonGeometry,
    b.geometry_geojson                                                   AS GeometryGeoJSON
FROM stage.taxi_zone_lookup l
LEFT JOIN stage.taxi_zone_boundary b
       ON b.location_id = l.location_id
WHERE l.location_id IS NOT NULL
ORDER BY l.location_id;
