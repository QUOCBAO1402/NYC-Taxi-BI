# Biên bản khởi tạo – 11/11/2026

## A. Cây ban đầu

~~~text
NYC-Taxi-BI/
|-- data/
|   |-- Yellow Taxi Trip Record Data/
|   |   |-- 2024/ (12 Parquet tháng 01–12)
|   |   +-- 2025/ (12 Parquet tháng 01–12)
|   |-- Taxi Zones Lookup/taxi+_zone_lookup.csv
|   +-- Taxi Zones Boundary/taxi_zones/ (cpg, dbf, prj, shp, shx)
+-- docs/requirements/BI_PROJECT_LAB_2627 (2).pdf
~~~

## B–D. Cây hoàn chỉnh, giải thích và ba giai đoạn

Xem [PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md) để xem đầy đủ cây và mục đích từng thư mục, phân chia sản phẩm ba lần nộp.

## E. .gitignore

~~~gitignore
/data/Yellow Taxi Trip Record Data/
/data/Taxi Zones Lookup/
/data/Taxi Zones Boundary/

/data/intermediate/*
!/data/intermediate/.gitkeep
/data/exports/*
!/data/exports/.gitkeep
/dashboards/exports/large/*
!/dashboards/exports/large/.gitkeep

*.mdf
*.ndf
*.ldf
*.bak
*.trn
*.log
/logs/
/tmp/
/temp/
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
.ruff_cache/
.ipynb_checkpoints/
.venv/
venv/
env/

.env
.env.*
!.env.example
/config/local/
*.pfx
*.p12
*.pem
*.key

.vs/
[Bb]in/
[Oo]bj/
*.suo
*.user
*.dtproj.user
*.ispac

**/.pbi/localSettings.json
**/.pbi/cache.abf
**/.pbi/unappliedChanges.json

Thumbs.db
Desktop.ini
~$*
*.tmp
*.swp
~~~

Nguồn được bỏ qua theo đường dẫn cụ thể, không loại trừ mọi CSV hoặc Parquet trên toàn dự án. Dữ liệu sinh ra lớn giữ .gitkeep. Các nhóm còn lại: database/backup, logs, caches, virtual environments, bí mật, Visual Studio/SSIS build artifacts và tệp tạm Windows. SQL/Python/SSIS source, tài liệu, sơ đồ, PBIP/PBIX và DAX vẫn được quản lý. Nếu một file đã được theo dõi trong tương lai, .gitignore không tự loại nó khỏi index.

## F. Thay đổi

Directories (48):

- `config/`
- `dashboards/`
- `dashboards/analytics/`
- `dashboards/dax/`
- `dashboards/design/`
- `dashboards/exports/`
- `dashboards/exports/large/`
- `dashboards/powerbi/`
- `data/exports/`
- `data/intermediate/`
- `docs/architecture/`
- `docs/deployment/`
- `docs/design/`
- `docs/diagrams/`
- `docs/presentations/`
- `docs/reports/`
- `docs/reports/phase-01-profiling/`
- `docs/reports/phase-02-dds-design/`
- `docs/reports/phase-03-final/`
- `docs/team/`
- `etl/`
- `etl/pipelines/`
- `etl/python/`
- `etl/ssis/`
- `metadata/`
- `metadata/data-dictionary/`
- `metadata/data-quality/`
- `metadata/operations/`
- `metadata/source-to-target/`
- `olap/`
- `olap/models/`
- `olap/queries/`
- `scripts/`
- `sql/`
- `sql/database/`
- `sql/dds/`
- `sql/dds/dimensions/`
- `sql/dds/facts/`
- `sql/indexes/`
- `sql/procedures/`
- `sql/staging/`
- `tests/`
- `tests/data-quality/`
- `tests/etl/`
- `tests/fixtures/`
- `tests/integration/`
- `tests/reconciliation/`
- `tests/unit/`

Files (43):

- `.gitignore`
- `README.md`
- `config/.env.example`
- `dashboards/analytics/.gitkeep`
- `dashboards/dax/.gitkeep`
- `dashboards/design/.gitkeep`
- `dashboards/exports/large/.gitkeep`
- `dashboards/powerbi/.gitkeep`
- `data/exports/.gitkeep`
- `data/intermediate/.gitkeep`
- `docs/PROJECT_STRUCTURE.md`
- `docs/SETUP_REVIEW.md`
- `docs/architecture/.gitkeep`
- `docs/deployment/.gitkeep`
- `docs/design/.gitkeep`
- `docs/diagrams/.gitkeep`
- `docs/presentations/.gitkeep`
- `docs/reports/phase-01-profiling/.gitkeep`
- `docs/reports/phase-02-dds-design/.gitkeep`
- `docs/reports/phase-03-final/.gitkeep`
- `docs/team/.gitkeep`
- `etl/pipelines/.gitkeep`
- `etl/python/.gitkeep`
- `etl/ssis/.gitkeep`
- `metadata/data-dictionary/.gitkeep`
- `metadata/data-quality/.gitkeep`
- `metadata/operations/.gitkeep`
- `metadata/source-to-target/.gitkeep`
- `olap/models/.gitkeep`
- `olap/queries/.gitkeep`
- `scripts/.gitkeep`
- `sql/database/.gitkeep`
- `sql/dds/dimensions/.gitkeep`
- `sql/dds/facts/.gitkeep`
- `sql/indexes/.gitkeep`
- `sql/procedures/.gitkeep`
- `sql/staging/.gitkeep`
- `tests/data-quality/.gitkeep`
- `tests/etl/.gitkeep`
- `tests/fixtures/.gitkeep`
- `tests/integration/.gitkeep`
- `tests/reconciliation/.gitkeep`
- `tests/unit/.gitkeep`

Giữ nguyên toàn bộ 31 file ban đầu: 24 Parquet, 1 CSV, 5 thành phần Shapefile, 1 PDF. Không đổi tên hay di chuyển file/thư mục cũ.

## G. Kiểm tra kết quả

- Đã đối chiếu SHA-256 trước/sau của cả 31 file ban đầu: nội dung không thay đổi.
- Đủ tháng 01–12 của 2024 và 2025; giữ nguyên tên CSV và 5 thành phần Shapefile.
- Chỉ tạo thư mục, .gitkeep, .gitignore, README, cấu hình mẫu và tài liệu tổ chức.
- Không tạo database, triển khai ETL/dashboard hoặc dữ liệu giả.
- Không tải dữ liệu, cài thư viện, chạy SSIS hoặc migration.
- Không khởi tạo Git, tạo branch, stage, commit, push hay kết nối GitHub. Không có .git tại gốc trước/sau.

## H. Hướng phát triển

Các bước tiếp theo của ba giai đoạn nằm trong PROJECT_STRUCTURE.md, chưa được thực hiện. Chờ chủ dự án duyệt cấu trúc trước khi phát triển.

