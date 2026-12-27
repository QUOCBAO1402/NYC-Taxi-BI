# Sơ đồ Mô hình Hình sao DDS (Star Schema Diagram – DuckDB)

```mermaid
erDiagram
    Dim_Date ||--o{ Fact_Taxi_Trip : "PickupDateKey / DropoffDateKey"
    Dim_Time ||--o{ Fact_Taxi_Trip : "PickupTimeKey / DropoffTimeKey"
    Dim_Location ||--o{ Fact_Taxi_Trip : "PickupLocationKey / DropoffLocationKey"
    Dim_Vendor ||--o{ Fact_Taxi_Trip : "VendorKey"
    Dim_PaymentType ||--o{ Fact_Taxi_Trip : "PaymentTypeKey"
    Dim_RateCode ||--o{ Fact_Taxi_Trip : "RateCodeKey"
    Dim_PassengerGroup ||--o{ Fact_Taxi_Trip : "PassengerGroupKey"

    Dim_Date {
        INTEGER DateKey PK "YYYYMMDD (-1: Unknown)"
        DATE FullDate UK "2024-01-01 to 2026-01-31"
        SMALLINT Year
        TINYINT Quarter
        VARCHAR QuarterName
        TINYINT Month
        VARCHAR MonthName
        VARCHAR YearMonth
        TINYINT Day
        TINYINT DayOfWeekISO "1=Mon..7=Sun"
        VARCHAR DayName
        BOOLEAN IsWeekend
        BOOLEAN IsHoliday
    }

    Dim_Time {
        INTEGER TimeKey PK "HHMM 0..2359 (-1: Unknown)"
        TIME TimeValue
        TINYINT Hour
        TINYINT Minute
        VARCHAR TimeLabel "HH:MM"
        VARCHAR TimeOfDay
        BOOLEAN IsRushHour
    }

    Dim_Location {
        INTEGER LocationKey PK "Surrogate Key (-1: Unknown)"
        INTEGER LocationID UK "Natural Key 1..265"
        VARCHAR Borough
        VARCHAR Zone
        VARCHAR ServiceZone
        BOOLEAN HasPolygonGeometry "FALSE for 264/265"
        VARCHAR GeometryGeoJSON "WGS84 EPSG:4326"
    }

    Dim_Vendor {
        INTEGER VendorKey PK "Surrogate Key (-1: Unknown)"
        INTEGER VendorID UK "1, 2, 6, 7"
        VARCHAR VendorName
        VARCHAR VendorAbbreviation "CMT, VTS/Curb, Myle, Helix"
    }

    Dim_PaymentType {
        INTEGER PaymentTypeKey PK "Surrogate Key (-1: Unknown)"
        INTEGER PaymentTypeID UK "0..6"
        VARCHAR PaymentTypeName
        BOOLEAN IsDigitalPayment
    }

    Dim_RateCode {
        INTEGER RateCodeKey PK "Surrogate Key (-1: Unknown)"
        INTEGER RateCodeID UK "1..6, 99"
        VARCHAR RateCodeName
        BOOLEAN IsFlatRate
    }

    Dim_PassengerGroup {
        INTEGER PassengerGroupKey PK "Surrogate Key (-1: Unknown)"
        VARCHAR GroupCode UK "solo, group_2_4, group_5_plus,..."
        VARCHAR GroupName
        INTEGER MinPassengers
        INTEGER MaxPassengers
    }

    Fact_Taxi_Trip {
        VARCHAR TripKey PK "SHA-256 deterministic key"
        INTEGER PickupDateKey FK
        INTEGER DropoffDateKey FK
        INTEGER PickupTimeKey FK
        INTEGER DropoffTimeKey FK
        INTEGER PickupLocationKey FK
        INTEGER DropoffLocationKey FK
        INTEGER VendorKey FK
        INTEGER PaymentTypeKey FK
        INTEGER RateCodeKey FK
        INTEGER PassengerGroupKey FK
        BIGINT passenger_count
        DOUBLE trip_distance_miles
        VARCHAR trip_distance_bucket
        DOUBLE fare_amount_usd
        DOUBLE extra_usd
        DOUBLE mta_tax_usd
        DOUBLE tip_amount_usd
        DOUBLE tolls_amount_usd
        DOUBLE improvement_surcharge_usd
        DOUBLE congestion_surcharge_usd
        DOUBLE airport_fee_usd
        DOUBLE cbd_congestion_fee_usd
        DOUBLE total_amount_usd
        DOUBLE duration_seconds
        DOUBLE duration_minutes
        DOUBLE speed_mph
        VARCHAR store_and_forward_flag
        BOOLEAN source_has_cbd_column
        BOOLEAN is_tip_eligible
        BOOLEAN is_speed_eligible
        BOOLEAN is_valid_for_kpi
        VARCHAR quality_flags
        VARCHAR source_file
        BIGINT source_row_number
        TIMESTAMP dw_loaded_at
    }
```
