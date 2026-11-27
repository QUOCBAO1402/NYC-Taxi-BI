-- ==============================================================================
-- Script: 01_create_indexes.sql (DuckDB Storage & Query Optimization)
-- Mô tả: Chiến lược tối ưu hiệu năng truy vấn trên DuckDB Columnar OLAP.
--        Khác với SQL Server (Rowstore cần nhiều Nonclustered B-Tree Index),
--        DuckDB lưu trữ dạng cột với Min-Max Zone Maps tự động trên mỗi
--        Row Group (122.880 dòng) và thực thi vector hóa (SIMD).
--        Do đó:
--          1. KHÔNG tạo nhiều B-Tree Index trên bảng Fact ~90 triệu dòng
--             (tránh phình RAM/ổ cứng và chậm bước nạp).
--          2. Tối ưu Zone Map Pruning bằng cách sắp xếp vật lý bảng Fact theo
--             (PickupDateKey, PickupLocationKey) khi build trong dbt.
--          3. Tạo ART index có chọn lọc trên các cột lọc thường xuyên ở bảng
--             tầng Dimension và OLAP Cube có kích thước nhỏ/vừa.
-- ==============================================================================

-- ART Indexes trên các cột tra cứu tự nhiên và thuộc tính lọc của Dimensions
CREATE INDEX IF NOT EXISTS idx_dim_date_year_month     ON dds.Dim_Date (Year, Month);
CREATE INDEX IF NOT EXISTS idx_dim_time_hour           ON dds.Dim_Time (Hour, TimeOfDay);
CREATE INDEX IF NOT EXISTS idx_dim_location_borough    ON dds.Dim_Location (Borough, Zone);

-- ART Indexes trên bảng audit & metadata điều phối ETL
CREATE INDEX IF NOT EXISTS idx_batch_run_source_status ON etl.batch_run (source_file, status);
