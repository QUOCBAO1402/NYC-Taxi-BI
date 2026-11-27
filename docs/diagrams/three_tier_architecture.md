# Sơ đồ Kiến trúc Tổng thể Kho Dữ liệu (DuckDB + dbt + Mage.ai + OLAP + Power BI)

```mermaid
flowchart TD
    subgraph TIER1["TIER 1: NGUỒN DỮ LIỆU GỐC (data/)"]
        A1["24 Tệp Parquet Yellow Taxi<br/>2024 (19 cột) & 2025 (20 cột)<br/>89.892.322 bản ghi (~1,52 GB)"]
        A2["Taxi Zones Lookup (CSV)<br/>265 LocationID"]
        A3["Taxi Zones Boundary (Shapefile)<br/>263 Polygons (EPSG:2263)"]
    end

    subgraph CTRL["CONTROL & METADATA (Schema: etl)"]
        M1["etl.metadata<br/>(source_name, lset, cet)"]
        M2["etl.batch_run<br/>(file SHA-256, rows, status)"]
    end

    subgraph TIER2["TIER 2: STAGING LAYER (DuckDB Schema: stage)"]
        B1["stage.yellow_tripdata<br/>(89.888.448 dòng hợp lệ)"]
        B2["stage.quarantine_tripdata<br/>(3.874 dòng vi phạm cứng)"]
        B3["stage.taxi_zone_lookup<br/>(265 vùng)"]
        B4["stage.taxi_zone_boundary<br/>(263 GeoJSON EPSG:4326)"]
    end

    subgraph TIER3["TIER 3: DIMENSIONAL DATA STORE (dbt → Schema: dds)"]
        subgraph DIMS["7 Conformed Dimensions (Sentinel Key = -1)"]
            C1["dds.Dim_Date (763 dòng)"]
            C2["dds.Dim_Time (1.441 dòng)"]
            C3["dds.Dim_Location (266 dòng)"]
            C4["dds.Dim_Vendor (5 dòng)"]
            C5["dds.Dim_PaymentType (8 dòng)"]
            C6["dds.Dim_RateCode (8 dòng)"]
            C7["dds.Dim_PassengerGroup (7 dòng)"]
        end
        D1["dds.Fact_Taxi_Trip<br/>(TripKey SHA-256, 10 FKs, Measures, Flags)"]
    end

    subgraph TIER4["TIER 4: OLAP CUBE LAYER (dbt → Schema: olap)"]
        O1["olap.cube_trip_revenue<br/>(ROLLUP Time/Zone × CUBE Vendor/Payment)"]
        O2["olap.cube_pickup_dropoff_time<br/>(ROLLUP Date × TimeOfDay/Hour)"]
        O3["olap.cube_passenger_rate<br/>(ROLLUP Month × CUBE Group/Rate/Distance)"]
        O4["olap.agg_routes_monthly & agg_zone_spatial"]
    end

    subgraph BI["TẦNG KHAI THÁC & BI (data/exports/parquet/ → Power BI)"]
        E1["Parquet Export (ZSTD)<br/>+ taxi_zones_wgs84.geojson"]
        E2["Power BI Desktop<br/>(4 trang Dashboard & DAX)"]
        E3["5 Phép toán OLAP trên DuckDB<br/>(Roll-up, Drill-down, Slice, Dice, Pivot)"]
    end

    A1 -->|Mage.ai Data Loader + DuckDB SQL| B1
    A1 -->|Tách 3 quy tắc cứng| B2
    A2 -->|read_csv_auto| B3
    A3 -->|DuckDB spatial ST_Read| B4
    M1 -.->|Watermark lset/cet| B1
    B1 -.->|Ghi Audit Log| M2

    B1 -->|dbt Transform & Lookup| D1
    B3 -->|dbt SCD1| C3
    B4 -->|Join LocationID| C3

    C1 & C2 & C3 & C4 & C5 & C6 & C7 -->|1:N FK NOT NULL| D1

    D1 --> O1 & O2 & O3 & O4
    O1 & O2 & O3 & O4 -->|Mage.ai Data Exporter COPY TO PARQUET| E1
    E1 -->|Get Data → Parquet| E2
    O1 & O2 & O3 --> E3
```
