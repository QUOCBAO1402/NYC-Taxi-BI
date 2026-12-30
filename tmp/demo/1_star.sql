-- @ 1. Hình sao có 1 bảng Fact và 7 bảng Dimension
SELECT 'Fact_Taxi_Trip' AS bang, COUNT(*) AS so_dong FROM dds.Fact_Taxi_Trip
UNION ALL SELECT 'Dim_Date', COUNT(*) FROM dds.Dim_Date
UNION ALL SELECT 'Dim_Time', COUNT(*) FROM dds.Dim_Time
UNION ALL SELECT 'Dim_Location', COUNT(*) FROM dds.Dim_Location
UNION ALL SELECT 'Dim_Vendor', COUNT(*) FROM dds.Dim_Vendor
UNION ALL SELECT 'Dim_PaymentType', COUNT(*) FROM dds.Dim_PaymentType
UNION ALL SELECT 'Dim_RateCode', COUNT(*) FROM dds.Dim_RateCode
UNION ALL SELECT 'Dim_PassengerGroup', COUNT(*) FROM dds.Dim_PassengerGroup;

-- @ 2. Một chuyến xe trong Fact: chỉ thấy mã
SELECT PickupDateKey, PickupTimeKey, PickupLocationKey, DropoffLocationKey,
       VendorKey, PaymentTypeKey, total_amount_usd
FROM dds.Fact_Taxi_Trip
WHERE PickupDateKey = 20240129 AND PickupTimeKey = 2350
  AND PickupLocationKey = 137 AND DropoffLocationKey = 234;

-- @ 3. Cũng chuyến đó sau khi nối Dimension: đọc được bằng chữ
SELECT d.FullDate AS ngay_don, t.Hour AS gio_don, lp.Zone AS vung_don, ld.Zone AS vung_tra,
       v.VendorAbbreviation AS hang, p.PaymentTypeName AS thanh_toan, f.total_amount_usd AS tong_tien
FROM dds.Fact_Taxi_Trip f
JOIN dds.Dim_Date d         ON f.PickupDateKey = d.DateKey
JOIN dds.Dim_Time t         ON f.PickupTimeKey = t.TimeKey
JOIN dds.Dim_Location lp    ON f.PickupLocationKey = lp.LocationKey
JOIN dds.Dim_Location ld    ON f.DropoffLocationKey = ld.LocationKey
JOIN dds.Dim_Vendor v       ON f.VendorKey = v.VendorKey
JOIN dds.Dim_PaymentType p  ON f.PaymentTypeKey = p.PaymentTypeKey
WHERE f.PickupDateKey = 20240129 AND f.PickupTimeKey = 2350
  AND f.PickupLocationKey = 137 AND f.DropoffLocationKey = 234;

-- @ 4. Dòng -1: các chuyến thiếu loại giá cước vẫn được giữ lại
SELECT r.RateCodeKey, r.RateCodeName AS loai_gia, COUNT(*) AS so_chuyen,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM dds.Fact_Taxi_Trip), 2) AS phan_tram
FROM dds.Fact_Taxi_Trip f JOIN dds.Dim_RateCode r ON f.RateCodeKey = r.RateCodeKey
WHERE f.RateCodeKey = -1 GROUP BY 1, 2;
