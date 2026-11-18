-- ==============================================================================
-- Script: reconcile_staging_to_dds.sql
-- Mô tả: Kịch bản đối soát dữ liệu (Data Reconciliation Script) giữa tầng Staging
--        (stg.yellow_tripdata) và tầng kho dữ liệu DDS (dds.Fact_Taxi_Trip).
-- Mục tiêu: Đảm bảo không thất thoát dòng và bảo toàn 100% doanh thu (sai số <= 0.01 USD).
-- Thư mục: tests/reconciliation/
-- ==============================================================================

USE NYC_Taxi_DW;
GO

PRINT '==============================================================================';
PRINT 'BẮT ĐẦU ĐỐI SOÁT DỮ LIỆU TẦNG STAGING VÀ TẦNG KHO DỮ LIỆU DDS';
PRINT '==============================================================================';

-- 1. ĐỐI SOÁT TỔNG SỐ LƯỢNG DÒNG (ROW COUNT RECONCILIATION)
DECLARE @StgRows BIGINT, @DdsRows BIGINT, @RowDelta BIGINT;

SELECT @StgRows = COUNT(*) FROM stg.yellow_tripdata;
SELECT @DdsRows = COUNT(*) FROM dds.Fact_Taxi_Trip;
SET @RowDelta = @StgRows - @DdsRows;

PRINT 'Tổng số dòng trong stg.yellow_tripdata : ' + FORMAT(@StgRows, 'N0');
PRINT 'Tổng số dòng trong dds.Fact_Taxi_Trip   : ' + FORMAT(@DdsRows, 'N0');
PRINT 'Chênh lệch số dòng (Delta)              : ' + FORMAT(@RowDelta, 'N0');

IF @RowDelta = 0
    PRINT '[PASS] Đối soát số dòng: Hoàn toàn khớp nhau (100% bảo toàn).';
ELSE
    PRINT '[FAIL] Đối soát số dòng: Phát hiện chênh lệch dòng giữa Staging và DDS!';

PRINT '------------------------------------------------------------------------------';

-- 2. ĐỐI SOÁT TỔNG DOANH THU TOÀN BỘ (TOTAL AMOUNT RECONCILIATION)
DECLARE @StgTotal FLOAT, @DdsTotal FLOAT, @AmountDelta FLOAT;

SELECT @StgTotal = SUM(total_amount_usd) FROM stg.yellow_tripdata;
SELECT @DdsTotal = SUM(CAST(total_amount_usd AS FLOAT)) FROM dds.Fact_Taxi_Trip;
SET @AmountDelta = ABS(@StgTotal - @DdsTotal);

PRINT 'Tổng tiền Total Amount trong Staging : ' + FORMAT(@StgTotal, 'C', 'en-US');
PRINT 'Tổng tiền Total Amount trong DDS     : ' + FORMAT(@DdsTotal, 'C', 'en-US');
PRINT 'Sai lệch tổng tiền (Delta)           : ' + FORMAT(@AmountDelta, 'N4') + ' USD';

IF @AmountDelta <= 0.0100
    PRINT '[PASS] Đối soát doanh thu: Sai lệch nằm trong ngưỡng cho phép (<= 0.01 USD).';
ELSE
    PRINT '[FAIL] Đối soát doanh thu: Sai lệch vượt quá 0.01 USD!';

PRINT '------------------------------------------------------------------------------';

-- 3. ĐỐI SOÁT CHI TIẾT TỪNG KHOẢN TIỀN THÀNH PHẦN (COMPONENT RECONCILIATION)
SELECT 
    'fare_amount' AS Component,
    SUM(s.fare_amount_usd) AS Staging_Sum,
    SUM(CAST(d.fare_amount_usd AS FLOAT)) AS DDS_Sum,
    ABS(SUM(s.fare_amount_usd) - SUM(CAST(d.fare_amount_usd AS FLOAT))) AS Delta
FROM stg.yellow_tripdata s
CROSS JOIN (SELECT SUM(CAST(fare_amount_usd AS FLOAT)) AS fare_amount_usd FROM dds.Fact_Taxi_Trip) d
GROUP BY d.fare_amount_usd

UNION ALL

SELECT 
    'tip_amount' AS Component,
    SUM(s.tip_amount_usd) AS Staging_Sum,
    SUM(CAST(d.tip_amount_usd AS FLOAT)) AS DDS_Sum,
    ABS(SUM(s.tip_amount_usd) - SUM(CAST(d.tip_amount_usd AS FLOAT))) AS Delta
FROM stg.yellow_tripdata s
CROSS JOIN (SELECT SUM(CAST(tip_amount_usd AS FLOAT)) AS tip_amount_usd FROM dds.Fact_Taxi_Trip) d
GROUP BY d.tip_amount_usd

UNION ALL

SELECT 
    'tolls_amount' AS Component,
    SUM(s.tolls_amount_usd) AS Staging_Sum,
    SUM(CAST(d.tolls_amount_usd AS FLOAT)) AS DDS_Sum,
    ABS(SUM(s.tolls_amount_usd) - SUM(CAST(d.tolls_amount_usd AS FLOAT))) AS Delta
FROM stg.yellow_tripdata s
CROSS JOIN (SELECT SUM(CAST(tolls_amount_usd AS FLOAT)) AS tolls_amount_usd FROM dds.Fact_Taxi_Trip) d
GROUP BY d.tolls_amount_usd;

PRINT '==============================================================================';
PRINT 'HOÀN THÀNH QUY TRÌNH ĐỐI SOÁT.';
PRINT '==============================================================================';
GO
