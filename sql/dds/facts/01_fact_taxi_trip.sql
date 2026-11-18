-- ==============================================================================
-- Script: 01_fact_taxi_trip.sql
-- Mô tả: Tạo bảng Fact trung tâm (dds.Fact_Taxi_Trip) theo mô hình Star Schema.
--        Grain: Mỗi dòng đại diện cho 1 cuốc xe taxi đã hoàn tất (Transactional Fact).
--        Khóa chính: TripKey (Surrogate Key BIGINT IDENTITY).
--        Liên kết: 10 Foreign Keys chặt chẽ tới 7 bảng Dimension.
-- Schema: dds
-- ==============================================================================

USE NYC_Taxi_DW;
GO

IF OBJECT_ID('dds.Fact_Taxi_Trip', 'U') IS NOT NULL
BEGIN
    DROP TABLE dds.Fact_Taxi_Trip;
    PRINT 'Đã xóa bảng dds.Fact_Taxi_Trip cũ.';
END
GO

CREATE TABLE dds.Fact_Taxi_Trip (
    -- Khóa thay thế chính (Surrogate Primary Key)
    TripKey                             BIGINT IDENTITY(1,1) NOT NULL,

    -- 10 Khóa ngoại kết nối với 7 bảng Dimension
    PickupDateKey                       INT             NOT NULL,
    DropoffDateKey                      INT             NOT NULL,
    PickupTimeKey                       INT             NOT NULL,
    DropoffTimeKey                      INT             NOT NULL,
    PickupLocationKey                   INT             NOT NULL,
    DropoffLocationKey                  INT             NOT NULL,
    VendorKey                           INT             NOT NULL,
    PaymentTypeKey                      INT             NOT NULL,
    RateCodeKey                         INT             NOT NULL,
    PassengerGroupKey                   INT             NOT NULL,

    -- Các độ đo gốc (Base Measures từ nguồn)
    passenger_count                     TINYINT         NULL,
    trip_distance_miles                 DECIMAL(10,2)   NULL,
    fare_amount_usd                     DECIMAL(10,2)   NULL,
    extra_usd                           DECIMAL(10,2)   NULL,
    mta_tax_usd                         DECIMAL(10,2)   NULL,
    tip_amount_usd                      DECIMAL(10,2)   NULL,
    tolls_amount_usd                    DECIMAL(10,2)   NULL,
    improvement_surcharge_usd           DECIMAL(10,2)   NULL,
    congestion_surcharge_usd            DECIMAL(10,2)   NULL,
    airport_fee_usd                     DECIMAL(10,2)   NULL,
    cbd_congestion_fee_usd              DECIMAL(10,2)   NULL,
    total_amount_usd                    DECIMAL(10,2)   NULL,

    -- Các độ đo phái sinh tính toán (Derived Measures)
    duration_seconds                    INT             NULL,
    duration_minutes                    DECIMAL(10,2)   NULL,
    speed_mph                           DECIMAL(10,2)   NULL,

    -- Degenerate Dimension & Lineage (Truy vết nguồn gốc)
    store_and_forward_flag              CHAR(1)         NULL,
    source_file                         VARCHAR(100)    NOT NULL,
    source_row_number                   BIGINT          NOT NULL,
    quality_flags                       VARCHAR(500)    NULL,
    is_valid_for_kpi                    BIT             NOT NULL DEFAULT 1,

    -- Metadata nạp kho
    dw_loaded_at                        DATETIME2(0)    NOT NULL DEFAULT SYSDATETIME(),

    -- Ràng buộc Khóa chính
    CONSTRAINT PK_Fact_Taxi_Trip PRIMARY KEY CLUSTERED (TripKey),

    -- Ràng buộc Khóa ngoại (Referential Integrity Constraints)
    CONSTRAINT FK_Fact_PickupDate FOREIGN KEY (PickupDateKey) 
        REFERENCES dds.Dim_Date (DateKey),

    CONSTRAINT FK_Fact_DropoffDate FOREIGN KEY (DropoffDateKey) 
        REFERENCES dds.Dim_Date (DateKey),

    CONSTRAINT FK_Fact_PickupTime FOREIGN KEY (PickupTimeKey) 
        REFERENCES dds.Dim_Time (TimeKey),

    CONSTRAINT FK_Fact_DropoffTime FOREIGN KEY (DropoffTimeKey) 
        REFERENCES dds.Dim_Time (TimeKey),

    CONSTRAINT FK_Fact_PickupLocation FOREIGN KEY (PickupLocationKey) 
        REFERENCES dds.Dim_Location (LocationKey),

    CONSTRAINT FK_Fact_DropoffLocation FOREIGN KEY (DropoffLocationKey) 
        REFERENCES dds.Dim_Location (LocationKey),

    CONSTRAINT FK_Fact_Vendor FOREIGN KEY (VendorKey) 
        REFERENCES dds.Dim_Vendor (VendorKey),

    CONSTRAINT FK_Fact_PaymentType FOREIGN KEY (PaymentTypeKey) 
        REFERENCES dds.Dim_PaymentType (PaymentTypeKey),

    CONSTRAINT FK_Fact_RateCode FOREIGN KEY (RateCodeKey) 
        REFERENCES dds.Dim_RateCode (RateCodeKey),

    CONSTRAINT FK_Fact_PassengerGroup FOREIGN KEY (PassengerGroupKey) 
        REFERENCES dds.Dim_PassengerGroup (PassengerGroupKey)
);
GO

PRINT 'Đã tạo bảng Fact dds.Fact_Taxi_Trip và 10 ràng buộc khóa ngoại thành công.';
GO
