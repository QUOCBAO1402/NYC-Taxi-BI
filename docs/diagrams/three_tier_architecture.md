# Sơ đồ Kiến trúc 3 Tầng Kho Dữ liệu NYC Yellow Taxi

```mermaid
flowchart TD
    subgraph TIER1["TIER 1: NGUỒN DỮ LIỆU THÔ VÀ PREPARATION"]
        A1["24 Tệp Parquet Prepared<br/>(89,888,448 dòng)"]
        A2["24 Tệp Parquet Quarantine<br/>(3,874 dòng vi phạm)"]
        A3["Taxi Zones Lookup (CSV)<br/>(265 LocationID)"]
        A4["Taxi Zones Shapefile<br/>(263 Polygons - EPSG:2263)"]
        A5["Code Mappings & Dictionary<br/>(Vendor, Payment, RateCode)"]
    end

    subgraph TIER2["TIER 2: TẦNG TRUNG GIAN STAGING (Schema: stg)"]
        B1["stg.yellow_tripdata<br/>(Bảng đệm nạp bulk nhanh)"]
        B2["stg.quarantine_tripdata<br/>(Lưu vết dữ liệu lỗi cách ly)"]
        B3["stg.taxi_zone_lookup<br/>(Bảng đệm thông tin vùng)"]
        B4["stg.batch_run<br/>(Audit log & Quản lý batch nạp)"]
    end

    subgraph TIER3["TIER 3: KHO DỮ LIỆU ĐA CHIỀU DDS (Schema: dds)"]
        subgraph DIMS["Conformed Dimensions"]
            C1["dds.Dim_Date<br/>(Phân cấp: Ngày-Tháng-Năm)"]
            C2["dds.Dim_Time<br/>(Khung giờ & Cao điểm)"]
            C3["dds.Dim_Location<br/>(Borough, Zone, Polygon flag)"]
            C4["dds.Dim_Vendor<br/>(CMT, Curb/VTS, Myle, Helix)"]
            C5["dds.Dim_PaymentType<br/>(Cash, Credit, Flex Fare)"]
            C6["dds.Dim_RateCode<br/>(Standard, JFK, Newark,...)"]
            C7["dds.Dim_PassengerGroup<br/>(Solo, 2-4, 5+, Missing)"]
        end
        subgraph FACT["Transactional Fact Table"]
            D1["dds.Fact_Taxi_Trip<br/>(Grain: 1 cuốc xe hoàn tất)"]
        end
    end

    subgraph CONSUMPTION["TẦNG KHAI THÁC & TRỰC QUAN HÓA (BI)"]
        E1["Power BI Dashboards<br/>(Hiệu suất, Bản đồ GIS, Top N tuyến)"]
        E2["Báo cáo Phân tích Nâng cao<br/>(MoM/YoY, Root Cause T5 vs T6)"]
        E3["Truy vấn OLAP & Phân tích Đa chiều"]
    end

    A1 -->|Bulk Insert / Fast Load| B1
    A2 -->|Bulk Insert| B2
    A3 -->|CSV Import| B3
    A5 -->|Seed Metadata| DIMS

    B1 -->|Làm sạch, Sinh Surrogate Key| D1
    B3 -->|Lookup Clean| C3

    C1 -->|1:N Khóa ngoại| D1
    C2 -->|1:N Khóa ngoại| D1
    C3 -->|1:N Khóa ngoại| D1
    C4 -->|1:N Khóa ngoại| D1
    C5 -->|1:N Khóa ngoại| D1
    C6 -->|1:N Khóa ngoại| D1
    C7 -->|1:N Khóa ngoại| D1

    D1 --> E1
    D1 --> E2
    D1 --> E3
```
