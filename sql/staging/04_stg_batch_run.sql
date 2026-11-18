-- ==============================================================================
-- Script: 04_stg_batch_run.sql
-- Mô tả: Tạo bảng quản lý tiến trình và lịch sử nạp dữ liệu ETL (Batch Audit Log)
--        cho các lần nạp từ tệp nguồn Parquet vào tầng Staging.
-- Schema: stg
-- ==============================================================================

USE NYC_Taxi_DW;
GO

IF OBJECT_ID('stg.batch_run', 'U') IS NOT NULL
BEGIN
    DROP TABLE stg.batch_run;
    PRINT 'Đã xóa bảng stg.batch_run cũ.';
END
GO

CREATE TABLE stg.batch_run (
    batch_id                            INT IDENTITY(1,1) PRIMARY KEY,
    batch_name                          VARCHAR(100)    NOT NULL,
    source_file                         VARCHAR(100)    NOT NULL,
    source_file_year                    SMALLINT        NOT NULL,
    source_file_month                   TINYINT         NOT NULL,
    status                              VARCHAR(20)     NOT NULL, -- 'RUNNING', 'SUCCESS', 'FAILED'
    rows_read                           BIGINT          NULL,
    rows_loaded_prepared                BIGINT          NULL,
    rows_loaded_quarantine              BIGINT          NULL,
    total_amount_sum                    FLOAT           NULL,
    started_at                          DATETIME2(0)    NOT NULL DEFAULT SYSDATETIME(),
    completed_at                        DATETIME2(0)    NULL,
    duration_seconds                    AS DATEDIFF(SECOND, started_at, completed_at),
    error_message                       NVARCHAR(MAX)   NULL
);
GO

PRINT 'Đã tạo bảng stg.batch_run thành công.';
GO
