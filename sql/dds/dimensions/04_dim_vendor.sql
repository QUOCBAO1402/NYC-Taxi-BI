-- ==============================================================================
-- Script: 04_dim_vendor.sql (DuckDB)
-- Mô tả: Bảng Chiều Nhà cung cấp TPEP (dds.Dim_Vendor) theo danh mục TLC
--        18/03/2025 (4 mã thực tế 1, 2, 6, 7 + Unknown -1 = 5 dòng).
-- Schema: dds
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS dds;

DROP TABLE IF EXISTS dds.Dim_Vendor;

CREATE TABLE dds.Dim_Vendor (
    VendorKey                           INTEGER         PRIMARY KEY,
    VendorID                            INTEGER         UNIQUE NOT NULL,
    VendorName                          VARCHAR(100)    NOT NULL,
    VendorAbbreviation                  VARCHAR(20)     NOT NULL
);

INSERT INTO dds.Dim_Vendor (VendorKey, VendorID, VendorName, VendorAbbreviation)
VALUES
    (-1, -1, 'Unknown Vendor', 'Unknown'),
    (1,   1, 'Creative Mobile Technologies, LLC', 'CMT'),
    (2,   2, 'Curb Mobility, LLC (VeriFone / VTS)', 'VTS / Curb'),
    (3,   6, 'Myle Technologies Inc', 'Myle'),
    (4,   7, 'Helix', 'Helix');
