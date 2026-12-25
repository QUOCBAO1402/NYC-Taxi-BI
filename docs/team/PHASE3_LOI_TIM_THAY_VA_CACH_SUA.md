# Những lỗi tìm thấy và cách sửa — Giai đoạn 3 (NYC-Taxi-BI, Nhóm 08)

- **Ngày:** 2026-12-26
- **Nhánh:** `fix/mage-run-dq-rules-and-report-accuracy`, tách từ `main` tại `741d723`
- **Người đọc:** thành viên tiếp nhận phần Power BI, báo cáo Word và chạy lại pipeline trên Windows

## 1. Kết luận

Mã nguồn, kiểm thử và nội dung chữ của báo cáo đã sửa xong trên nhánh này và đã chạy lại trên đủ 24 tháng dữ liệu. **Đồ án chưa nộp được ngay**: tệp `.pbix` và ba ảnh chụp trong báo cáo vẫn mang số liệu cũ, cần một máy Windows có Power BI Desktop để làm mới (mục 4).

| Nhóm | Số lỗi | Trạng thái |
|---|---:|---|
| Chặn (pipeline không chạy được bằng Mage) | 1 | Đã sửa, đã kiểm chứng |
| Nặng (số liệu hoặc cổng kiểm định sai) | 4 | Đã sửa, đã kiểm chứng |
| Vừa (nhãn, số liệu và tài liệu không khớp mã nguồn) | 3 | Đã sửa |
| Việc cần Windows trước khi nộp | 3 | **Đang mở** |
| Hạn chế thiết kế cần nhóm quyết định | 7 | **Đang mở** |

Các con số tổng **không đổi**: 89.892.322 bản ghi đọc, 89.888.448 hợp lệ, 3.874 cách ly, doanh thu 2.456.825.580,10 USD. Các con số **có đổi** nằm ở mục 3.

## 2. Lỗi đã sửa

### L1 · Chặn · Pipeline lỗi ngay block đầu tiên khi chạy bằng Mage

- **Biểu hiện:** `mage run` (0.9.79) dừng ở block 1 với `NameError: name '__file__' is not defined`. Mã nguồn Mage 0.9.81 cũng chạy block theo cách này.
- **Nguyên nhân:** cả 9 block tính đường dẫn bằng `Path(__file__)`, trong khi Mage chạy nội dung block qua `exec()`, nơi không có `__file__`. Lệnh `run_phase3_etl.py` import block như module thường nên không lộ lỗi.
- **Cách sửa:** 9 tệp trong `etl/mage_taxi/{custom,data_loaders,transformers,data_exporters}/` dùng đoạn sau. `PROJECT_ROOT` đã được `scripts/start_mage_local.ps1` đặt sẵn.

  ```python
  if "__file__" in globals():
      _MAGE_ROOT = Path(__file__).resolve().parents[1]
  else:
      _MAGE_ROOT = Path(os.environ.get("PROJECT_ROOT") or Path.cwd()).resolve() / "etl" / "mage_taxi"
  ```

- **Kiểm chứng:** chạy `mage run` đủ 24 tháng, 9/9 block đạt và xuất 22 tệp; lượt hai không nạp lại tệp nào. Kiểm thử `test_mage_exec_without_file` báo lỗi với mã cũ và đạt với mã mới.
- **Lưu ý khi thêm block mới:** chép lại đúng đoạn trên, không dùng `__file__` trực tiếp.

### L2 · Nặng · Chín giao dịch phi thực tế làm lệch phân tích và dự báo

- **Biểu hiện:** 9 chuyến có tổng tiền từ 10.000 USD trở lên, cộng lại khoảng 2,42 triệu USD. Ví dụ ngày 20/01/2025: 1,6 dặm, 5,4 phút, 863.380,37 USD. Mô hình AI coi ngày này là "bất thường" và gán cho ngày lễ.
- **Nguyên nhân:** `etl.dq_rules` không có quy tắc nào về tổng tiền quá lớn.
- **Cách sửa:**
  - Thêm quy tắc `F04_EXTREME_TOTAL` (nhóm F, mức 3, nhánh SUSPECT, ngưỡng 10.000 USD): `sql/staging/04_stg_batch_run.sql:73`.
  - Chuyến vi phạm vẫn nằm trong Fact và tổng doanh thu, nhưng có `is_valid_for_kpi = FALSE`: `etl/dbt_taxi/models/dds/fact_taxi_trip.sql:25-26`, `:78`.
  - Bảng OLAP theo ngày có thêm cột `extreme_total_amount_sum`: `etl/dbt_taxi/models/olap/agg_revenue_daily_borough_vendor.sql:18`.
  - Mô hình dự báo trừ phần tiền này trước khi huấn luyện và tìm bất thường: `ai/forecast_and_anomaly.py:236-237`.
- **Lý do chọn ngưỡng 10.000 USD:** ngưỡng 500 USD bắt nhầm chuyến hợp lệ. Nhóm 500–2.000 USD có trung vị 6,4–6,8 USD/dặm (chuyến đi xa), còn 9 chuyến trên 10.000 USD có trung vị khoảng 43.800 USD/dặm.
- **Kiểm chứng:** danh sách 9 chuyến nằm ở khóa `dq_extreme_total_trips` trong `docs/reports/phase-03-final/evidence/phase3_analytics_13_requirements.json`.

### L3 · Nặng · Bảng `etl.dq_rules` không thật sự điều khiển pipeline

- **Biểu hiện:** việc bật/tắt và đổi ngưỡng có tác dụng ở Staging, nhưng đổi nhánh REJECT/SUSPECT hoặc thêm quy tắc trong bảng thì không; cờ KPI ở Fact cũng không theo ngưỡng đã đổi. Báo cáo lại mô tả đây là "quy tắc động".
- **Nguyên nhân:** nhánh xử lý viết cứng trong SQL nạp dữ liệu; ngưỡng tốc độ 80 dặm/giờ viết cứng trong `fact_taxi_trip.sql`.
- **Cách sửa:** `etl/mage_taxi/data_loaders/load_stage_trips.py:87-111` ánh xạ 10 mã quy tắc sang điều kiện SQL; bật/tắt, ngưỡng và nhánh xử lý đọc từ `etl.dq_rules`. Quy tắc đang bật mà chưa có điều kiện SQL sẽ dừng pipeline bằng `ValueError`. Fact đọc cờ từ `quality_flags`, không còn số 80.
- **Kiểm chứng:** `test_sample_and_config`, `test_rule_action_and_extreme_total`.
- **Lưu ý khi thêm quy tắc mới:** cần thêm cả dòng trong `04_stg_batch_run.sql` và điều kiện trong `load_stage_trips.py`.

### L4 · Nặng · Tệp ngoài phạm vi năm bị mất dữ liệu mà mọi cổng vẫn báo đạt

- **Biểu hiện:** thêm một tệp tháng 01/2026 thì 100% dòng bị cách ly. Nếu mở rộng phạm vi, các chuyến tháng 02/2026 nhận `DateKey = -1`. Cả hai trường hợp pipeline đều báo PASS.
- **Nguyên nhân:** không có bước so tháng của tệp với phạm vi cấu hình; `Dim_Date` và danh sách ngày lễ viết cứng cho 2024–2025.
- **Cách sửa:**
  - Dừng trước khi nạp nếu có tệp ngoài phạm vi: `etl/mage_taxi/utils/etl_helpers.py:110`, gọi tại `etl/mage_taxi/data_loaders/get_lset_cet.py:29`.
  - `Dim_Date` sinh theo `SCOPE_START_DATE` và `SCOPE_END_DATE`, ngày lễ tính theo công thức cho mọi năm: `etl/dbt_taxi/models/dds/dim_date.sql:45-46`.
  - Số dòng `Dim_Date` kỳ vọng tính từ phạm vi: `etl/mage_taxi/transformers/run_dbt_dds_dims.py:74`.
- **Kiểm chứng:** `test_out_of_scope_file_stops_pipeline`. Với phạm vi mặc định, `Dim_Date` vẫn có 763 dòng và 24 ngày lễ như trước.

### L5 · Nặng · Cổng kiểm định DDS không phát hiện khóa và cờ sai

- **Biểu hiện:** trên bản sao dữ liệu, ba kiểu làm hỏng sau đều vẫn PASS: đặt mọi cờ KPI thành `FALSE`; gán điểm trả bằng điểm đón; gán 4 khóa ngoại thành `-1`.
- **Nguyên nhân:** kiểm tra cờ chỉ xét một chiều; kiểm tra khóa ngoại chấp nhận `-1` và không so với Staging.
- **Cách sửa:**
  - T04.1–T04.3 tính lại cờ và so cả hai chiều: `tests/data-quality/verify_dds_integrity.sql:110-125`, `etl/dbt_taxi/tests/assert_dds_integrity.sql:16-31`.
  - Thêm T06.1–T06.10 so phân phối của 10 khóa ngoại với Staging: `tests/data-quality/verify_dds_integrity.sql:140-185`.
  - Số kiểm tra toàn vẹn tăng từ 16 lên 26. `etl.dds_checkpoint` chỉ được ghi khi cổng đạt: `etl/mage_taxi/transformers/run_quality_reconcile_gate.py:50`.
- **Kiểm chứng:** `test_dds_gate_catches_wrong_keys_and_flags`; chạy đủ dữ liệu 26/26 đạt.

### L6 · Vừa · Báo cáo giải thích AR-02 và AR-03 chưa đúng nguyên nhân

- **AR-02 (Tháng 5 → Tháng 6):** báo cáo chưa nêu việc hai tháng có số ngày và số ngày cuối tuần khác nhau. Yếu tố lịch giải thích 72% mức giảm số chuyến năm 2024 và 55% năm 2025. Năm 2025, doanh thu mỗi chuyến của nhóm Flex Fare tăng từ 21,28 lên 23,91 USD. Khi bỏ các giao dịch F04, hiệu ứng giá là −1,28 triệu USD (2024) và +1,98 triệu USD (2025).
- **AR-03 (2024 → 2025):** mức thay đổi doanh thu mỗi chuyến gồm −0,50 USD do tỷ trọng Flex Fare tăng, −0,53 USD do đơn giá Flex Fare giảm và +0,10 USD từ nhóm còn lại. Phần dư khác 0 vì nguồn TLC để trống `congestion_surcharge` và `airport_fee` ở mọi chuyến Flex Fare.
- **Cách sửa:** viết lại mục 4.4 và 4.5 của báo cáo. Truy vấn bổ sung ở `etl/python/run_phase3_olap_analytics.py:424-474`, kết quả ở các khóa `ar02_day_mix`, `ar02_payment_segment`, `ar03_component_by_segment` trong tệp bằng chứng.

### L7 · Vừa · Tầng AI gán nguyên nhân không có căn cứ

- **Biểu hiện:** mọi ngày bất thường không trùng ngày lễ đều bị gắn "Thời tiết/Sự kiện đô thị", và Trang 7 ghi "Bão tuyết", dù kho không có dữ liệu thời tiết. "Dải tin cậy 90%" dùng sai số dự báo một ngày cho dự báo 30 ngày.
- **Cách sửa:** chỉ gắn nhãn khi trùng ngày lễ hoặc cuối năm, còn lại ghi "Chưa xác định nguyên nhân từ dữ liệu" (`ai/forecast_and_anomaly.py:212`). Dải sai số bằng 1,645 × RMSE của dự báo đệ quy 30 ngày (`:289`) và được gọi là "dải sai số ~90%". Nhãn Trang 7 của Power BI đã sửa theo.

### L8 · Vừa · Tài liệu không khớp mã nguồn

Đã đồng bộ số quy tắc (10), số kiểm tra (98 dbt test, 26 toàn vẹn, 16 đối soát, 9 hồi quy), số tệp xuất (22) và số liệu AI trong `README.md`, `docs/design/`, `docs/architecture/`, `docs/team/`, `metadata/`, `dashboards/`, `scripts/build_phase3_report.py` và báo cáo Word. Bước chạy `build_powerbi_project.py` đã được bỏ khỏi phụ lục báo cáo vì lý do nêu ở mục 6.

## 3. Số liệu thay đổi cần dùng thống nhất

| Chỉ số | Bản cũ | Bản mới |
|---|---:|---:|
| Quy tắc trong `etl.dq_rules` | 9 | **10** |
| Kiểm tra toàn vẹn DDS | 16 | **26** |
| Kiểm thử hồi quy | 5 | **9** |
| wMAPE doanh thu Q4/2025 | 6,73% | **6,68%** |
| Dự báo doanh thu 30 ngày đầu 2026 | 98,00 triệu USD | **97,00 triệu USD** (96.999.351,77) |
| Dự báo số chuyến 30 ngày đầu 2026 | 3,97 triệu | 3,97 triệu (không đổi) |
| Số ngày bất thường | 22 | **22, nhưng khác danh sách** |

Danh sách ngày bất thường: bỏ 01/11/2024 và 20/01/2025, thêm 31/12/2024 và 02/07/2025.

## 4. Việc phải làm trước khi nộp (cần Windows)

- [ ] **W1. Chạy lại pipeline.** Lần chạy đầu sẽ nạp lại cả 24 tệp, kể cả khi đã có `warehouse.duckdb`, vì cấu hình quy tắc đã đổi. Không mở Streamlit trước bước này, do kho cũ thiếu cột `extreme_total_amount_sum`. Nên chạy trên Mage UI hai lần để có ảnh minh chứng.
- [ ] **W2. Làm mới Power BI.** Mở `dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbip`, sửa `ExportFolderPath` thành thư mục `data\exports\parquet` trên máy đang dùng, bấm Refresh, rồi Save As đè lên `NYC_Taxi_BI_Nhom08.pbix`. Kiểm tra: Trang 6 có 10 quy tắc; Trang 7 hiện 6,68% và 97,00 triệu USD; Trang 1 khi chọn Manhattan không còn "1.817 tỷ".
- [ ] **W3. Hoàn thiện báo cáo Word.** Chụp lại Hình 3.2 (Mage chạy đủ 9 block), Hình 5.7 (Trang 6), Hình 5.8 (Trang 7) và mọi hình có số thay đổi. Sau đó nhấn `Ctrl+A`, `F9` để cập nhật mục lục và số trang.

Phần chữ của báo cáo Word đã dùng số mới, vì vậy trước khi xong W2 và W3 báo cáo sẽ lệch với ảnh và tệp `.pbix`.

## 5. Hạn chế còn mở, cần nhóm quyết định

| # | Vấn đề | Đề xuất |
|---|---|---|
| H1 | BR-02: doanh thu theo ngày mới tới cấp quận, chưa tới cấp khu vực | Nêu trong hạn chế, hoặc thêm bảng tổng hợp theo ngày và khu vực |
| H2 | BR-03: tỷ trọng thanh toán chưa phân theo khu vực | Như H1 |
| H3 | BR-07: Top N cố định 15 | Thêm tham số What-if trong Power BI |
| H4 | Snapshot SCD2 `snap_dim_location` chưa được bảng Fact sử dụng | Trình bày là phần minh họa kỹ thuật, không nói Fact tra cứu theo lịch sử |
| H5 | Bộ lọc ở Power BI, bước xuất tệp và AI vẫn cố định 2024–2025 | Khi thêm dữ liệu 2026: đổi `SCOPE_END_DATE` và sửa các bộ lọc này |
| H6 | Bước xuất tệp dùng lại kết quả AI đã commit nhưng ghi `ai_status: FRESH` (`export_parquet_for_powerbi.py:237`); chưa có bước tự đối chiếu số trong tóm tắt; tóm tắt Manhattan từng được sửa tay nhưng vẫn ghi nguồn `gemini_api` | Chạy lại hai script AI sau mỗi lần dữ liệu đổi; sửa nhãn nguồn hoặc sinh lại tóm tắt này |
| H7 | MSSV của Nguyễn Quốc Bảo là `23127328` ở README và báo cáo Giai đoạn 3, nhưng tên tệp báo cáo Giai đoạn 2 là `..._22127328.docx` | Xác nhận với thành viên rồi đổi tên tệp và liên kết trong README |

## 6. Hướng dẫn cho người tiếp nhận

**Lấy nhánh và chạy**

```powershell
git switch fix/mage-run-dq-rules-and-report-accuracy
.\.venv\Scripts\python.exe tests\phase3_regression.py          # 9 kiểm thử, khoảng 11 giây
.\.venv\Scripts\python.exe etl\python\run_phase3_etl.py        # toàn bộ 24 tháng
.\.venv\Scripts\python.exe etl\python\run_phase3_olap_analytics.py
.\scripts\start_mage_local.ps1                                 # Mage UI tại http://localhost:6789
```

Trên máy macOS dùng để kiểm chứng, lượt nạp đầy đủ mất 221,9 giây và lượt tăng dần mất 114,6 giây.

**Kết quả cần thấy:** 98 dbt test, 26/26 toàn vẹn, 16/16 đối soát, 22 tệp xuất.

**Những việc không nên làm**

- Không chạy `scripts/build_powerbi_project.py`. Script này ghi đè dự án PBIP; bản hiện tại đã được chỉnh trên Power BI Desktop và khác 27 tệp so với bản script sinh ra.
- Không chạy `scripts/build_phase3_report.py` nếu đã chỉnh tay báo cáo Word, vì script ghi đè trực tiếp lên tệp đó.
- Không chạy ETL khi Mage, Streamlit hoặc công cụ khác đang mở `warehouse.duckdb`; DuckDB chỉ cho một tiến trình ghi.

**Tra cứu khi có lỗi**

| Câu hỏi | Trả lời |
|---|---|
| Xem log ở đâu? | Lịch sử mẻ nạp: bảng `etl.batch_run`, `etl.dq_audit_log`. Log dbt: `etl/dbt_taxi/logs/`. Log block: tab Logs của Mage UI |
| Triển khai thế nào? | Dự án chạy cục bộ, không có máy chủ. Sản phẩm giao là báo cáo Word, `.pbix`, PBIP và mã nguồn |
| Quay lại bản cũ thế nào? | `git switch main` rồi chạy lại pipeline. Nên sao lưu `data/duckdb/warehouse.duckdb` trước W1. Dữ liệu nguồn không bị pipeline sửa |
| Dịch vụ ngoài? | Chỉ có Gemini API, khóa `GEMINI_API_KEY` trong `.env` của từng máy và không đưa lên Git. Không có khóa vẫn chạy được với `--offline`. Repo không ghi ai quản lý khóa; nhóm cần tự thống nhất |

## 7. Bằng chứng kiểm chứng

Chạy trên bản sao riêng (macOS, Python 3.11, DuckDB 2.0.1, dbt-core 1.10.3, Mage 0.9.79).

| Kiểm tra | Kết quả |
|---|---|
| Hồi quy `tests/phase3_regression.py` | 9/9 đạt |
| `mage run` đủ 24 tháng, lượt 1 và lượt 2 | Đạt 9/9 block; lượt 2 không nạp lại tệp nào |
| `run_phase3_etl.py`, lượt 1 và lượt 2 | Đạt; lượt 2 bỏ qua 24/24 tệp |
| dbt test, toàn vẹn, đối soát | 98 đạt, 26/26, 16/16; lệch tiền tối đa 0,0040 USD |
| Tổng tiền tệp Parquet gốc so với Staging cộng cách ly | Khớp |
| Kết quả 13 yêu cầu so với `main` | Trùng, chỉ khác bảng kiểm toán có thêm F04 |
| Phần thân báo cáo Word so với bản sinh từ mã nguồn | Trùng toàn bộ chữ; số hình và bảng không đổi |

**Chưa kiểm chứng:** mở và Refresh Power BI, chạy qua Mage UI trên Windows, hiển thị báo cáo trong Microsoft Word.
