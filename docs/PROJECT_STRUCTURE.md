# Cấu trúc dự án

Thiết kế dựa trên PDF đề bài 3 trang và cách chia ba lần nộp do bạn cung cấp. PDF không quy định riêng ba lần nộp Moodle hay tên thư mục; đây là lựa chọn tổ chức của dự án.

## Cây đầy đủ

~~~text
NYC-Taxi-BI/
|-- config/
|   +-- .env.example
|-- dashboards/
|   |-- analytics/
|   |   +-- .gitkeep
|   |-- dax/
|   |   +-- .gitkeep
|   |-- design/
|   |   +-- .gitkeep
|   |-- exports/
|   |   +-- large/
|   |       +-- .gitkeep
|   +-- powerbi/
|       +-- .gitkeep
|-- data/
|   |-- exports/
|   |   +-- .gitkeep
|   |-- intermediate/
|   |   +-- .gitkeep
|   |-- Taxi Zones Boundary/
|   |   +-- taxi_zones/
|   |       |-- taxi_zones.cpg
|   |       |-- taxi_zones.dbf
|   |       |-- taxi_zones.prj
|   |       |-- taxi_zones.shp
|   |       +-- taxi_zones.shx
|   |-- Taxi Zones Lookup/
|   |   +-- taxi+_zone_lookup.csv
|   +-- Yellow Taxi Trip Record Data/
|       |-- 2024/
|       |   +-- yellow_tripdata_2024-01.parquet ... -12.parquet (12 files)
|       +-- 2025/
|           +-- yellow_tripdata_2025-01.parquet ... -12.parquet (12 files)
|-- docs/
|   |-- architecture/
|   |   +-- .gitkeep
|   |-- deployment/
|   |   +-- .gitkeep
|   |-- design/
|   |   +-- .gitkeep
|   |-- diagrams/
|   |   +-- .gitkeep
|   |-- presentations/
|   |   +-- .gitkeep
|   |-- reports/
|   |   |-- phase-01-profiling/
|   |   |   +-- .gitkeep
|   |   |-- phase-02-dds-design/
|   |   |   +-- .gitkeep
|   |   +-- phase-03-final/
|   |       +-- .gitkeep
|   |-- requirements/
|   |   +-- BI_PROJECT_LAB_2627 (2).pdf
|   |-- team/
|   |   +-- .gitkeep
|   |-- PROJECT_STRUCTURE.md
|   +-- SETUP_REVIEW.md
|-- etl/
|   |-- pipelines/
|   |   +-- .gitkeep
|   |-- python/
|   |   +-- .gitkeep
|   +-- ssis/
|       +-- .gitkeep
|-- metadata/
|   |-- data-dictionary/
|   |   +-- .gitkeep
|   |-- data-quality/
|   |   +-- .gitkeep
|   |-- operations/
|   |   +-- .gitkeep
|   +-- source-to-target/
|       +-- .gitkeep
|-- olap/
|   |-- models/
|   |   +-- .gitkeep
|   +-- queries/
|       +-- .gitkeep
|-- scripts/
|   +-- .gitkeep
|-- sql/
|   |-- database/
|   |   +-- .gitkeep
|   |-- dds/
|   |   |-- dimensions/
|   |   |   +-- .gitkeep
|   |   +-- facts/
|   |       +-- .gitkeep
|   |-- indexes/
|   |   +-- .gitkeep
|   |-- procedures/
|   |   +-- .gitkeep
|   +-- staging/
|       +-- .gitkeep
|-- tests/
|   |-- data-quality/
|   |   +-- .gitkeep
|   |-- etl/
|   |   +-- .gitkeep
|   |-- fixtures/
|   |   +-- .gitkeep
|   |-- integration/
|   |   +-- .gitkeep
|   |-- reconciliation/
|   |   +-- .gitkeep
|   +-- unit/
|       +-- .gitkeep
|-- .gitignore
+-- README.md
~~~

Các thư mục lá rỗng có .gitkeep. Hai năm dữ liệu được thu gọn khi trình bày, không thay đổi file thực tế.

## Chức năng thư mục

| Thư mục | Mục đích |
|---|---|
| data/ | Giữ nguyên ba nguồn; intermediate/ chứa dữ liệu trung gian, exports/ chứa dữ liệu xuất lớn. |
| docs/requirements/ | Đề bài gốc. |
| docs/architecture/ | Kiến trúc Source → Staging → DDS và quyết định thiết kế. |
| docs/design/ | Yêu cầu nghiệp vụ, phân tích, grain, định nghĩa fact/dimension và DDS. |
| docs/diagrams/ | ERD, star/snowflake và sơ đồ luồng, gồm cả bản nguồn sơ đồ. |
| docs/team/ | Mã nhóm, MSSV, họ tên, phân công và đánh giá thành viên/toàn nhóm. |
| docs/reports/ | Báo cáo theo ba giai đoạn. |
| docs/deployment/ | Hướng dẫn thiết lập, triển khai và vận hành. |
| docs/presentations/ | Slide và tài liệu thuyết trình. |
| sql/database/ | Script database/schema khi triển khai. |
| sql/staging/ | DDL và SQL lớp Staging. |
| sql/dds/dimensions/ | Thiết kế và DDL dimension. |
| sql/dds/facts/ | DDL fact theo grain được duyệt. |
| sql/procedures/ | Stored procedures. |
| sql/indexes/ | Indexes và tối ưu. |
| etl/python/ | Mã khảo sát và ETL Python dùng chung. |
| etl/ssis/ | Solution, project và package SSIS thực. |
| etl/pipelines/ | Điều phối workflow, phụ thuộc và lịch chạy. |
| metadata/data-dictionary/ | Mô tả nguồn, schema, kiểu dữ liệu và ý nghĩa trường. |
| metadata/source-to-target/ | Mapping Source → Staging → DDS. |
| metadata/data-quality/ | Quy tắc chất lượng và xử lý lỗi. |
| metadata/operations/ | Thiết kế batch, lineage, audit và trạng thái tải. |
| olap/queries/ | SQL phân tích và các phép OLAP. |
| olap/models/ | Tài liệu/mô hình đa chiều; không mặc định yêu cầu SSAS. |
| dashboards/powerbi/ | PBIP và PBIX được lựa chọn theo dõi. |
| dashboards/dax/ | Measures DAX. |
| dashboards/design/ | Thiết kế và hướng dẫn dashboard. |
| dashboards/analytics/ | Phân tích nâng cao và bằng chứng diễn giải. |
| dashboards/exports/large/ | Bản xuất lớn, không theo dõi Git. |
| tests/unit/ | Kiểm thử đơn vị. |
| tests/integration/ | Kiểm thử tương tác thành phần. |
| tests/etl/ | Kiểm thử tải, chạy lại và workflow. |
| tests/data-quality/ | Kiểm thử chất lượng dữ liệu. |
| tests/reconciliation/ | Đối soát số dòng, chuyến và số tiền. |
| tests/fixtures/ | Dữ liệu kiểm thử nhỏ được quản lý bằng Git. |
| config/ | Cấu hình mẫu chung, không chứa bí mật. |
| scripts/ | PowerShell/Python hỗ trợ thiết lập và triển khai sau này. |

SQL kiểm thử đặt trong tests/ theo loại; SQL phân tích đặt trong olap/queries/. Cấu hình ETL dùng chung tại config/. Dictionary và mapping có bản chính trong metadata/; báo cáo tham chiếu để tránh trùng lặp.

## Ba giai đoạn và bước tiếp theo – chưa triển khai

| Giai đoạn | Công việc và vị trí dự kiến |
|---|---|
| 1 – Data Description & Data Profiling | Mô tả nguồn, schema inspection và dictionary tại metadata/data-dictionary/; mã khảo sát tại etl/python/; kết quả missing values, duplicates, outliers/anomalies, đánh giá chất lượng và báo cáo tại docs/reports/phase-01-profiling/. |
| 2 – Requirements Analysis & DDS Design | Xác định câu hỏi phân tích, grain, fact/dimension, hierarchy và measures; tài liệu tại docs/design/, docs/architecture/, docs/diagrams/, mapping và quy tắc tại metadata/; báo cáo tại docs/reports/phase-02-dds-design/. |
| 3 – Complete BI Project | Triển khai sql/, etl/, metadata/operations/, tests/, olap/, dashboards/; hướng dẫn tại docs/deployment/, báo cáo tại docs/reports/phase-03-final/, slide tại docs/presentations/. |

Mỗi lần nộp cần thông tin nhóm và đánh giá ở đầu theo đề. Mẫu tên bài nộp: MaNhom_MSSV1_MSSV2_MSSV3_MSSV4_MSSV5; điền thông tin thực tế trước khi nộp.

## Đối chiếu PDF

- Trang 1–2: khảo sát, mô tả nguồn và phân tích bất thường (5%).
- Trang 2, Basic Requirements (80%): số chuyến/hành khách theo ngày → tháng → năm; doanh thu theo borough/zone, vendor và thời gian; chuyến theo thanh toán/vùng/tháng; pickup/drop-off theo thời gian; nhóm hành khách theo rate code/khoảng cách; dashboard hiệu suất, top n tuyến và tổng doanh thu.
- Trang 2, Advanced Analytical Requirements (15%): tỷ lệ tip/tốc độ trung bình theo rate code; so sánh tháng 5–6 và giải thích; yếu tố tăng doanh thu/chuyến khi lượng chuyến ít đổi; so sánh tháng/năm trước; bản đồ pickup/drop-off, bảng doanh thu borough theo tháng và xu hướng theo giờ.
- Trang 2: DDS, Source → Staging → DDS, test suites, ETL tự động, thiết kế dashboard; triển khai metadata, tải Staging/Fact/Dimension, testing/validation.
- Trang 3: tiêu chí chấm profiling 5%, requirements/DDS 15%, ETL/loading 30%, report/OLAP/dashboard 35%, advanced 15%. Không cộng lẫn bảng này với cách nhóm 5%/80%/15% ở phần phân tích.

Chưa chốt mô hình, công thức doanh thu/tip/tốc độ, quy thuộc doanh thu theo pickup/drop-off hay ánh xạ vendor. Cần kiểm tra mã vendor thực tế 2024–2025 thay vì mặc định CMT/VTS trong đề bao phủ toàn bộ mã. Không thêm yêu cầu nghiệp vụ thành yêu cầu bắt buộc.

