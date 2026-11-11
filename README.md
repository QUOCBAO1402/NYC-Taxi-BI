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

## Chạy lại và phát triển tiếp

Xem [REPRODUCING.md](docs/reports/phase-01-profiling/REPRODUCING.md) để chuẩn bị Python và chạy lại các phép kiểm tra. Báo cáo được tạo thành file riêng; bìa gốc `report.docx` vẫn được giữ nguyên. Phần phân công và đánh giá thành viên trong báo cáo để trống để nhóm bổ sung.

Giai đoạn 2 sẽ xác định yêu cầu phân tích, định nghĩa chỉ tiêu và thiết kế DDS. Giai đoạn 3 sẽ triển khai kho dữ liệu, ETL, OLAP và dashboard. Hiện chưa tạo database, nạp SQL Server hoặc chạy SSIS.

Khi cần cấu hình kết nối ở giai đoạn triển khai, dùng [config/.env.example](config/.env.example) làm mẫu; các script profiling hiện tại không cần kết nối database.

Dữ liệu nguồn, dữ liệu trung gian lớn, thư mục tạm và bí mật đã được quy định trong `.gitignore`. Quy tắc này không xóa file trên máy. Dự án chưa được khởi tạo Git hay kết nối GitHub.

