{{ config(materialized='table', schema='dds', alias='Dim_Vendor') }}

-- Chiều Nhà cung cấp TPEP theo chuẩn TLC 18/03/2025 (4 Vendor + Unknown -1 = 5 dòng)
SELECT * FROM (
    VALUES
        (CAST(-1 AS INTEGER), CAST(-1 AS INTEGER), CAST('Unknown Vendor' AS VARCHAR(100)),                    CAST('Unknown' AS VARCHAR(20))),
        (CAST(1  AS INTEGER), CAST(1  AS INTEGER), CAST('Creative Mobile Technologies, LLC' AS VARCHAR(100)), CAST('CMT' AS VARCHAR(20))),
        (CAST(2  AS INTEGER), CAST(2  AS INTEGER), CAST('Curb Mobility, LLC (VeriFone / VTS)' AS VARCHAR(100)), CAST('VTS / Curb' AS VARCHAR(20))),
        (CAST(3  AS INTEGER), CAST(6  AS INTEGER), CAST('Myle Technologies Inc' AS VARCHAR(100)),             CAST('Myle' AS VARCHAR(20))),
        (CAST(4  AS INTEGER), CAST(7  AS INTEGER), CAST('Helix' AS VARCHAR(100)),                             CAST('Helix' AS VARCHAR(20)))
) AS t(VendorKey, VendorID, VendorName, VendorAbbreviation)
ORDER BY VendorKey
