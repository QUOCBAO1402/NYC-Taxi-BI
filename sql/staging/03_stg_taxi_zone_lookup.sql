-- ==============================================================================
-- Script: 03_stg_taxi_zone_lookup.sql (DuckDB)
-- Mô tả: Tạo bảng Staging lưu danh mục 265 vùng taxi từ taxi+_zone_lookup.csv
--        và ranh giới 263 polygon từ taxi_zones.shp (chuyển sang GeoJSON WGS84).
-- Schema: stage
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS stage;

DROP TABLE IF EXISTS stage.taxi_zone_lookup;

CREATE TABLE stage.taxi_zone_lookup (
    location_id                         INTEGER         NULL,
    borough                             VARCHAR         NULL,
    zone                                VARCHAR         NULL,
    service_zone                        VARCHAR         NULL,
    stg_loaded_at                       TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS stage.taxi_zone_boundary;

CREATE TABLE stage.taxi_zone_boundary (
    location_id                         INTEGER         NOT NULL,
    zone_name                           VARCHAR         NULL,
    borough                             VARCHAR         NULL,
    shape_leng                          DOUBLE          NULL,
    shape_area                          DOUBLE          NULL,
    geometry_geojson                    VARCHAR         NULL,
    stg_loaded_at                       TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP
);
