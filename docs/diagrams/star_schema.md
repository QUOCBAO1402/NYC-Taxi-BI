# Sơ đồ Mô hình Hình sao DDS (Star Schema Diagram)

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
        int DateKey PK "YYYYMMDD (-1: Unknown)"
        date FullDate
        smallint Year
        tinyint Quarter
        varchar QuarterName
        tinyint Month
        varchar MonthName
        varchar YearMonth
        tinyint Day
        tinyint DayOfWeek
        varchar DayName
        bit IsWeekend
        bit IsHoliday
    }

    Dim_Time {
        int TimeKey PK "HHMM (-1: Unknown)"
        time TimeValue
        tinyint Hour
        tinyint Minute
        varchar TimeOfDay
        bit IsRushHour
    }

    Dim_Location {
        int LocationKey PK "Surrogate Key (-1: Unknown)"
        int LocationID UK "Natural Key (1-265)"
        varchar Borough
        varchar Zone
        varchar ServiceZone
        bit HasPolygonGeometry "1: Polygon, 0: 264/265"
    }

    Dim_Vendor {
        int VendorKey PK "Surrogate Key (-1: Unknown)"
        int VendorID UK "Natural Key (1,2,6,7)"
        varchar VendorName
        varchar VendorAbbreviation "CMT, VTS/Curb, Myle, Helix"
    }

    Dim_PaymentType {
        int PaymentTypeKey PK "Surrogate Key (-1: Unknown)"
        int PaymentTypeID UK "Natural Key (0-6)"
        varchar PaymentTypeName
        bit IsDigitalPayment
    }

    Dim_RateCode {
        int RateCodeKey PK "Surrogate Key (-1: Unknown)"
        int RateCodeID UK "Natural Key (1-6, 99)"
        varchar RateCodeName
        bit IsFlatRate
    }

    Dim_PassengerGroup {
        int PassengerGroupKey PK "Surrogate Key (-1: Unknown)"
        varchar GroupCode "solo, group_2_4, group_5_plus,..."
        varchar GroupName
        tinyint MinPassengers
        tinyint MaxPassengers
    }

    Fact_Taxi_Trip {
        bigint TripKey PK "Surrogate Key IDENTITY"
        int PickupDateKey FK
        int DropoffDateKey FK
        int PickupTimeKey FK
        int DropoffTimeKey FK
        int PickupLocationKey FK
        int DropoffLocationKey FK
        int VendorKey FK
        int PaymentTypeKey FK
        int RateCodeKey FK
        int PassengerGroupKey FK
        tinyint passenger_count
        decimal trip_distance_miles
        decimal fare_amount_usd
        decimal extra_usd
        decimal mta_tax_usd
        decimal tip_amount_usd
        decimal tolls_amount_usd
        decimal improvement_surcharge_usd
        decimal congestion_surcharge_usd
        decimal airport_fee_usd
        decimal cbd_congestion_fee_usd
        decimal total_amount_usd
        int duration_seconds
        decimal duration_minutes
        decimal speed_mph
        char store_and_forward_flag
        varchar source_file
        bigint source_row_number
        varchar quality_flags
        bit is_valid_for_kpi
    }
```
