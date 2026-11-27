-- ==============================================================================
-- Script: 04_stg_batch_run.sql (DuckDB)
-- Mô tả: Bảng audit log lịch sử từng mẻ nạp ETL theo tệp nguồn (SHA-256, số dòng,
--        tổng tiền đối soát, trạng thái) kết hợp với etl.metadata (lset/cet).
-- Schema: etl
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS etl;

CREATE SEQUENCE IF NOT EXISTS etl.seq_batch_id START 1;

CREATE TABLE IF NOT EXISTS etl.batch_run (
    batch_id                            BIGINT          PRIMARY KEY DEFAULT nextval('etl.seq_batch_id'),
    batch_name                          VARCHAR         NOT NULL,
    source_name                         VARCHAR         NOT NULL,
    source_file                         VARCHAR         NOT NULL,
    source_file_sha256                  VARCHAR(64)     NOT NULL,
    source_file_year                    SMALLINT        NULL,
    source_file_month                   TINYINT         NULL,
    status                              VARCHAR         NOT NULL, -- 'RUNNING', 'SUCCESS', 'FAILED'
    rows_read                           BIGINT          NULL,
    rows_loaded_stage                   BIGINT          NULL,
    rows_quarantined                    BIGINT          NULL,
    total_amount_sum                    DOUBLE          NULL,
    started_at                          TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at                        TIMESTAMP       NULL,
    error_message                       VARCHAR         NULL
);
