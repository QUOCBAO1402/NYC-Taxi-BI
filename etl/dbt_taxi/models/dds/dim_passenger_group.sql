{{ config(materialized='table', schema='dds', alias='Dim_PassengerGroup') }}

-- Chiều Phân nhóm Hành khách (6 nhóm + Unknown -1 = 7 dòng)
SELECT * FROM (
    VALUES
        (CAST(-1 AS INTEGER), CAST('unknown'             AS VARCHAR(30)), CAST('Unknown / Unspecified'          AS VARCHAR(60)), CAST(NULL AS INTEGER), CAST(NULL AS INTEGER)),
        (CAST(1  AS INTEGER), CAST('solo'                AS VARCHAR(30)), CAST('1 Hành khách (Solo)'            AS VARCHAR(60)), CAST(1    AS INTEGER), CAST(1    AS INTEGER)),
        (CAST(2  AS INTEGER), CAST('group_2_4'           AS VARCHAR(30)), CAST('Nhóm 2–4 Hành khách'            AS VARCHAR(60)), CAST(2    AS INTEGER), CAST(4    AS INTEGER)),
        (CAST(3  AS INTEGER), CAST('group_5_plus'        AS VARCHAR(30)), CAST('Nhóm 5–6 Hành khách'            AS VARCHAR(60)), CAST(5    AS INTEGER), CAST(6    AS INTEGER)),
        (CAST(4  AS INTEGER), CAST('zero_or_unspecified' AS VARCHAR(30)), CAST('Ghi nhận 0 Hành khách'          AS VARCHAR(60)), CAST(0    AS INTEGER), CAST(0    AS INTEGER)),
        (CAST(5  AS INTEGER), CAST('missing'             AS VARCHAR(30)), CAST('Khuyết thông tin (NULL)'        AS VARCHAR(60)), CAST(NULL AS INTEGER), CAST(NULL AS INTEGER)),
        (CAST(6  AS INTEGER), CAST('out_of_range'        AS VARCHAR(30)), CAST('Ngoài chuẩn (<0 hoặc >6 khách)' AS VARCHAR(60)), CAST(NULL AS INTEGER), CAST(NULL AS INTEGER))
) AS t(PassengerGroupKey, GroupCode, GroupName, MinPassengers, MaxPassengers)
ORDER BY PassengerGroupKey
