-- ==============================================================================
-- Script: 05_dim_payment_type.sql (DuckDB)
-- Mô tả: Bảng Chiều Hình thức Thanh toán (dds.Dim_PaymentType) theo danh mục
--        TLC 18/03/2025 (mã 0..6 + Unknown -1 = 8 dòng).
-- Schema: dds
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS dds;

DROP TABLE IF EXISTS dds.Dim_PaymentType;

CREATE TABLE dds.Dim_PaymentType (
    PaymentTypeKey                      INTEGER         PRIMARY KEY,
    PaymentTypeID                       INTEGER         UNIQUE NOT NULL,
    PaymentTypeName                     VARCHAR(50)     NOT NULL,
    IsDigitalPayment                    BOOLEAN         NOT NULL
);

INSERT INTO dds.Dim_PaymentType (PaymentTypeKey, PaymentTypeID, PaymentTypeName, IsDigitalPayment)
VALUES
    (-1, -1, 'Unknown Payment Type', FALSE),
    (1,   0, 'Flex Fare trip',       TRUE),
    (2,   1, 'Credit card',          TRUE),
    (3,   2, 'Cash',                 FALSE),
    (4,   3, 'No charge',            FALSE),
    (5,   4, 'Dispute',              FALSE),
    (6,   5, 'Unknown',              FALSE),
    (7,   6, 'Voided trip',          FALSE);
