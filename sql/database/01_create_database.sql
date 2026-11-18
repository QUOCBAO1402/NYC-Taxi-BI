-- ==============================================================================
-- Script: 01_create_database.sql
-- Mô tả: Khởi tạo cơ sở dữ liệu Kho dữ liệu NYC Taxi và tạo 2 schema:
--        1. stg : Schema tầng trung gian (Staging Layer)
--        2. dds : Schema tầng kho dữ liệu đa chiều (Dimensional Data Store)
-- Dự án: NYC Yellow Taxi BI Project (CSC12107 - HCMUS)
-- ==============================================================================

USE master;
GO

IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = N'NYC_Taxi_DW')
BEGIN
    CREATE DATABASE NYC_Taxi_DW
    COLLATE Vietnamese_CI_AS;
    PRINT 'Đã tạo cơ sở dữ liệu NYC_Taxi_DW thành công.';
END
ELSE
BEGIN
    PRINT 'Cơ sở dữ liệu NYC_Taxi_DW đã tồn tại.';
END
GO

USE NYC_Taxi_DW;
GO

-- 1. Tạo Schema cho tầng Staging
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = N'stg')
BEGIN
    EXEC('CREATE SCHEMA stg AUTHORIZATION dbo;');
    PRINT 'Đã tạo schema stg thành công.';
END
GO

-- 2. Tạo Schema cho tầng DDS
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = N'dds')
BEGIN
    EXEC('CREATE SCHEMA dds AUTHORIZATION dbo;');
    PRINT 'Đã tạo schema dds thành công.';
END
GO
