-- ==============================================================================
-- Script: 06_dim_rate_code.sql (DuckDB)
-- Mô tả: Bảng Chiều Biểu giá Cước (dds.Dim_RateCode) theo danh mục TLC
--        18/03/2025 (mã 1..6, 99 + Unknown -1 = 8 dòng).
-- Schema: dds
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS dds;

DROP TABLE IF EXISTS dds.Dim_RateCode;

CREATE TABLE dds.Dim_RateCode (
    RateCodeKey                         INTEGER         PRIMARY KEY,
    RateCodeID                          INTEGER         UNIQUE NOT NULL,
    RateCodeName                        VARCHAR(100)    NOT NULL,
    IsFlatRate                          BOOLEAN         NOT NULL
);

INSERT INTO dds.Dim_RateCode (RateCodeKey, RateCodeID, RateCodeName, IsFlatRate)
VALUES
    (-1, -1, 'Unknown / Missing Rate Code', FALSE),
    (1,   1, 'Standard rate',               FALSE),
    (2,   2, 'JFK (Flat Rate)',             TRUE),
    (3,   3, 'Newark',                      FALSE),
    (4,   4, 'Nassau or Westchester',       FALSE),
    (5,   5, 'Negotiated fare',             FALSE),
    (6,   6, 'Group ride',                  FALSE),
    (7,  99, 'Null or Unknown rate',        FALSE);
