-- ==============================================================================
-- Script: 02_stg_quarantine_tripdata.sql (DuckDB)
-- Mô tả: Bảng Staging cách ly các dòng vi phạm 3 quy tắc cứng (3.874 dòng):
--        1. pickup_outside_2024_2025_scope (59 dòng)
--        2. dropoff_before_pickup (3.810 dòng)
--        3. exact_duplicate_surplus (5 dòng dư trùng 100%)
-- Schema: stage
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS stage;

DROP TABLE IF EXISTS stage.quarantine_tripdata;

CREATE TABLE stage.quarantine_tripdata (
    -- Metadata truy vết nguồn gốc
    source_file                         VARCHAR         NOT NULL,
    source_file_sha256                  VARCHAR(64)     NOT NULL,
    source_row_number                   BIGINT          NOT NULL,
    source_file_year                    SMALLINT        NOT NULL,
    source_file_month                   TINYINT         NOT NULL,

    -- Thuộc tính chuyến xe gốc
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

    -- Các khoản tiền gốc (USD)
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

    -- Cờ schema, cờ chất lượng và lý do cách ly
    source_has_cbd_column               BOOLEAN         NOT NULL,
    quality_flags                       VARCHAR         NULL,
    quarantine_reason                   VARCHAR         NOT NULL,

    -- Thời điểm nạp
    stg_loaded_at                       TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP
);
