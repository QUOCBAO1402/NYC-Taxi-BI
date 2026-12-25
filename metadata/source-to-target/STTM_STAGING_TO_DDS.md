# Đặc tả Ánh xạ Staging sang DDS & OLAP Cube (STTM: DuckDB Staging ➔ dbt DDS ➔ OLAP)

Tài liệu này đặc tả chi tiết công thức chuyển đổi **DuckDB SQL / dbt**, sinh khóa chính xác định (`TripKey`), tra cứu 10 khóa ngoại (`COALESCE(..., -1)`) và tính toán các độ đo phái sinh từ `stage.yellow_tripdata` sang `dds.Fact_Taxi_Trip`.

---

## 1. Bảng Ánh xạ `stage.yellow_tripdata` ➔ `dds.Fact_Taxi_Trip`

| STT | Cột đích (`dds.Fact_Taxi_Trip`) | Kiểu DuckDB | Nguồn (`stage.yellow_tripdata`) | Dim Lookup | Biểu thức DuckDB SQL / dbt |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | **`TripKey`** | `VARCHAR(64)` | `source_file, source_row_number` | - | `sha256(source_file \|\| '/' \|\| CAST(source_row_number AS VARCHAR))` |
| 2 | **`PickupDateKey`** | `INTEGER` | `pickup_datetime` | `dds.Dim_Date` | `COALESCE(dp.DateKey, -1)` (join `CAST(strftime(pickup_datetime, '%Y%m%d') AS INTEGER)`) |
| 3 | **`DropoffDateKey`** | `INTEGER` | `dropoff_datetime` | `dds.Dim_Date` | `COALESCE(dd.DateKey, -1)` (join `CAST(strftime(dropoff_datetime, '%Y%m%d') AS INTEGER)`) |
| 4 | **`PickupTimeKey`** | `INTEGER` | `pickup_datetime` | `dds.Dim_Time` | `COALESCE(tp.TimeKey, -1)` (join `EXTRACT(HOUR FROM pickup_datetime)*100 + EXTRACT(MINUTE FROM pickup_datetime)`) |
| 5 | **`DropoffTimeKey`** | `INTEGER` | `dropoff_datetime` | `dds.Dim_Time` | `COALESCE(td.TimeKey, -1)` (join `EXTRACT(HOUR FROM dropoff_datetime)*100 + EXTRACT(MINUTE FROM dropoff_datetime)`) |
| 6 | **`PickupLocationKey`** | `INTEGER` | `pickup_location_id` | `dds.Dim_Location` | `COALESCE(lp.LocationKey, -1)` (join `lp.LocationID = s.pickup_location_id`) |
| 7 | **`DropoffLocationKey`** | `INTEGER` | `dropoff_location_id` | `dds.Dim_Location` | `COALESCE(ld.LocationKey, -1)` (join `ld.LocationID = s.dropoff_location_id`) |
| 8 | **`VendorKey`** | `INTEGER` | `vendor_id` | `dds.Dim_Vendor` | `COALESCE(v.VendorKey, -1)` (join `v.VendorID = s.vendor_id`) |
| 9 | **`PaymentTypeKey`** | `INTEGER` | `payment_type` | `dds.Dim_PaymentType` | `COALESCE(p.PaymentTypeKey, -1)` (join `p.PaymentTypeID = s.payment_type`) |
| 10 | **`RateCodeKey`** | `INTEGER` | `rate_code_id` | `dds.Dim_RateCode` | `COALESCE(r.RateCodeKey, -1)` (join `r.RateCodeID = s.rate_code_id`) |
| 11 | **`PassengerGroupKey`** | `INTEGER` | `passenger_count` | `dds.Dim_PassengerGroup` | `CASE` ánh xạ sang `GroupCode` (`solo`, `group_2_4`, `group_5_plus`, `zero_or_unspecified`, `missing`, `out_of_range`) rồi join `COALESCE(g.PassengerGroupKey, -1)` |
| 12 | `passenger_count` | `BIGINT` | `passenger_count` | - | Giữ nguyên `BIGINT` (NULL giữ nguyên; không ép `TINYINT`) |
| 13 | `trip_distance_miles` | `DOUBLE` | `trip_distance_miles` | - | `CASE WHEN isfinite(trip_distance_miles) THEN trip_distance_miles ELSE NULL END` |
| 14 | `trip_distance_bucket` | `VARCHAR` | `trip_distance_miles` | - | `CASE WHEN trip_distance_miles IS NULL OR trip_distance_miles <= 0 THEN 'Invalid/Zero' WHEN trip_distance_miles < 1 THEN '< 1 mile' WHEN trip_distance_miles < 3 THEN '1-3 miles' WHEN trip_distance_miles < 5 THEN '3-5 miles' WHEN trip_distance_miles <= 10 THEN '5-10 miles' ELSE '> 10 miles' END` |
| 15–24 | Các cột tiền `*_usd` (10 cột) | `DOUBLE` | `fare_amount_usd` ... `total_amount_usd` | - | Giữ nguyên kiểu `DOUBLE` (nếu không hữu hạn đưa `NULL`); **không làm tròn làm lệch đối soát** |
| 25 | `duration_seconds` | `DOUBLE` | `pickup_datetime, dropoff_datetime` | - | `epoch(dropoff_datetime - pickup_datetime)` |
| 26 | `duration_minutes` | `DOUBLE` | `duration_seconds` | - | `epoch(dropoff_datetime - pickup_datetime) / 60.0` |
| 27 | `speed_mph` | `DOUBLE` | `trip_distance_miles, duration_seconds` | - | `CASE WHEN trip_distance_miles > 0 AND epoch(dropoff_datetime - pickup_datetime) > 0 THEN trip_distance_miles / (epoch(dropoff_datetime - pickup_datetime) / 3600.0) ELSE NULL END` |
| 28 | `store_and_forward_flag` | `VARCHAR(1)` | `store_and_forward_flag` | - | `LEFT(TRIM(store_and_forward_flag), 1)` |
| 29 | `source_has_cbd_column` | `BOOLEAN` | `source_has_cbd_column` | - | `COALESCE(source_has_cbd_column, FALSE)` |
| 30 | `is_tip_eligible` | `BOOLEAN` | `payment_type, fare_amount_usd, tip_amount_usd` | - | `COALESCE(payment_type = 1 AND fare_amount_usd > 0 AND tip_amount_usd >= 0, FALSE)` |
| 31 | `is_speed_eligible` | `BOOLEAN` | `trip_distance_miles, duration_seconds, quality_flags` | - | `COALESCE(trip_distance_miles > 0 AND duration_seconds > 0 AND NOT contains(quality_flags, 'speed_over_'), FALSE)` |
| 32 | `is_valid_for_kpi` | `BOOLEAN` | `total_amount_usd, is_speed_eligible, quality_flags` | - | `COALESCE(total_amount_usd > 0 AND is_speed_eligible AND NOT contains(quality_flags, 'extreme_total'), FALSE)` |
| 33 | `quality_flags` | `VARCHAR` | `quality_flags` | - | Giữ nguyên chuỗi cờ cảnh báo |
| 34–35 | `source_file`, `source_row_number` | `VARCHAR`, `BIGINT` | `source_file`, `source_row_number` | - | Truy vết nguồn gốc 100% |
| 36 | `dw_loaded_at` | `TIMESTAMP` | *(Hệ thống sinh)* | - | `CURRENT_TIMESTAMP` |

---

## 2. Mẫu Model dbt Chuẩn (`models/dds/fact_taxi_trip.sql` trên DuckDB)

```sql
{{ config(materialized='table', schema='dds') }}

WITH staged AS (
    SELECT
        s.*,
        epoch(s.dropoff_datetime - s.pickup_datetime) AS calc_duration_seconds,
        CASE
            WHEN s.trip_distance_miles > 0
             AND epoch(s.dropoff_datetime - s.pickup_datetime) > 0
            THEN s.trip_distance_miles / (epoch(s.dropoff_datetime - s.pickup_datetime) / 3600.0)
            ELSE NULL
        END AS calc_speed_mph,
        CASE
            WHEN s.passenger_count IS NULL THEN 'missing'
            WHEN s.passenger_count = 0 THEN 'zero_or_unspecified'
            WHEN s.passenger_count = 1 THEN 'solo'
            WHEN s.passenger_count BETWEEN 2 AND 4 THEN 'group_2_4'
            WHEN s.passenger_count BETWEEN 5 AND 6 THEN 'group_5_plus'
            ELSE 'out_of_range'
        END AS calc_passenger_group_code
    FROM {{ source('stage', 'yellow_tripdata') }} s
)
SELECT
    sha256(s.source_file || '/' || CAST(s.source_row_number AS VARCHAR)) AS TripKey,
    COALESCE(dp.DateKey, -1)             AS PickupDateKey,
    COALESCE(dd.DateKey, -1)             AS DropoffDateKey,
    COALESCE(tp.TimeKey, -1)             AS PickupTimeKey,
    COALESCE(td.TimeKey, -1)             AS DropoffTimeKey,
    COALESCE(lp.LocationKey, -1)         AS PickupLocationKey,
    COALESCE(ld.LocationKey, -1)         AS DropoffLocationKey,
    COALESCE(v.VendorKey, -1)            AS VendorKey,
    COALESCE(p.PaymentTypeKey, -1)       AS PaymentTypeKey,
    COALESCE(r.RateCodeKey, -1)          AS RateCodeKey,
    COALESCE(g.PassengerGroupKey, -1)    AS PassengerGroupKey,
    s.passenger_count,
    s.trip_distance_miles,
    CASE
        WHEN s.trip_distance_miles IS NULL OR s.trip_distance_miles <= 0 THEN 'Invalid/Zero'
        WHEN s.trip_distance_miles < 1  THEN '< 1 mile'
        WHEN s.trip_distance_miles < 3  THEN '1-3 miles'
        WHEN s.trip_distance_miles < 5  THEN '3-5 miles'
        WHEN s.trip_distance_miles <= 10 THEN '5-10 miles'
        ELSE '> 10 miles'
    END AS trip_distance_bucket,
    s.fare_amount_usd,
    s.extra_usd,
    s.mta_tax_usd,
    s.tip_amount_usd,
    s.tolls_amount_usd,
    s.improvement_surcharge_usd,
    s.congestion_surcharge_usd,
    s.airport_fee_usd,
    s.cbd_congestion_fee_usd,
    s.total_amount_usd,
    s.calc_duration_seconds              AS duration_seconds,
    s.calc_duration_seconds / 60.0       AS duration_minutes,
    s.calc_speed_mph                     AS speed_mph,
    LEFT(TRIM(s.store_and_forward_flag), 1) AS store_and_forward_flag,
    COALESCE(s.source_has_cbd_column, FALSE) AS source_has_cbd_column,
    COALESCE(s.payment_type = 1 AND s.fare_amount_usd > 0 AND s.tip_amount_usd >= 0, FALSE) AS is_tip_eligible,
    COALESCE(s.trip_distance_miles > 0 AND s.calc_duration_seconds > 0 AND NOT s.has_speed_flag, FALSE) AS is_speed_eligible,
    COALESCE(s.total_amount_usd > 0 AND s.trip_distance_miles > 0 AND s.calc_duration_seconds > 0 AND NOT s.has_speed_flag AND NOT s.has_extreme_total_flag, FALSE) AS is_valid_for_kpi,
    s.quality_flags,
    s.source_file,
    s.source_row_number,
    CURRENT_TIMESTAMP                    AS dw_loaded_at
FROM staged s
LEFT JOIN {{ ref('dim_date') }} dp
       ON dp.DateKey = CAST(strftime(s.pickup_datetime, '%Y%m%d') AS INTEGER)
LEFT JOIN {{ ref('dim_date') }} dd
       ON dd.DateKey = CAST(strftime(s.dropoff_datetime, '%Y%m%d') AS INTEGER)
LEFT JOIN {{ ref('dim_time') }} tp
       ON tp.TimeKey = (EXTRACT(HOUR FROM s.pickup_datetime)::INTEGER * 100 + EXTRACT(MINUTE FROM s.pickup_datetime)::INTEGER)
LEFT JOIN {{ ref('dim_time') }} td
       ON td.TimeKey = (EXTRACT(HOUR FROM s.dropoff_datetime)::INTEGER * 100 + EXTRACT(MINUTE FROM s.dropoff_datetime)::INTEGER)
LEFT JOIN {{ ref('dim_location') }} lp ON lp.LocationID = s.pickup_location_id
LEFT JOIN {{ ref('dim_location') }} ld ON ld.LocationID = s.dropoff_location_id
LEFT JOIN {{ ref('dim_vendor') }} v    ON v.VendorID = s.vendor_id
LEFT JOIN {{ ref('dim_payment_type') }} p ON p.PaymentTypeID = s.payment_type
LEFT JOIN {{ ref('dim_rate_code') }} r    ON r.RateCodeID = s.rate_code_id
LEFT JOIN {{ ref('dim_passenger_group') }} g ON g.GroupCode = s.calc_passenger_group_code
ORDER BY PickupDateKey, PickupLocationKey;
```
