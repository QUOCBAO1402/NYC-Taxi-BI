-- ==============================================================================
-- Script: 02_stg_quarantine_tripdata.sql
-- Mô tả: Tạo bảng Staging lưu trữ các cuốc xe bị cách ly (Quarantine)
--        do vi phạm 3 quy tắc logic bất khả kháng (3.874 dòng).
-- Schema: stg
-- Mục đích: Dùng cho kiểm toán dữ liệu (Audit), đối soát dòng và báo cáo lỗi.
-- ==============================================================================

USE NYC_Taxi_DW;
GO

IF OBJECT_ID('stg.quarantine_tripdata', 'U') IS NOT NULL
BEGIN
    DROP TABLE stg.quarantine_tripdata;
    PRINT 'Đã xóa bảng stg.quarantine_tripdata cũ.';
END
GO

CREATE TABLE stg.quarantine_tripdata (
    -- Metadata truy vết nguồn gốc (Lineage)
    source_file                         VARCHAR(100)    NOT NULL,
    source_row_number                   BIGINT          NOT NULL,
    source_file_year                    SMALLINT        NOT NULL,
    source_file_month                   TINYINT         NOT NULL,

    -- Thuộc tính chuyến xe từ TPEP
    vendor_id                           INT             NULL,
    pickup_datetime                     DATETIME2(6)    NULL,
    dropoff_datetime                    DATETIME2(6)    NULL,
    passenger_count                     BIGINT          NULL,
    trip_distance_miles                 FLOAT           NULL,
    rate_code_id                        BIGINT          NULL,
    store_and_forward_flag              VARCHAR(10)     NULL,
    pickup_location_id                  INT             NULL,
    dropoff_location_id                 INT             NULL,
    payment_type                        BIGINT          NULL,

    -- Các khoản tiền (USD)
    fare_amount_usd                     FLOAT           NULL,
    extra_usd                           FLOAT           NULL,
    mta_tax_usd                         FLOAT           NULL,
    tip_amount_usd                      FLOAT           NULL,
    tolls_amount_usd                    FLOAT           NULL,
    improvement_surcharge_usd           FLOAT           NULL,
    total_amount_usd                    FLOAT           NULL,
    congestion_surcharge_usd            FLOAT           NULL,
    airport_fee_usd                     FLOAT           NULL,
    cbd_congestion_fee_usd              FLOAT           NULL,

    -- Thuộc tính cờ phái sinh và Lý do cách ly
    source_has_cbd_congestion_fee_column BIT            NULL,
    passenger_count_group               VARCHAR(50)     NULL,
    quality_flags                       VARCHAR(500)    NULL,
    quarantine_reason                   VARCHAR(255)    NULL,

    -- Thời điểm nạp vào Staging
    stg_loaded_at                       DATETIME2(0)    NOT NULL DEFAULT SYSDATETIME()
);
GO

PRINT 'Đã tạo bảng stg.quarantine_tripdata thành công.';
GO
