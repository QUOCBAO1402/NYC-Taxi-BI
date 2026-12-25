-- ==============================================================================
-- Script: 04_stg_batch_run.sql (DuckDB)
-- Mô tả: Bảng kiểm toán vận hành ETL & Chất lượng dữ liệu động:
--        1. etl.batch_run     : Lịch sử mẻ nạp theo tệp nguồn (stage_name, lset/cet,
--                               SHA-256, số dòng, tổng tiền đối soát, trạng thái)
--        2. etl.dq_rules      : Danh mục quy tắc DQ động (nhóm R/A/F, Severity 1-5,
--                               action REJECT/SUSPECT, is_enabled)
--        3. etl.dq_audit_log  : Nhật ký tổng hợp vi phạm theo mẻ cho cả 2 nhánh
--                               Reject (Severity 4-5) và Suspect (Severity 1-3)
-- Schema: etl
-- ==============================================================================

CREATE SCHEMA IF NOT EXISTS etl;

CREATE SEQUENCE IF NOT EXISTS etl.seq_batch_id START 1;
CREATE SEQUENCE IF NOT EXISTS etl.seq_audit_id START 1;

CREATE TABLE IF NOT EXISTS etl.batch_run (
    batch_id                            BIGINT          PRIMARY KEY DEFAULT nextval('etl.seq_batch_id'),
    batch_name                          VARCHAR         NOT NULL,
    stage_name                          VARCHAR         NOT NULL DEFAULT 'stage_load',
    source_name                         VARCHAR         NOT NULL,
    source_file                         VARCHAR         NOT NULL,
    source_file_sha256                  VARCHAR(64)     NOT NULL,
    source_file_year                    SMALLINT        NULL,
    source_file_month                   TINYINT         NULL,
    lset                                TIMESTAMP       NULL,
    cet                                 TIMESTAMP       NULL,
    status                              VARCHAR         NOT NULL, -- 'RUNNING', 'SUCCESS', 'FAILED'
    rows_read                           BIGINT          NULL,
    rows_loaded_stage                   BIGINT          NULL,
    rows_quarantined                    BIGINT          NULL,
    total_amount_sum                    DOUBLE          NULL,
    started_at                          TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at                        TIMESTAMP       NULL,
    error_message                       VARCHAR         NULL,
    load_config                         VARCHAR         NULL
);

-- Nâng cấp tương thích ngược nếu tệp warehouse.duckdb đã tồn tại từ phiên bản trước
ALTER TABLE etl.batch_run ADD COLUMN IF NOT EXISTS stage_name VARCHAR DEFAULT 'stage_load';
ALTER TABLE etl.batch_run ADD COLUMN IF NOT EXISTS lset TIMESTAMP;
ALTER TABLE etl.batch_run ADD COLUMN IF NOT EXISTS cet TIMESTAMP;
ALTER TABLE etl.batch_run ADD COLUMN IF NOT EXISTS load_config VARCHAR;

-- Mốc mẻ Staging mà tầng DDS hiện tại được dựng từ đó (ghi sau khi cổng DDS đạt)
CREATE TABLE IF NOT EXISTS etl.dds_checkpoint (batch_id BIGINT);

-- Bảng quy tắc chất lượng dữ liệu động (Bonus Tuần 9: nhóm R/A/F, Severity 1-5)
CREATE TABLE IF NOT EXISTS etl.dq_rules (
    rule_code                           VARCHAR         PRIMARY KEY,
    rule_name                           VARCHAR         NOT NULL,
    rule_group                          VARCHAR(1)      NOT NULL, -- 'R'=Reject/Range, 'A'=Anomaly, 'F'=Financial/Field
    severity_level                      TINYINT         NOT NULL, -- 1 (Info/Low) -> 5 (Critical Reject)
    action                              VARCHAR(10)     NOT NULL, -- 'REJECT' (Sev 4-5) | 'SUSPECT' (Sev 1-3)
    threshold_value                     DOUBLE          NULL,
    description                         VARCHAR         NOT NULL,
    is_enabled                          BOOLEAN         NOT NULL DEFAULT TRUE,
    updated_at                          TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO etl.dq_rules (rule_code, rule_name, rule_group, severity_level, action, threshold_value, description, is_enabled)
VALUES
    ('R01_OUTSIDE_SCOPE',         'pickup_outside_2024_2025_scope', 'R', 5, 'REJECT',  NULL,  'Thời điểm đón khách NULL hoặc nằm ngoài biên phạm vi phân tích', TRUE),
    ('R02_DROPOFF_BEFORE_PICKUP', 'dropoff_before_pickup',          'R', 5, 'REJECT',  0.0,   'Thời điểm trả khách NULL hoặc nhỏ hơn thời điểm đón khách',      TRUE),
    ('R03_EXACT_DUPLICATE',       'exact_duplicate_surplus',        'R', 4, 'REJECT',  1.0,   'Bản ghi dư trùng lặp hoàn toàn 100% mọi cột trên cùng tệp',      TRUE),
    ('A01_SPEED_OVER_80_MPH',     'speed_over_80_mph',              'A', 3, 'SUSPECT', 80.0,  'Tốc độ trung bình chuyến vượt ngưỡng 80 mph (nhiễu GPS/đồng hồ)', TRUE),
    ('A02_EXTREME_DISTANCE',      'extreme_distance',               'A', 3, 'SUSPECT', 100.0, 'Quãng đường ghi nhận vượt ngưỡng 100 dặm (ngoại lệ GPS)',         TRUE),
    ('A03_NON_POSITIVE_DISTANCE', 'non_positive_distance',          'A', 2, 'SUSPECT', 0.0,   'Quãng đường <= 0 dặm (chuyến hủy/chờ tại chỗ hoặc lỗi đồng hồ)', TRUE),
    ('F01_NON_POSITIVE_TOTAL',    'non_positive_total',             'F', 2, 'SUSPECT', 0.0,   'Tổng tiền <= 0 USD (giao dịch hoàn/hủy/tranh chấp hoặc miễn phí)', TRUE),
    ('F02_ZERO_PASSENGER',        'zero_passenger',                 'F', 1, 'SUSPECT', 0.0,   'Số hành khách ghi nhận bằng 0 (không nhập khi mở đồng hồ)',       TRUE),
    ('F03_MISSING_PASSENGER',     'missing_passenger',              'F', 1, 'SUSPECT', NULL,  'Số hành khách NULL (đặc thù nhóm thanh toán Flex Fare = 0)',      TRUE),
    ('F04_EXTREME_TOTAL',         'extreme_total',                  'F', 3, 'SUSPECT', 10000.0, 'Tổng tiền vượt ngưỡng 10.000 USD (lỗi ghi nhận giá trị, loại khỏi KPI hợp lệ)', TRUE)
ON CONFLICT (rule_code) DO NOTHING;

-- Bảng nhật ký kiểm toán chất lượng dữ liệu tổng hợp (Reject Sev 4-5 & Suspect Sev 1-3)
CREATE TABLE IF NOT EXISTS etl.dq_audit_log (
    audit_id                            BIGINT          PRIMARY KEY DEFAULT nextval('etl.seq_audit_id'),
    batch_id                            BIGINT          NOT NULL,
    source_file                         VARCHAR         NOT NULL,
    source_file_year                    SMALLINT        NULL,
    source_file_month                   TINYINT         NULL,
    rule_code                           VARCHAR         NOT NULL,
    rule_group                          VARCHAR(1)      NOT NULL,
    severity_level                      TINYINT         NOT NULL,
    action                              VARCHAR(10)     NOT NULL, -- 'REJECT' | 'SUSPECT'
    affected_rows                       BIGINT          NOT NULL,
    total_rows_in_batch                 BIGINT          NOT NULL,
    affected_pct                        DOUBLE          NOT NULL,
    logged_at                           TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP
);
