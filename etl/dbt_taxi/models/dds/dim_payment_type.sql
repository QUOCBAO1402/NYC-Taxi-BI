{{ config(materialized='table', schema='dds', alias='Dim_PaymentType') }}

-- Chiều Hình thức Thanh toán theo chuẩn TLC 18/03/2025 (0..6 + Unknown -1 = 8 dòng)
SELECT * FROM (
    VALUES
        (CAST(-1 AS INTEGER), CAST(-1 AS INTEGER), CAST('Unknown Payment Type' AS VARCHAR(50)), FALSE),
        (CAST(1  AS INTEGER), CAST(0  AS INTEGER), CAST('Flex Fare trip' AS VARCHAR(50)),       TRUE),
        (CAST(2  AS INTEGER), CAST(1  AS INTEGER), CAST('Credit card' AS VARCHAR(50)),          TRUE),
        (CAST(3  AS INTEGER), CAST(2  AS INTEGER), CAST('Cash' AS VARCHAR(50)),                 FALSE),
        (CAST(4  AS INTEGER), CAST(3  AS INTEGER), CAST('No charge' AS VARCHAR(50)),            FALSE),
        (CAST(5  AS INTEGER), CAST(4  AS INTEGER), CAST('Dispute' AS VARCHAR(50)),              FALSE),
        (CAST(6  AS INTEGER), CAST(5  AS INTEGER), CAST('Unknown' AS VARCHAR(50)),              FALSE),
        (CAST(7  AS INTEGER), CAST(6  AS INTEGER), CAST('Voided trip' AS VARCHAR(50)),          FALSE)
) AS t(PaymentTypeKey, PaymentTypeID, PaymentTypeName, IsDigitalPayment)
ORDER BY PaymentTypeKey
