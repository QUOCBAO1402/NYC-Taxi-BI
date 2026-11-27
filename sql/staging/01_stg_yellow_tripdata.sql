-- ==============================================================================
-- Script: 01_stg_yellow_tripdata.sql (DuckDB)
-- Mô tả: Bảng Staging nhận trực tiếp dữ liệu từ 24 tệp Parquet gốc trong data/
--        sau khi chuẩn hóa schema 2024 (19 cột) / 2025 (20 cột) và tách 3.874
--        dòng vi phạm cứng sang stage.quarantine_tripdata (~89.888.448 dòng).
-- Schema: stage
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS stage;

DROP TABLE IF EXISTS stage.yellow_tripdata;

CREATE TABLE stage.yellow_tripdata (
    -- Metadata truy vết nguồn gốc (Lineage)
    source_file                         VARCHAR         NOT NULL,
    source_file_sha256                  VARCHAR(64)     NOT NULL,
    source_row_number                   BIGINT          NOT NULL,
    source_file_year                    SMALLINT        NOT NULL,
    source_file_month                   TINYINT         NOT NULL,

    -- Thuộc tính chuyến xe từ TPEP
    vendor_id                           INTEGER         NULL,
    pickup_datetime                     TIMESTAMP       NULL,
    dropoff_datetime                    TIMESTAMP       NULL,
    passenger_count                     BIGINT          NULL,
    trip_distance_miles                 DOUBLE          NULL,
    rate_code_id                        BIGINT          NULL,
    store_and_forward_flag              VARCHAR         NULL,
    pickup_location_id                  INTEGER         NULL,
    dropoff_location_id                 INTEGER         NULL,
    payment_type                        BIGINT          NULL,

    -- Các khoản tiền (USD) — giữ nguyên kiểu DOUBLE để không làm lệch đối soát
    fare_amount_usd                     DOUBLE          NULL,
    extra_usd                           DOUBLE          NULL,
    mta_tax_usd                         DOUBLE          NULL,
    tip_amount_usd                      DOUBLE          NULL,
    tolls_amount_usd                    DOUBLE          NULL,
    improvement_surcharge_usd           DOUBLE          NULL,
    total_amount_usd                    DOUBLE          NULL,
    congestion_surcharge_usd            DOUBLE          NULL,
    airport_fee_usd                     DOUBLE          NULL,
    cbd_congestion_fee_usd              DOUBLE          NULL,

    -- Cờ phân biệt schema 2024 vs 2025 & cờ cảnh báo chất lượng
    source_has_cbd_column               BOOLEAN         NOT NULL,
    quality_flags                       VARCHAR         NULL,

    -- Thời điểm nạp vào Staging
    stg_loaded_at                       TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP
);
