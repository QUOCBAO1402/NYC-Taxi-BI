-- ==============================================================================
-- Script: 07_dim_passenger_group.sql (DuckDB)
-- Mô tả: Bảng Chiều Phân nhóm Hành khách (dds.Dim_PassengerGroup) phục vụ
--        Yêu cầu cơ bản 5 (6 nhóm + Unknown -1 = 7 dòng).
-- Schema: dds
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS dds;

DROP TABLE IF EXISTS dds.Dim_PassengerGroup;

CREATE TABLE dds.Dim_PassengerGroup (
    PassengerGroupKey                   INTEGER         PRIMARY KEY,
    GroupCode                           VARCHAR(30)     UNIQUE NOT NULL,
    GroupName                           VARCHAR(60)     NOT NULL,
    MinPassengers                       INTEGER         NULL,
    MaxPassengers                       INTEGER         NULL
);

INSERT INTO dds.Dim_PassengerGroup (PassengerGroupKey, GroupCode, GroupName, MinPassengers, MaxPassengers)
VALUES
    (-1, 'unknown',             'Unknown / Unspecified',          NULL, NULL),
    (1,  'solo',                '1 Hành khách (Solo)',            1,    1),
    (2,  'group_2_4',           'Nhóm 2–4 Hành khách',            2,    4),
    (3,  'group_5_plus',        'Nhóm 5–6 Hành khách',            5,    6),
    (4,  'zero_or_unspecified', 'Ghi nhận 0 Hành khách',          0,    0),
    (5,  'missing',             'Khuyết thông tin (NULL)',        NULL, NULL),
    (6,  'out_of_range',        'Ngoài chuẩn (<0 hoặc >6 khách)', NULL, NULL);
