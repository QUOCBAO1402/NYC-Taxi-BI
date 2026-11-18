# Đặc tả Kiến trúc Kho Dữ liệu 3 Tầng (3-Tier Architecture)

Tài liệu này mô tả chi tiết kiến trúc tổng thể 3 tầng (**Data Sources ➔ Staging Layer ➔ Dimensional Data Store**) cho hệ thống Kho dữ liệu Phân tích NYC Yellow Taxi giai đoạn 2024–2025, đáp ứng tiêu chuẩn của đề cương đồ án **CSC12107 (HCMUS)**.

---

## 1. Sơ đồ Kiến trúc Tổng thể (Overall Architecture)

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                 TIER 1: DATA SOURCES                                   │
│  ┌───────────────────────────┐  ┌───────────────────────────┐  ┌─────────────────────┐ │
│  │ 24 Files Parquet Prepared │  │ 24 Files Quarantine      │  │ Zone Lookup (CSV)   │ │
│  │ (89,888,448 dòng)         │  │ (3,874 dòng vi phạm)      │  │ & Shapefile (263)   │ │
│  └─────────────┬─────────────┘  └─────────────┬─────────────┘  └──────────┬──────────┘ │
└────────────────┼──────────────────────────────┼───────────────────────────┼────────────┘
                 │                              │                           │
                 │ Bulk Insert / Parquet Load   │ Bulk Insert               │ CSV Seed
                 ▼                              ▼                           ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              TIER 2: STAGING LAYER (Schema: stg)                       │
│  ┌───────────────────────────┐  ┌───────────────────────────┐  ┌─────────────────────┐ │
│  │ stg.yellow_tripdata       │  │ stg.quarantine_tripdata   │  │ stg.taxi_zone_lookup│ │
│  │ (Lưu trữ tạm thô)         │  │ (Lưu vết lỗi cách ly)     │  │ (Dữ liệu tham chiếu)│ │
│  └─────────────┬─────────────┘  └───────────────────────────┘  └──────────┬──────────┘ │
│                │                                                          │            │
│                │  Audit & Batch Control: stg.batch_run                    │            │
└────────────────┼──────────────────────────────────────────────────────────┼────────────┘
                 │                                                          │
                 │ Transformation, Business Cleansing, Surrogate Key Gen    │
                 ▼                                                          ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        TIER 3: DIMENSIONAL DATA STORE (Schema: dds)                    │
│                                                                                        │
│     ┌──────────────────────────────────────────────────────────────────────────┐       │
│     │                           CONFORMED DIMENSIONS                           │       │
│     │  • dds.Dim_Date            • dds.Dim_Vendor        • dds.Dim_PassengerGroup│       │
│     │  • dds.Dim_Time            • dds.Dim_PaymentType                          │       │
│     │  • dds.Dim_Location        • dds.Dim_RateCode                             │       │
│     └────────────────────────────────────┬─────────────────────────────────────┘       │
│                                          │ 1:N Foreign Keys                            │
│                                          ▼                                             │
│     ┌──────────────────────────────────────────────────────────────────────────┐       │
│     │                           TRANSACTIONAL FACT                             │       │
│     │  • dds.Fact_Taxi_Trip (TripKey, Measures, Lineage, Surrogate Keys)       │       │
│     └──────────────────────────────────────────────────────────────────────────┘       │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Chi tiết Từng Tầng Kiến trúc (Detailed Tier Specifications)

### 2.1. Tier 1: Nguồn Dữ liệu (Data Sources)
Tầng dữ liệu nguồn bao gồm các tệp dữ liệu đã qua tiền xử lý tại `dataset-clean`:
1. **Dữ liệu chuyến đi Prepared (`yellow_taxi_trip_YYYY-MM_prepared.parquet`):**
   - 24 tệp Parquet nén Zstandard, gồm 89.888.448 bản ghi đã được chuẩn hóa tên cột theo `snake_case`, bổ sung các cờ kiểm tra chất lượng `quality_flags` và nhóm hành khách `passenger_count_group`.
2. **Dữ liệu chuyến đi cách ly (`yellow_taxi_trip_YYYY-MM_quarantine.parquet`):**
   - 24 tệp Parquet cách ly 3.874 dòng vi phạm 3 quy tắc bất khả kháng (`pickup ngoài 2024–2025`, `dropoff < pickup`, `trùng lặp hoàn toàn dư thừa`).
3. **Dữ liệu danh mục và ranh giới không gian:**
   - `taxi_zone_lookup_clean.csv`: 265 vùng taxi NYC.
   - `taxi_zones` (Shapefile: `.shp, .shx, .dbf, .prj, .cpg`): 263 polygon vùng không gian với hệ tọa độ NAD83 / New York Long Island (EPSG: 2263).
   - `code_mappings.csv`: Bảng ánh xạ nhãn cho `vendor_id`, `payment_type`, `rate_code_id`.

---

### 2.2. Tier 2: Tầng Trung gian (Staging Layer - Schema `stg`)

Tầng Staging đóng vai trò vùng đệm (landing & staging zone) trong hệ quản trị cơ sở dữ liệu (Microsoft SQL Server):

* **Nguyên tắc thiết kế Tầng Staging:**
  - **Phi ràng buộc (No Constraint Overhead):** Không thiết lập Primary Key, Foreign Key hay Unique Constraint để đảm bảo tốc độ nạp dữ liệu lớn (Bulk Load / Fast BCP) đạt hiệu năng cao nhất.
  - **Tương thích kiểu dữ liệu (Schema Compatibility):** Kiểu dữ liệu tương thích trực tiếp với dữ liệu Parquet đầu ra, đảm bảo nạp dữ liệu không bị lỗi ép kiểu (conversion error).
  - **Bảo toàn dấu vết (Full Data Lineage):** Lưu trữ đầy đủ 4 trường truy vết nguồn: `source_file`, `source_row_number`, `source_file_year`, `source_file_month`, kết hợp cùng trường `stg_loaded_at` (thời điểm nạp vào Staging).

* **Các bảng trong Schema `stg`:**
  1. `stg.yellow_tripdata`: Lưu trữ toàn bộ các cuốc xe từ các tệp `_prepared.parquet`.
  2. `stg.quarantine_tripdata`: Lưu trữ các cuốc xe từ các tệp `_quarantine.parquet` cùng lý do cách ly (`quarantine_reason`) để phục vụ đối soát, kiểm toán và báo cáo lỗi dữ liệu.
  3. `stg.taxi_zone_lookup`: Bảng đệm nạp từ `taxi_zone_lookup_clean.csv`.
  4. `stg.batch_run`: Bảng quản lý trạng thái thực thi từng đợt nạp ETL (Batch ID, Start Time, End Time, Status, Rows Loaded, Error Message).

---

### 2.3. Tier 3: Tầng Kho Dữ liệu Đa chiều (Dimensional Data Store - Schema `dds`)

Tầng DDS là đích đến cuối cùng của dữ liệu, được tổ chức theo mô hình hình sao (**Star Schema**) được tối ưu hóa cho phân tích trực tuyến (OLAP) và kết nối trực tiếp đến Power BI:

* **Nguyên tắc thiết kế Tầng DDS:**
  - **Khóa thay thế (Surrogate Key Architecture):** Mọi bảng Dimension và Fact đều sử dụng khóa chính dạng số nguyên tự tăng (`INT` hoặc `BIGINT IDENTITY(1,1)`), tách biệt hoàn toàn với khóa tự nhiên (Business / Natural Keys) từ nguồn.
  - **Bảo đảm toàn vẹn tham chiếu (Referential Integrity):** Bảng Fact thiết lập Foreign Key chặt chẽ tới tất cả các bảng Dimension.
  - **Xử lý giá trị rỗng/lỗi bằng dòng Unknown (-1):** Mọi bảng Dimension đều có một bản ghi mặc định với `Key = -1` (ví dụ: `Unknown / N/A`). Bất kỳ dòng Fact nào có khóa ngoại bị `NULL` ở Staging sẽ được ETL map vào giá trị `-1`, đảm bảo phép `INNER JOIN` khi truy vấn hay dựng dashboard không bao giờ bị rớt dòng.
  - **Làm sạch nghiệp vụ (Business Cleansing at Loading):**
    + Tính toán các cột phái sinh: `duration_minutes`, `speed_mph`.
    + Phân loại cờ giao dịch: Đánh dấu cờ cuốc hợp lệ (`is_valid_for_kpi`), cuốc âm (`is_negative_charge`), cuốc 0 dặm/0 phút.

* **Các bảng trong Schema `dds`:**
  1. `dds.Fact_Taxi_Trip`: Bảng sự kiện giao dịch từng cuốc xe.
  2. `dds.Dim_Date`: Chiều Ngày (sinh tự động từ 2024-01-01 đến 2025-12-31).
  3. `dds.Dim_Time`: Chiều Thời gian trong ngày (24 giờ, 1.440 phút).
  4. `dds.Dim_Location`: Chiều Địa lý (265 zone, Borough, Zone, ServiceZone, cờ có bản đồ).
  5. `dds.Dim_Vendor`: Chiều Nhà cung cấp TPEP (CMT, Curb Mobility/VTS, Myle, Helix).
  6. `dds.Dim_PaymentType`: Chiều Phương thức thanh toán (Tiền mặt, Thẻ tín dụng, Flex Fare,...).
  7. `dds.Dim_RateCode`: Chiều Biểu giá cước (Standard, JFK, Newark, Negotiated,...).
  8. `dds.Dim_PassengerGroup`: Chiều Nhóm hành khách (Solo, 2-4, 5+, Missing, Zero).

---

## 3. Quy trình Kiểm soát Chất lượng và Đối soát (Quality & Reconciliation Flow)

Kiến trúc 3 tầng tích hợp sẵn 3 lớp phòng vệ chất lượng dữ liệu:

1. **Lớp 1 (Source ➔ Staging):**
   - Đối soát số dòng: $\text{Rows}_{\text{Parquet Prepared}} = \text{Rows}_{\text{stg.yellow\_tripdata}}$.
   - Đối soát tổng tiền: $\sum \text{total\_amount}_{\text{Parquet}} = \sum \text{total\_amount}_{\text{stg}}$ (sai số $\le 0.01$ USD).
2. **Lớp 2 (Staging ➔ DDS):**
   - Toàn vẹn khóa ngoại: Đảm bảo không có bất kỳ dòng Fact nào trỏ tới khóa không tồn tại ở Dimension.
   - Kiểm tra tính hợp lệ của Measure: Khoảng cách, thời lượng, tiền cước được đối soát theo từng tháng.
3. **Lớp 3 (DDS ➔ Dashboard):**
   - DAX Measures áp dụng đúng các bộ lọc đã định nghĩa trong tài liệu Nghiệp vụ (ví dụ: Tỷ lệ Tip chỉ tính trên Thẻ tín dụng; Tốc độ chỉ tính trên cuốc dương hợp lệ).

---

## 4. Bảng Tổng hợp Công nghệ và Lưu trữ (Technology & Storage Matrix)

| Tầng | Định dạng / Nền tảng | Công cụ đề xuất | Quy mô dữ liệu |
| :--- | :--- | :--- | :--- |
| **Tier 1 (Source)** | Parquet ZSTD, CSV, Shapefile | File System / Data Lake | ~1.5 GB nén |
| **Tier 2 (Staging)** | SQL Server (`stg` schema) | SQL Server 2019/2022 / Azure SQL | ~12 - 15 GB uncompressed |
| **Tier 3 (DDS)** | SQL Server (`dds` schema, Columnstore Index) | SQL Server Data Warehouse / Power BI DirectLake/Import | ~5 - 8 GB có Clustered Columnstore |

---

*Tài liệu này là căn cứ kiến trúc chính thức cho các kịch bản DDL SQL và tài liệu Source-to-Target Mapping trong Phase 2.*
