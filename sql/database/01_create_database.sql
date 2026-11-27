-- ==============================================================================
-- Script: 01_create_database.sql (DuckDB)
-- Mô tả: Khởi tạo các schema chuẩn Seminar (Topic 1-3) trong warehouse.duckdb:
--        1. etl   : Control & Metadata (etl.metadata watermark lset/cet, etl.batch_run)
--        2. stage : Tầng trung gian tiếp nhận trực tiếp 30 tệp nguồn gốc từ data/
--        3. dds   : Kho dữ liệu đa chiều Star Schema (1 Fact + 7 Dimensions)
--        4. olap  : Tầng OLAP Cube tổng hợp sẵn (ROLLUP / CUBE / GROUPING SETS)
-- Dự án: NYC Yellow Taxi BI Project (CSC12107 - HCMUS)
-- ==============================================================================

-- Cấu hình bộ nhớ & tràn đĩa an toàn cho 89,89 triệu dòng (Seminar Topic 1 - Lỗi #14)
SET memory_limit = '4GB';
SET temp_directory = './tmp/duckdb_spill';

CREATE SCHEMA IF NOT EXISTS etl;
CREATE SCHEMA IF NOT EXISTS stage;
CREATE SCHEMA IF NOT EXISTS dds;
CREATE SCHEMA IF NOT EXISTS olap;

-- Bảng quản lý watermark nạp incremental theo đúng mẫu Seminar Topic 2
CREATE TABLE IF NOT EXISTS etl.metadata (
    source_name VARCHAR PRIMARY KEY,
    lset        TIMESTAMP NOT NULL,
    cet         TIMESTAMP NOT NULL
);

INSERT INTO etl.metadata (source_name, lset, cet)
VALUES
    ('yellow_tripdata_2024', TIMESTAMP '1900-01-01 00:00:00', TIMESTAMP '1900-01-01 00:00:00'),
    ('yellow_tripdata_2025', TIMESTAMP '1900-01-01 00:00:00', TIMESTAMP '1900-01-01 00:00:00'),
    ('taxi_zone_lookup',     TIMESTAMP '1900-01-01 00:00:00', TIMESTAMP '1900-01-01 00:00:00'),
    ('taxi_zone_boundary',   TIMESTAMP '1900-01-01 00:00:00', TIMESTAMP '1900-01-01 00:00:00')
ON CONFLICT (source_name) DO NOTHING;
