-- ==============================================================================
-- Script: 01_fact_taxi_trip.sql (DuckDB)
-- Mô tả: Bảng Fact trung tâm (dds.Fact_Taxi_Trip) trong mô hình Star Schema.
--        Grain: 1 dòng = 1 cuốc xe Yellow Taxi hoàn tất sau cách ly & dedup.
--        PK: TripKey = sha256(source_file || '/' || source_row_number) (idempotent).
--        Lưu ý DuckDB + dbt: Không gắn cứng physical REFERENCES constraint trên
--        bảng Fact ~90M dòng để cho phép chạy lại / rebuild độc lập các bảng
--        Dimension (dbt run --select dim_*) mà không bị Catalog Dependency Error.
--        Toàn vẹn tham chiếu 10 khóa ngoại được bảo đảm bằng COALESCE(..., -1)
--        lúc nạp và kiểm chứng tự động 100% qua dbt relationships tests +
--        tests/data-quality/verify_dds_integrity.sql.
-- Schema: dds
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS dds;

DROP TABLE IF EXISTS dds.Fact_Taxi_Trip;

CREATE TABLE dds.Fact_Taxi_Trip (
    -- Khóa chính xác định (Deterministic Surrogate Primary Key)
    TripKey                             VARCHAR(64)     PRIMARY KEY,

    -- 10 Khóa ngoại logic NOT NULL (mặc định -1 khi thiếu/không khớp)
    PickupDateKey                       INTEGER         NOT NULL, -- -> dds.Dim_Date(DateKey)
    DropoffDateKey                      INTEGER         NOT NULL, -- -> dds.Dim_Date(DateKey)
    PickupTimeKey                       INTEGER         NOT NULL, -- -> dds.Dim_Time(TimeKey)
    DropoffTimeKey                      INTEGER         NOT NULL, -- -> dds.Dim_Time(TimeKey)
    PickupLocationKey                   INTEGER         NOT NULL, -- -> dds.Dim_Location(LocationKey)
    DropoffLocationKey                  INTEGER         NOT NULL, -- -> dds.Dim_Location(LocationKey)
    VendorKey                           INTEGER         NOT NULL, -- -> dds.Dim_Vendor(VendorKey)
    PaymentTypeKey                      INTEGER         NOT NULL, -- -> dds.Dim_PaymentType(PaymentTypeKey)
    RateCodeKey                         INTEGER         NOT NULL, -- -> dds.Dim_RateCode(RateCodeKey)
    PassengerGroupKey                   INTEGER         NOT NULL, -- -> dds.Dim_PassengerGroup(PassengerGroupKey)

    -- Độ đo gốc (Base Measures — dùng BIGINT/DOUBLE tránh tràn số với ngoại lệ)
    passenger_count                     BIGINT          NULL,
    trip_distance_miles                 DOUBLE          NULL,
    trip_distance_bucket                VARCHAR(30)     NOT NULL, -- 'Invalid/Zero', '< 1 mile', '1-3 miles', '3-5 miles', '5-10 miles', '> 10 miles'
    fare_amount_usd                     DOUBLE          NULL,
    extra_usd                           DOUBLE          NULL,
    mta_tax_usd                         DOUBLE          NULL,
    tip_amount_usd                      DOUBLE          NULL,
    tolls_amount_usd                    DOUBLE          NULL,
    improvement_surcharge_usd           DOUBLE          NULL,
    congestion_surcharge_usd            DOUBLE          NULL,
    airport_fee_usd                     DOUBLE          NULL,
    cbd_congestion_fee_usd              DOUBLE          NULL,
    total_amount_usd                    DOUBLE          NULL,

    -- Độ đo phái sinh (Derived Measures)
    duration_seconds                    DOUBLE          NULL,
    duration_minutes                    DOUBLE          NULL,
    speed_mph                           DOUBLE          NULL,

    -- Degenerate Dimension, Business Flags & Lineage
    store_and_forward_flag              VARCHAR(1)      NULL,
    source_has_cbd_column               BOOLEAN         NOT NULL,
    is_tip_eligible                     BOOLEAN         NOT NULL,
    is_speed_eligible                   BOOLEAN         NOT NULL,
    is_valid_for_kpi                    BOOLEAN         NOT NULL,
    quality_flags                       VARCHAR         NULL,
    source_file                         VARCHAR         NOT NULL,
    source_row_number                   BIGINT          NOT NULL,
    dw_loaded_at                        TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP
);
