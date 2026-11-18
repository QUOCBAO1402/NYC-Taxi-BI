# Đặc tả Ánh xạ Staging sang Kho Dữ liệu Đa chiều DDS (STTM: Staging ➔ DDS)

Tài liệu này quy định chi tiết công thức chuyển đổi (Transformation Rules), sinh khóa thay thế (Surrogate Key generation), tra cứu khóa ngoại (Dimension Lookups) và tính toán các độ đo phái sinh từ bảng `stg.yellow_tripdata` sang bảng `dds.Fact_Taxi_Trip`.

---

## 1. Bảng Ánh xạ Toàn diện (Staging ➔ Fact_Taxi_Trip)

| STT | Cột đích trong `dds.Fact_Taxi_Trip` | Kiểu đích | Nguồn từ `stg.yellow_tripdata` | Bảng tra cứu (Lookup Dim) | Biểu thức / Công thức chuyển đổi SQL |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **TripKey** | `BIGINT` | *(Hệ thống sinh)* | - | `IDENTITY(1,1)` tự tăng. |
| 2 | **PickupDateKey** | `INT` | `pickup_datetime` | `dds.Dim_Date` | `ISNULL(CAST(CONVERT(VARCHAR(8), pickup_datetime, 112) AS INT), -1)` |
| 3 | **DropoffDateKey** | `INT` | `dropoff_datetime` | `dds.Dim_Date` | `ISNULL(CAST(CONVERT(VARCHAR(8), dropoff_datetime, 112) AS INT), -1)` |
| 4 | **PickupTimeKey** | `INT` | `pickup_datetime` | `dds.Dim_Time` | `ISNULL((DATEPART(HOUR, pickup_datetime)*100) + DATEPART(MINUTE, pickup_datetime), -1)` |
| 5 | **DropoffTimeKey** | `INT` | `dropoff_datetime` | `dds.Dim_Time` | `ISNULL((DATEPART(HOUR, dropoff_datetime)*100) + DATEPART(MINUTE, dropoff_datetime), -1)` |
| 6 | **PickupLocationKey**| `INT` | `pickup_location_id` | `dds.Dim_Location` | `ISNULL(dim.LocationKey, -1)` (JOIN qua `LocationID`) |
| 7 | **DropoffLocationKey**| `INT` | `dropoff_location_id`| `dds.Dim_Location` | `ISNULL(dim.LocationKey, -1)` (JOIN qua `LocationID`) |
| 8 | **VendorKey** | `INT` | `vendor_id` | `dds.Dim_Vendor` | `ISNULL(dim.VendorKey, -1)` (JOIN qua `VendorID`) |
| 9 | **PaymentTypeKey** | `INT` | `payment_type` | `dds.Dim_PaymentType`| `ISNULL(dim.PaymentTypeKey, -1)` (JOIN qua `PaymentTypeID`) |
| 10 | **RateCodeKey** | `INT` | `rate_code_id` | `dds.Dim_RateCode` | `ISNULL(dim.RateCodeKey, -1)` (JOIN qua `RateCodeID`) |
| 11 | **PassengerGroupKey**| `INT` | `passenger_count_group`| `dds.Dim_PassengerGroup`| `ISNULL(dim.PassengerGroupKey, -1)` (JOIN qua `GroupCode`) |
| 12 | **passenger_count** | `TINYINT` | `passenger_count` | - | `CAST(passenger_count AS TINYINT)` (NULL giữ nguyên) |
| 13 | **trip_distance_miles**| `DECIMAL(10,2)`| `trip_distance_miles` | - | `CAST(ROUND(trip_distance_miles, 2) AS DECIMAL(10,2))` |
| 14 | **fare_amount_usd** | `DECIMAL(10,2)`| `fare_amount_usd` | - | `CAST(ROUND(fare_amount_usd, 2) AS DECIMAL(10,2))` |
| 15 | **extra_usd** | `DECIMAL(10,2)`| `extra_usd` | - | `CAST(ROUND(extra_usd, 2) AS DECIMAL(10,2))` |
| 16 | **mta_tax_usd** | `DECIMAL(10,2)`| `mta_tax_usd` | - | `CAST(ROUND(mta_tax_usd, 2) AS DECIMAL(10,2))` |
| 17 | **tip_amount_usd** | `DECIMAL(10,2)`| `tip_amount_usd` | - | `CAST(ROUND(tip_amount_usd, 2) AS DECIMAL(10,2))` |
| 18 | **tolls_amount_usd**| `DECIMAL(10,2)`| `tolls_amount_usd` | - | `CAST(ROUND(tolls_amount_usd, 2) AS DECIMAL(10,2))` |
| 19 | **improvement_surcharge_usd**| `DECIMAL(10,2)`| `improvement_surcharge_usd`| - | `CAST(ROUND(improvement_surcharge_usd, 2) AS DECIMAL(10,2))` |
| 20 | **congestion_surcharge_usd**| `DECIMAL(10,2)`| `congestion_surcharge_usd`| - | `CAST(ROUND(congestion_surcharge_usd, 2) AS DECIMAL(10,2))` |
| 21 | **airport_fee_usd** | `DECIMAL(10,2)`| `airport_fee_usd` | - | `CAST(ROUND(airport_fee_usd, 2) AS DECIMAL(10,2))` |
| 22 | **cbd_congestion_fee_usd**| `DECIMAL(10,2)`| `cbd_congestion_fee_usd`| - | `CAST(ROUND(cbd_congestion_fee_usd, 2) AS DECIMAL(10,2))` |
| 23 | **total_amount_usd**| `DECIMAL(10,2)`| `total_amount_usd` | - | `CAST(ROUND(total_amount_usd, 2) AS DECIMAL(10,2))` |
| 24 | **duration_seconds**| `INT` | `pickup_datetime, dropoff_datetime` | - | `DATEDIFF(SECOND, pickup_datetime, dropoff_datetime)` |
| 25 | **duration_minutes**| `DECIMAL(10,2)`| `duration_seconds` | - | `CAST(ROUND(DATEDIFF(SECOND, pickup_datetime, dropoff_datetime) / 60.0, 2) AS DECIMAL(10,2))` |
| 26 | **speed_mph** | `DECIMAL(10,2)`| `trip_distance_miles, duration_seconds` | - | `CASE WHEN DATEDIFF(SECOND, pickup_datetime, dropoff_datetime) > 0 THEN CAST(ROUND(trip_distance_miles / (DATEDIFF(SECOND, pickup_datetime, dropoff_datetime) / 3600.0), 2) AS DECIMAL(10,2)) ELSE 0 END` |
| 27 | **store_and_forward_flag**| `CHAR(1)` | `store_and_forward_flag`| - | `LEFT(store_and_forward_flag, 1)` |
| 28 | **source_file** | `VARCHAR(100)` | `source_file` | - | Giữ nguyên tên tệp nguồn |
| 29 | **source_row_number**| `BIGINT` | `source_row_number` | - | Giữ nguyên vị trí dòng ban đầu |
| 30 | **quality_flags** | `VARCHAR(500)` | `quality_flags` | - | Giữ nguyên danh sách cờ kiểm tra chất lượng |
| 31 | **is_valid_for_kpi**| `BIT` | `total_amount_usd, trip_distance_miles, duration_seconds, speed_mph` | - | `CASE WHEN total_amount_usd > 0 AND trip_distance_miles > 0 AND DATEDIFF(SECOND, pickup_datetime, dropoff_datetime) > 0 AND (trip_distance_miles / (DATEDIFF(SECOND, pickup_datetime, dropoff_datetime) / 3600.0)) <= 80 THEN 1 ELSE 0 END` |
| 32 | **dw_loaded_at** | `DATETIME2(0)` | *(Hệ thống sinh)* | - | `SYSDATETIME()` |

---

## 2. Kịch bản SQL ETL mẫu (Template ETL Query)

```sql
INSERT INTO dds.Fact_Taxi_Trip (
    PickupDateKey, DropoffDateKey, PickupTimeKey, DropoffTimeKey,
    PickupLocationKey, DropoffLocationKey, VendorKey, PaymentTypeKey, RateCodeKey, PassengerGroupKey,
    passenger_count, trip_distance_miles, fare_amount_usd, extra_usd, mta_tax_usd,
    tip_amount_usd, tolls_amount_usd, improvement_surcharge_usd, congestion_surcharge_usd,
    airport_fee_usd, cbd_congestion_fee_usd, total_amount_usd,
    duration_seconds, duration_minutes, speed_mph,
    store_and_forward_flag, source_file, source_row_number, quality_flags, is_valid_for_kpi
)
SELECT
    -- Date Keys
    ISNULL(dp.DateKey, -1) AS PickupDateKey,
    ISNULL(dd.DateKey, -1) AS DropoffDateKey,

    -- Time Keys
    ISNULL((DATEPART(HOUR, s.pickup_datetime)*100) + DATEPART(MINUTE, s.pickup_datetime), -1) AS PickupTimeKey,
    ISNULL((DATEPART(HOUR, s.dropoff_datetime)*100) + DATEPART(MINUTE, s.dropoff_datetime), -1) AS DropoffTimeKey,

    -- Location Keys
    ISNULL(lp.LocationKey, -1) AS PickupLocationKey,
    ISNULL(ld.LocationKey, -1) AS DropoffLocationKey,

    -- Categorical Dimensions
    ISNULL(v.VendorKey, -1) AS VendorKey,
    ISNULL(p.PaymentTypeKey, -1) AS PaymentTypeKey,
    ISNULL(r.RateCodeKey, -1) AS RateCodeKey,
    ISNULL(g.PassengerGroupKey, -1) AS PassengerGroupKey,

    -- Base Measures
    CAST(s.passenger_count AS TINYINT),
    CAST(ROUND(s.trip_distance_miles, 2) AS DECIMAL(10,2)),
    CAST(ROUND(s.fare_amount_usd, 2) AS DECIMAL(10,2)),
    CAST(ROUND(s.extra_usd, 2) AS DECIMAL(10,2)),
    CAST(ROUND(s.mta_tax_usd, 2) AS DECIMAL(10,2)),
    CAST(ROUND(s.tip_amount_usd, 2) AS DECIMAL(10,2)),
    CAST(ROUND(s.tolls_amount_usd, 2) AS DECIMAL(10,2)),
    CAST(ROUND(s.improvement_surcharge_usd, 2) AS DECIMAL(10,2)),
    CAST(ROUND(s.congestion_surcharge_usd, 2) AS DECIMAL(10,2)),
    CAST(ROUND(s.airport_fee_usd, 2) AS DECIMAL(10,2)),
    CAST(ROUND(s.cbd_congestion_fee_usd, 2) AS DECIMAL(10,2)),
    CAST(ROUND(s.total_amount_usd, 2) AS DECIMAL(10,2)),

    -- Derived Measures
    DATEDIFF(SECOND, s.pickup_datetime, s.dropoff_datetime) AS duration_seconds,
    CAST(ROUND(DATEDIFF(SECOND, s.pickup_datetime, s.dropoff_datetime) / 60.0, 2) AS DECIMAL(10,2)) AS duration_minutes,
    CASE 
        WHEN DATEDIFF(SECOND, s.pickup_datetime, s.dropoff_datetime) > 0 
        THEN CAST(ROUND(s.trip_distance_miles / (DATEDIFF(SECOND, s.pickup_datetime, s.dropoff_datetime) / 3600.0), 2) AS DECIMAL(10,2))
        ELSE 0 
    END AS speed_mph,

    -- Degenerate & Lineage
    LEFT(s.store_and_forward_flag, 1),
    s.source_file,
    s.source_row_number,
    s.quality_flags,

    -- Business Validity Flag
    CASE 
        WHEN s.total_amount_usd > 0 
         AND s.trip_distance_miles > 0 
         AND DATEDIFF(SECOND, s.pickup_datetime, s.dropoff_datetime) > 0 
         AND (s.trip_distance_miles / (DATEDIFF(SECOND, s.pickup_datetime, s.dropoff_datetime) / 3600.0)) <= 80 
        THEN 1 ELSE 0 
    END AS is_valid_for_kpi

FROM stg.yellow_tripdata s
LEFT JOIN dds.Dim_Date dp ON dp.DateKey = CAST(CONVERT(VARCHAR(8), s.pickup_datetime, 112) AS INT)
LEFT JOIN dds.Dim_Date dd ON dd.DateKey = CAST(CONVERT(VARCHAR(8), s.dropoff_datetime, 112) AS INT)
LEFT JOIN dds.Dim_Location lp ON lp.LocationID = s.pickup_location_id
LEFT JOIN dds.Dim_Location ld ON ld.LocationID = s.dropoff_location_id
LEFT JOIN dds.Dim_Vendor v ON v.VendorID = s.vendor_id
LEFT JOIN dds.Dim_PaymentType p ON p.PaymentTypeID = s.payment_type
LEFT JOIN dds.Dim_RateCode r ON r.RateCodeID = s.rate_code_id
LEFT JOIN dds.Dim_PassengerGroup g ON g.GroupCode = s.passenger_count_group;
```
