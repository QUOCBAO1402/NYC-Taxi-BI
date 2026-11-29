# NYC-Taxi-BI

Đồ án môn **CSC12107 – Information Systems for Business Intelligence**, Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM. Nhóm 08 khảo sát dữ liệu Yellow Taxi tại New York trong hai năm **2024 và 2025** để chuẩn bị xây dựng hệ thống Business Intelligence.

## Kết quả giai đoạn 1

- [Báo cáo Word giai đoạn 1](docs/reports/phase-01-profiling/BaoCao_GiaiDoan1_Nhom08.docx)
- [Bằng chứng thống kê và kiểm tra](docs/reports/phase-01-profiling/evidence/)
- [Từ điển dữ liệu](metadata/data-dictionary/)
- [Quy tắc đánh giá chất lượng](metadata/data-quality/PHASE1_RULES.md)
- [Hướng dẫn chạy lại khảo sát](docs/reports/phase-01-profiling/REPRODUCING.md)

Đã khảo sát toàn bộ **89.892.322 bản ghi** trong 24 file tháng, bảng tra cứu 265 vùng và Shapefile 263 vùng. Nội dung gồm mô tả nguồn, kiểm tra schema, giá trị thiếu, phân bố dữ liệu, trùng lặp, ngoại lệ và khả năng ghép thông tin địa lý.

Các phát hiện chính:

- File 2024 có 19 cột; file 2025 có thêm `cbd_congestion_fee`.
- Tỷ lệ thiếu số hành khách tăng từ khoảng 9,94% lên 23,83%; nhóm thiếu gắn với `payment_type = 0` trong dữ liệu khảo sát.
- Có 5 bản ghi dư do trùng hoàn toàn; bộ thuộc tính thời gian và vùng chưa đủ làm khóa chuyến duy nhất.
- Có bất thường về thời gian, khoảng cách và tiền tệ cần xem xét trước khi tính chỉ tiêu.
- Mọi mã vùng chuyến đều khớp lookup; mã 264–265 không có hình học để vẽ bản đồ.

**44 kiểm tra đối soát đã đạt.** SHA-256 xác nhận cả 30 file dữ liệu nguồn giữ nguyên. Phân tích chưa sửa hoặc loại bỏ dòng dữ liệu; các đề xuất xử lý trong báo cáo dành cho giai đoạn sau.

## Dữ liệu nguồn

| Nguồn | Vị trí | Phạm vi |
|---|---|---|
| Yellow Taxi Trip Records | `data/Yellow Taxi Trip Record Data/` | 12 tháng năm 2024 và 12 tháng năm 2025 |
| Taxi Zones Lookup | `data/Taxi Zones Lookup/taxi+_zone_lookup.csv` | 265 mã vùng |
| Taxi Zones Boundary | `data/Taxi Zones Boundary/taxi_zones/` | 263 vùng, đủ SHP/SHX/DBF/PRJ/CPG |

Dữ liệu được công bố bởi [NYC Taxi and Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page). Phân tích dùng các file cục bộ đã có; không tải lại dữ liệu nguồn. Danh mục file và SHA-256 nằm trong [source_manifest.csv](metadata/data-dictionary/source_manifest.csv).

## Tổ chức dự án

| Thư mục | Nội dung |
|---|---|
| `docs/` | Đề bài, báo cáo, thiết kế và hướng dẫn |
| `etl/python/` | Mã profiling và vị trí phát triển Python ETL sau này |
| `metadata/` | Từ điển, quy tắc chất lượng và mapping |
| `tests/` | Kiểm tra dữ liệu và đối soát |
| `scripts/` | Dựng báo cáo và các tiện ích hỗ trợ |
| `sql/`, `olap/`, `dashboards/` | Vị trí triển khai kho, phân tích và Power BI ở các giai đoạn tiếp theo |
| `config/` | Cấu hình mẫu |

Một repository dùng chung cho cả ba giai đoạn. Báo cáo được chia theo lần nộp; mã nguồn dùng chung theo chức năng. Xem [cấu trúc dự án](docs/PROJECT_STRUCTURE.md) và [biên bản khởi tạo](docs/SETUP_REVIEW.md) để biết thiết kế ban đầu; các tài liệu này ghi nhận thời điểm khởi tạo, trước khi thực hiện profiling.

## Kết quả giai đoạn 2 (Phân tích yêu cầu & Thiết kế DDS + OLAP)

- [Báo cáo Word giai đoạn 2](docs/reports/phase-02-dds-design/Nhom08_22127107_23127182_23127192_22127328.docx)
- [Kiến trúc tổng thể DuckDB + dbt + Mage.ai + OLAP](docs/architecture/THREE_TIER_ARCHITECTURE.md)
- [Phân tích yêu cầu nghiệp vụ](docs/design/BUSINESS_REQUIREMENTS.md) & [Đặc tả DDS + OLAP Cube](docs/design/DDS_STAR_SCHEMA_DESIGN.md)
- [Thiết kế luồng ETL tự động](docs/design/ETL_WORKFLOW_DESIGN.md) & [Wireframe Dashboard Power BI](dashboards/design/DASHBOARD_UI_DESIGN.md)
- [DDL DuckDB](sql/), [Mô hình & truy vấn 5 phép toán OLAP](olap/) và [Kịch bản kiểm chứng tự động](tests/data-quality/verify_phase2_duckdb.py)

Toàn bộ thiết kế Giai đoạn 2 tuân thủ bộ công nghệ chuẩn Seminar (**DuckDB + dbt + Mage.ai + OLAP Cube + Export Parquet → Power BI**), đọc trực tiếp 30 tệp nguồn gốc từ `data/` và đã kiểm chứng đạt **100% PASS** trên DuckDB 2.0.0 (`16/16` kiểm tra toàn vẹn DDS + `8/8` đối soát Stage ↔ DDS ↔ OLAP + `9/9` truy vấn OLAP).

## Chạy lại và phát triển tiếp

Xem [REPRODUCING.md](docs/reports/phase-01-profiling/REPRODUCING.md) để chạy lại khảo sát Giai đoạn 1, hoặc chạy `python tests/data-quality/verify_phase2_duckdb.py` để kiểm chứng toàn bộ DDL, OLAP Cube và bộ kiểm thử Giai đoạn 2 trên DuckDB.

Giai đoạn 3 sẽ triển khai hoàn chỉnh dự án dbt + pipeline Mage.ai trên toàn bộ 89,89 triệu dòng, xuất bộ tệp Parquet/GeoJSON vào `data/exports/parquet/` và xây dựng 4 trang Dashboard trên Power BI Desktop. Dùng [config/.env.example](config/.env.example) làm mẫu cấu hình đường dẫn DuckDB/dbt/Mage.ai.

Dữ liệu nguồn, dữ liệu trung gian lớn, thư mục tạm và bí mật được loại trừ khỏi Git qua `.gitignore`.

