{{ config(materialized='table', schema='dds', alias='Dim_RateCode') }}

-- Chiều Biểu giá Cước theo chuẩn TLC 18/03/2025 (1..6, 99 + Unknown -1 = 8 dòng)
SELECT * FROM (
    VALUES
        (CAST(-1 AS INTEGER), CAST(-1 AS INTEGER), CAST('Unknown / Missing Rate Code' AS VARCHAR(100)), FALSE),
        (CAST(1  AS INTEGER), CAST(1  AS INTEGER), CAST('Standard rate' AS VARCHAR(100)),               FALSE),
        (CAST(2  AS INTEGER), CAST(2  AS INTEGER), CAST('JFK (Flat Rate)' AS VARCHAR(100)),             TRUE),
        (CAST(3  AS INTEGER), CAST(3  AS INTEGER), CAST('Newark' AS VARCHAR(100)),                      FALSE),
        (CAST(4  AS INTEGER), CAST(4  AS INTEGER), CAST('Nassau or Westchester' AS VARCHAR(100)),       FALSE),
        (CAST(5  AS INTEGER), CAST(5  AS INTEGER), CAST('Negotiated fare' AS VARCHAR(100)),             FALSE),
        (CAST(6  AS INTEGER), CAST(6  AS INTEGER), CAST('Group ride' AS VARCHAR(100)),                  FALSE),
        (CAST(7  AS INTEGER), CAST(99 AS INTEGER), CAST('Null or Unknown rate' AS VARCHAR(100)),        FALSE)
) AS t(RateCodeKey, RateCodeID, RateCodeName, IsFlatRate)
ORDER BY RateCodeKey
