# NYC Taxi BI · Rà soát kỹ thuật trước khi bảo vệ

**Ngày rà soát:** 24/12/2026 · **Mốc mã nguồn:** [427cb16](https://github.com/QUOCBAO1402/NYC-Taxi-BI/tree/427cb166bd19993e304b2dd612c49a333f4e864d) · **Phạm vi nghiệp vụ:** Yellow Taxi 2024–2025.

**Kết luận:** Các tổng chuyến, hành khách và doanh thu đã kiểm tra khớp giữa những minh chứng lưu trong repo. Không có căn cứ yêu cầu dựng lại kho. Rủi ro lớn nhất là Staging giữ nhầm phiên bản hoặc chỉ giữ mẫu khi chạy lại. Khi demo, cần tránh để người xem hiểu số toàn thành phố là số của quận đã chọn. Có một lỗi số học xác định được trong *lời giải thích* trên trang 4, không phải số tổng doanh thu.

Tài liệu này là biên bản kiểm tra và đề xuất, **không phải xác nhận đã sửa**. Đối chiếu [Final Report](Nhom08_22127107_23127182_23127192_22127328.md) với mã nguồn, hiện vật Power BI và kết quả chạy đã lưu. Số dòng dẫn chứng tính theo commit trên.

| Ưu tiên | Việc cần chốt | Chủ trì | Bằng chứng cần có sau sửa |
|---|---|---|---|
| P0 trước lần nạp chính thức | E1–E2: phiên bản file và sample/full | ETL | Test A → B → A; test sample → full; số dòng trên Parquet gốc |
| P0 trước demo | B1–B2: phạm vi lọc và Audit | Power BI + ETL | Ảnh trước/sau lọc, kết quả reload cùng file hai lần |
| P1 trước nộp | B3–B4, O1, A1 | BI + OLAP | Diễn giải cộng khớp, Refresh máy demo, kiểm tra đón/trả, trạng thái AI |
| P1 khi thay đổi cấu hình | E3–E4 | ETL | Đổi ngưỡng, giả lập lỗi giữa lô, kiểm tra lần chạy kế |
| P2 theo phạm vi | E5–E6, O2, đối chiếu tài liệu | Nhóm | Ghi giới hạn lịch, SCD, trùng xuyên file và đính kèm đúng log |

**Cách đọc bằng chứng:** “Tái hiện” là ca thử nhỏ chạy trên DuckDB trong bộ nhớ; “đối chiếu” là tính lại từ JSON/CSV/Parquet có sẵn; “đọc mã” là kết luận về logic hoặc rủi ro có điều kiện. Chưa có đủ dữ liệu gốc và bộ xuất để chạy lại toàn bộ kho; chưa mở Power BI Desktop, Refresh hay bấm slicer trực tiếp. Không suy ra kho hiện tại đã mất dữ liệu chỉ vì có đường chạy gây lỗi. Máy kiểm thử nhỏ dùng Python 3.9.13/DuckDB 1.4.5; log dự án dùng Python 3.11.9/DuckDB 2.0.1. Nên chạy lại test hồi quy trên môi trường ghim phiên bản của nhóm.

## 1. Số liệu và kiểm thử đã đối chiếu

Nguồn: [kết quả phân tích](evidence/phase3_analytics_13_requirements.json), [log ETL](evidence/phase3_milestone1_summary.json), [JSON đo OLAP](evidence/olap_operations_results.json), [9 CSV](evidence/olap_csv/).

| Chỉ tiêu | 2024 | 2025 | Cả hai năm |
|---|---:|---:|---:|
| Chuyến hợp lệ | 41.168.106 | 48.720.342 | 89.888.448 |
| Doanh thu Net (USD) | 1.145.821.189,23 | 1.311.004.390,87 | 2.456.825.580,10 |
| Hành khách ghi nhận | 49.458.737 | 48.075.122 | 97.533.859 |
| Chuyến thiếu số khách | 4.090.644 | 11.610.722 | 15.701.366 |

- Cộng `br01_monthly` theo từng năm rồi trừ `br01_yearly`: chênh 0 cho cả bốn chỉ tiêu (tiền làm tròn tới cent). 89.888.448 hợp lệ + 3.874 cách ly = 89.892.322; đây là phép cộng từ log, không phải lần quét Raw độc lập.
- `q01` (8 quý) và `q02` (2 năm) cùng trả về tổng chuyến và tiền ở bảng trên. `q03` (31 ngày tháng 5/2025) có 4.591.743 lượt đón, 123.427.876,82 USD. `q04` (70 dòng thứ × khung giờ) có 89.888.448 lượt đón. `q09` (pivot theo quý) cộng được 1.311.004.390,87 USD cho 2025.
- `ar05a_spatial_coverage`: 89.639.447 lượt đón có đa giác + 249.001 không có đa giác = 89.888.448. Tương tự, 89.193.205 + 694.469 lượt trả. Không đồng nhất số vùng có hoạt động với số đa giác nguồn.
- Log `3a_load_stage_trips`: 24 file được bỏ qua, 0 file nạp, 216 dòng audit, 0 vi phạm bảo toàn. `3b`: 265 vùng, 263 đa giác. `6` và `7`: 63 + 35 = 98 lượt dbt test, 16 kiểm tra toàn vẹn và 14 đối soát đạt. Chênh tiền lớn nhất trong `reconcile_results` là R10 = 0,002637 USD, dưới 0,01 USD. R02 = 0,002594 USD. Không dùng 0,0025 USD làm giá trị cực đại của log này.
- [DAG](../../../etl/mage_taxi/pipelines/nyc_taxi_dw_pipeline/metadata.yaml) có 9 block, `block_run_limit: 1`, `run_pipeline_in_one_process: true`. Log trên **không có** bước 4–5 dựng DDS; [CLI, dòng 95–101](../../../etl/python/run_phase3_etl.py#L95-L101) hỗ trợ bỏ qua chúng. 140,81 giây là thời gian lượt CLI đã lưu, không phải thời gian dựng kho từ đầu. Cấu hình tuần tự không ngăn tiến trình ngoài Mage mở cùng kho.

### Tái kiểm nhanh từ thư mục gốc repo (Python, chỉ đọc)

```python
from pathlib import Path
from decimal import Decimal as D
import csv, json
p = Path('docs/reports/phase-03-final/evidence')
def read(name):
    return json.loads((p / name).read_text(encoding='utf-8-sig'), parse_float=D)
def rows(prefix):
    with next((p/'olap_csv').glob(prefix + '_*.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
a = read('phase3_analytics_13_requirements.json')
assert len(a['br01_monthly']) == 24
for y in a['br01_yearly']:
    ms = [x for x in a['br01_monthly'] if x['year'] == y['year']]
    assert {x['month'] for x in ms} == set(range(1, 13))
    for k in ('trip_count','net_revenue_usd','recorded_passengers','missing_passenger_trips'):
        assert sum(x[k] for x in ms) == y[k], (y['year'], k)
for q in ('q01', 'q02'):
    r = rows(q)
    assert sum(int(x['trip_count']) for x in r) == 89888448
    assert round(sum(D(x['total_amount_sum']) for x in r), 2) == D('2456825580.10')
assert sum(int(x['pickup_trips']) for x in rows('q04')) == 89888448
s = read('phase3_milestone1_summary.json')['steps']
checks = s['7_run_dbt_olap_cubes']['result']['reconcile_results']
assert len(checks) == 14 and all(x['status']=='PASS' for x in checks)
print('Max delta:', max(checks, key=lambda x:x['abs_delta'])['abs_delta'])
for x in a['ar02_may_vs_june']:
    missing = x['delta_revenue_usd'] - x['volume_effect_usd'] - x['price_effect_usd']
    assert abs(missing - x['interaction_effect_usd']) <= D('0.01')
    print(x['year'], 'Thành phần thiếu trong diễn giải:', missing)
```

## 2. Mage.ai và DDS

### E1 · Cao · Bỏ qua nhầm phiên bản A → B → A (đã tái hiện)

**Bằng chứng:** [get_lset_cet, dòng 39–57](../../../etl/mage_taxi/data_loaders/get_lset_cet.py#L39-L57) lấy tập mọi cặp tên file và checksum từng `SUCCESS`. [Loader, dòng 128–176](../../../etl/mage_taxi/data_loaders/load_stage_trips.py#L128-L176) bỏ qua nếu đã thấy; khi nạp lại thì thay dữ liệu theo tên file. Có transaction, rollback và đánh dấu lỗi riêng từng file, không phải một transaction cho cả pipeline.

**Ca thử:** dùng hàm tạo manifest thật với DuckDB trong bộ nhớ, giả lập phát hiện file và checksum. Lịch sử thành công lần lượt `jan.parquet:A`, `jan.parquet:B`, nguồn hiện tại A. Nhận `already_loaded=True, pending_count=0`; đúng phải là `False, 1`. Đây là thử quyết định nạp, không phải chạy lại hai file lớn. Nếu bản B đang ở Staging, nó sẽ bị giữ lại. [Loader vùng, dòng 40–60](../../../etl/mage_taxi/data_loaders/load_stage_zones_and_boundary.py#L40-L60) cũng tra lịch sử thành công; cần test riêng khi đổi lookup hoặc boundary.

**Sửa:** dùng bảng trạng thái hiện hành cập nhật cùng giao dịch thay dữ liệu, hoặc lấy lần `SUCCESS` gần nhất của từng nguồn/file, rồi mới so checksum. Không lọc checksum trước khi xếp hạng. Giữ lịch sử batch để kiểm toán. Ví dụ cho trips, cần kết hợp E2–E3:

```sql
SELECT source_name, source_file, source_file_sha256, batch_id
FROM etl.batch_run
WHERE stage_name = 'stage_trips' AND status = 'SUCCESS'
QUALIFY row_number() OVER (
  PARTITION BY source_name, source_file ORDER BY completed_at DESC, batch_id DESC
) = 1;
```

**Nghiệm thu:** A → A bỏ qua; A → B → A phải nạp lại A; nếu B thất bại trước commit, A còn nguyên. Kiểm tra checksum và số dòng thực ở Stage, không chỉ trạng thái batch.

### E2 · Cao · Sample có thể bị coi là full (đọc mã)

[Giới hạn mẫu](../../../etl/mage_taxi/utils/etl_helpers.py#L49-L85), [LIMIT và skip](../../../etl/mage_taxi/data_loaders/load_stage_trips.py#L126-L156), [đọc Parquet](../../../etl/mage_taxi/data_loaders/load_stage_trips.py#L180-L207), [đánh dấu thành công](../../../etl/mage_taxi/data_loaders/load_stage_trips.py#L370-L388). Nếu dùng chung DB, nạp mẫu thành công rồi bỏ `SAMPLE_ROW_LIMIT`, checksum toàn file vẫn như cũ. Manifest không phân biệt hai chế độ. Chiều ngược lại, ép reload mẫu vào kho thật có thể thay dữ liệu đầy đủ bằng mẫu. Stage và Fact cùng thiếu vẫn có thể khớp nhau.

**Sửa:** tách DB và thư mục export mẫu; chặn ghi sample vào kho chính. Lưu `load_mode`, giới hạn, số dòng nguồn, mã cấu hình. Với full, đối chiếu số dòng từng Parquet độc lập với valid + quarantine. **Test:** file thử 100 dòng, chạy 5 rồi full, kết quả phải 100 tính cả cách ly; lần full thứ hai mới được skip. Không thử force reload trên kho nộp bài.

### E3 · Trung bình · Đổi quy tắc không tự phân loại lại dữ liệu cũ (đọc mã)

[Loader, dòng 61–124](../../../etl/mage_taxi/data_loaders/load_stage_trips.py#L61-L124) đọc trạng thái bật/tắt và ngưỡng A01/A02 nhưng điều kiện skip không xét phiên bản cấu hình. [Fact, dòng 73–74](../../../etl/dbt_taxi/models/dds/fact_taxi_trip.sql#L73-L74) cố định `is_speed_eligible` ở 80 mph. Đổi A01 từ 80 xuống 70 có thể để cờ cũ trên file không đổi. Tên `speed_over_80_mph` cũng không còn mô tả đúng ngưỡng mới. Ngưỡng cảnh báo và ngưỡng KPI có thể khác nếu có chủ đích.

**Sửa/test:** lưu phiên bản DQ, phạm vi ngày và logic xử lý cùng trạng thái file. Khi đổi quy tắc, tái xử lý file liên quan; trước mắt bắt buộc reload có kiểm soát. Với chuyến 75 mph, kiểm tra cờ và audit sau khi đổi 80 → 70; ghi rõ KPI có đổi theo không.

### E4 · Trung bình · Watermark không phải điều kiện skip; không phải toàn pipeline tăng dần

[Watermark, dòng 386–424](../../../etl/mage_taxi/data_loaders/load_stage_trips.py#L386-L424) cập nhật sau vòng lặp, trong khi từng file đã commit. Nếu file thứ hai lỗi, file thứ nhất có thể đã được lưu mà mốc chưa cập nhật. [Fact](../../../etl/dbt_taxi/models/dds/fact_taxi_trip.sql#L1) là `table`; [block OLAP](../../../etl/mage_taxi/transformers/run_dbt_olap_cubes.py) chạy lại các model OLAP. Không cần ép toàn bộ kiến trúc sang incremental để bảo vệ bài.

**Sửa/test:** mô tả “Staging nạp tăng dần theo file và checksum; LSET/CET theo dõi thời điểm; DDS/OLAP dựng lại trong luồng thông thường”. Quy định mốc là lần hoàn tất toàn nguồn hay từng file. Giả lập file thứ hai lỗi, retry và kiểm tra mốc, dữ liệu file đầu và số lượng batch.

### E5 · Thấp trong phạm vi 2024–2025 · Lịch và năm mới

[Trigger](../../../etl/mage_taxi/pipelines/nyc_taxi_dw_pipeline/triggers.yaml#L1-L25) có `0 2 5 * *` nhưng `inactive` trong repo, không chứng minh trạng thái UI đang triển khai. [Scope](../../../etl/mage_taxi/utils/etl_helpers.py#L68-L74) loại pickup từ 01/01/2026 theo mặc định; [Dim_Date](../../../etl/dbt_taxi/models/dds/dim_date.sql#L37-L47) đến 31/01/2026, [test dimension](../../../etl/mage_taxi/transformers/run_dbt_dds_dims.py) cố định 763 dòng. [Export tháng](../../../etl/mage_taxi/data_exporters/export_parquet_for_powerbi.py#L74-L85) và [Power Query thời gian](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.SemanticModel/definition/tables/cube_pickup_dropoff_time.tmdl) giới hạn 2024–2025.

**Sửa/test:** nếu không mở rộng đề tài, chỉ nêu đúng phạm vi. Nếu mở rộng, tham số hóa lịch, ngày lễ, test, export và bộ lọc M; xác nhận timezone/trigger trên Mage. Test chuyến đón 31/12 và trả 01/01: số đón theo năm pickup không nhất thiết bằng số trả theo năm dropoff.

### E6 · Giới hạn thiết kế · Lịch sử vùng và khóa chuyến

[Snapshot](../../../etl/dbt_taxi/snapshots/snap_dim_location.sql) theo dõi `borough`, `zone`, `service_zone`. [Dim_Location](../../../etl/dbt_taxi/models/dds/dim_location.sql) dùng ID hiện hành; [Fact](../../../etl/dbt_taxi/models/dds/fact_taxi_trip.sql#L81-L90) nối theo `LocationID`, không nối theo thời hạn hiệu lực. Vì vậy có lịch sử SCD2 để kiểm toán, không phải báo cáo theo phiên bản vùng ở thời điểm chuyến. Nếu cần, bổ sung khóa phiên bản và thời điểm hiệu lực nghiệp vụ; không tự coi ngày snapshot là ngày thay đổi thực tế.

[TripKey](../../../etl/dbt_taxi/models/dds/fact_taxi_trip.sql#L27) dùng tên file và số dòng vật lý. Ổn định với cùng file và thứ tự dòng; không phải ID nghiệp vụ bất biến nếu nhà cung cấp ghi lại file hoặc đổi thứ tự. Kết quả 5.000/5.000 là tuyên bố ở §3.3 Final Report, chưa chạy lại trong lần rà soát này.

## 3. OLAP

### O1 · Trung bình · Thiếu đối soát riêng cho hai vai trò đón/trả

[SQL độc lập](../../../tests/reconciliation/reconcile_staging_to_dds.sql) và [singular test dbt](../../../etl/dbt_taxi/tests/assert_staging_dds_olap_reconcile.sql) có R01–R06 cho Stage ↔ Fact, R07–R14 cho `cube_trip_revenue`, daily, hourly, routes, `cube_passenger_rate`, spatial. **6/7 bảng được đối soát trực tiếp**; không đồng nghĩa bảng thứ bảy không có bất kỳ test nào. [Block Mage](../../../etl/mage_taxi/transformers/run_dbt_olap_cubes.py) kiểm tra bảng có dòng, nhưng test số luật chỉ yêu cầu `>= 8`.

[Cube thời gian](../../../etl/dbt_taxi/models/olap/cube_pickup_dropoff_time.sql) có 2 vai trò và 6 grouping sets tại mỗi cấp ngày. Thử model SQL với 1 chuyến, 1 ngày và 1 giờ: cộng `event_count` ở `Month` ra 12; thêm Pickup ra 6; áp điều kiện [DAX theo giờ và heatmap, dòng 76–100](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.SemanticModel/definition/tables/_Measures.tmdl#L76-L100) cho ra 1 ở từng phép thử. **Không phải bằng chứng hai measure hiện tại bị cộng trùng.**

**Đề xuất R15/R16** (truy vấn kiểm tra, chưa thêm vào pipeline). `255` là cả 8 bit GROUPING_ID bằng 1 theo thứ tự hiện tại; không lọc riêng `date_level='All'` rồi cộng mọi dòng. Dùng hai vai trò kỳ vọng để phát hiện cả trường hợp thiếu một vai trò.

```sql
WITH roles(check_id, role_name) AS (VALUES ('R15','Pickup'), ('R16','Dropoff')),
f AS (SELECT count(*) AS n FROM dds.Fact_Taxi_Trip),
c AS (
  SELECT event_role, count(*) AS n_totals, sum(event_count) AS n
  FROM olap.cube_pickup_dropoff_time
  WHERE date_level='All' AND grouping_id=255
  GROUP BY event_role
)
SELECT r.check_id, r.role_name, f.n AS expected, c.n AS observed,
       CASE WHEN c.n_totals=1 AND c.n=f.n THEN 'PASS' ELSE 'FAIL' END AS status
FROM roles r CROSS JOIN f LEFT JOIN c ON c.event_role=r.role_name;
```

Tích hợp vào cả hai SQL, dùng `ref()` cho dbt và chỉ trả dòng lỗi trong singular test. Kiểm tra đúng tập ID R01–R16 tại Mage. Chỉ ghi “16/16” sau khi chạy thành công. Bổ sung test theo tháng và vai trò đối chiếu đúng khóa ngày tương ứng, không dùng giới hạn năm của Power BI cho Grand Total toàn kho.

### O2 · Thấp · Loại trùng trong từng file, chưa chứng minh toàn kho không trùng

[Loader, dòng 205–235](../../../etl/mage_taxi/data_loaders/load_stage_trips.py#L205-L235) tính `row_number()` trên dữ liệu một file. Hai file cùng chứa một dòng sẽ có TripKey khác nhau. Chưa có bằng chứng phát sinh trùng xuyên file trong kho này.

**Sửa/test:** dựng hai file mẫu có một dòng giống nhau, kiểm tra theo đúng bộ cột `PARTITION BY` và `count(distinct source_file)>1`. Trên kho lớn ưu tiên các tháng tiếp giáp, kiểm tra chi tiết trước khi xóa vì hai chuyến có thể trùng thuộc tính thật.

### Hiệu năng và phạm vi đo

[SQL demo](../../../olap/queries/01_olap_operations_demo.sql) có 9 truy vấn minh họa Roll-up, Drill-down, Slice, Dice, Pivot và tra cứu theo giờ. Các truy vấn đọc bảng tổng hợp có sẵn, không quét trực tiếp 89,89 triệu dòng Fact. [Log](evidence/olap_operations_results.json) theo thứ tự q01–q09: **7,41; 2,33; 2,57; 1,72; 1,95; 2,53; 5,88; 7,37; 3,16 ms**. Mệnh đề dưới 9 ms đúng cho lượt này; không cam kết mọi máy. Khi công bố thêm, ghi cấu hình, chế độ cache, số lần lặp và trung vị.

## 4. Power BI

Nguồn: [quan hệ](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.SemanticModel/definition/relationships.tmdl), [các bảng và Power Query](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.SemanticModel/definition/tables/), [DAX](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.SemanticModel/definition/tables/_Measures.tmdl), [trang và visual PBIR](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.Report/definition/pages/). Đã đọc `queryRef`, đường truyền quan hệ và measure, không giả định cùng trang thì cùng được lọc.

### B1 · Cao khi demo · Bộ lọc và biểu đồ không cùng phạm vi

| Trang / thao tác thử | Visual cần quan sát | Vì sao bộ lọc không truyền tới visual | Cách sửa tối thiểu |
|---|---|---|---|
| [1](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.Report/definition/pages/ReportSection01/visuals/) chọn hãng hoặc thanh toán | Top 15 tuyến | `agg_routes_monthly` không có hai chiều này | Ghi “Tất cả hãng và phương thức thanh toán” |
| [2](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.Report/definition/pages/ReportSection02/visuals/) chọn Manhattan | Heatmap và đường 24 giờ | `cube_pickup_dropoff_time` không có quận | Ghi “Toàn NYC, không lọc theo quận” |
| [3](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.Report/definition/pages/ReportSection03/visuals/) chọn biểu giá JFK | Cơ cấu thanh toán 100% | Slicer từ `cube_passenger_rate`; số chuyến từ `cube_trip_revenue` không có biểu giá | Ghi “Tất cả biểu giá” |
| [5](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.Report/definition/pages/ReportSection05/visuals/) chọn 8 giờ | Combo theo ngày | Bảng daily không có giờ | Ghi “Cả ngày” |

Nếu nghiệp vụ bắt buộc lọc, cần bảng tổng hợp có đủ các chiều ở đúng mức chi tiết, sau đó liên kết với dimension dùng chung. Với quận phải chọn theo vai trò đón/trả. Không bật quan hệ hai chiều hàng loạt; Edit interactions không tạo dữ liệu thiếu. **Test:** để cùng năm/tháng, chụp trước/sau mỗi lựa chọn, so SQL ở cùng phạm vi, kiểm tra cả khi bỏ lọc. Nếu cố ý giữ nguyên, phụ đề phải nói rõ và bỏ cam kết “100%”.

### B2 · Cao khi reload · Audit trộn khối lượng lịch sử và trạng thái hiện tại

[Loader, dòng 146–176](../../../etl/mage_taxi/data_loaders/load_stage_trips.py#L146-L176) tạo batch mới nhưng thay Stage, quarantine và audit log theo file. [Exporter, dòng 145–167](../../../etl/mage_taxi/data_exporters/export_parquet_for_powerbi.py#L145-L167) xuất toàn bộ `batch_run`. [DAX, dòng 509–539](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.SemanticModel/definition/tables/_Measures.tmdl#L509-L539) cộng mọi `SUCCESS` của `stage_trips`, còn số cách ly lấy từ audit log hiện hành.

**Minh họa, không phải số kho thật:** file 100 dòng gồm 99 hợp lệ, 1 cách ly. Nạp thành công hai lần: lịch sử đọc 200, sạch 198, audit hiện hành cách ly 1. `200 ≠ 198 + 1`. Tỷ lệ sạch vẫn có thể trông hợp lý. Không sai nếu KPI đo khối lượng xử lý lịch sử; sai phạm vi nếu dùng để đối chiếu kho hiện tại.

**Sửa/test:** giữ lịch sử cho KPI vận hành; thêm `is_current` theo E1 cho KPI hiện hành, lọc đồng nhất theo batch. Sau reload, lịch sử tăng một lượt nhưng bộ chỉ số hiện hành vẫn 100 = 99 + 1. Kiểm tra thêm reload thất bại không thay batch hiện hành.

### B3 · Trung bình · Lời giải thích T5 → T6 bỏ sót tác động tương tác

[DAX tính đủ ba thành phần](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.SemanticModel/definition/tables/_Measures.tmdl#L323-L351), nhưng [đoạn diễn giải, dòng 489–505](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.SemanticModel/definition/tables/_Measures.tmdl#L489-L505) dùng dấu bằng rồi chỉ ghép lượng và giá. Từ `ar02_may_vs_june`:

| Năm | Lượng + giá (USD) | Tương tác bị bỏ sót | Chênh lệch T6 − T5 đúng |
|---|---:|---:|---:|
| 2024 | −6.888.551,17 | +81.788,87 | −6.806.762,30 |
| 2025 | −4.903.833,06 | −136.375,30 | −5.040.208,36 |

Với Q là số chuyến và P là doanh thu/chuyến, `ΔR = ΔQ × P5 + Q5 × ΔP + ΔQ × ΔP`. **Sửa:** ghép thêm `[Tác động tương tác]` vào lời giải thích và đồng bộ [script sinh PBIP](../../../scripts/build_powerbi_project.py), TMDL và [DAX tham chiếu](../../../dashboards/dax/nyc_taxi_measures.dax). Kiểm tra cả hai năm và một quận có dữ liệu hai tháng; sai số trước khi định dạng ≤ 0,01 USD. Không sửa công thức waterfall vốn đã có thành phần thứ ba.

### B4 · Trung bình · Refresh phụ thuộc máy

[ExportFolderPath](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.SemanticModel/definition/expressions.tmdl#L1) trỏ đường dẫn tuyệt đối trên máy thành viên. [PBIX](../../../dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbix) có `DataModel` nhúng (27.415.998 byte theo ZIP); mở bản Import không chứng minh Refresh thành công. Đặt tham số về thư mục Parquet máy demo, Refresh toàn bộ, lưu và mở lại, so KPI với mục 1. Không ghi khóa API vào PBIP hoặc repo.

**Hiện vật đã kiểm:** 20 bảng, 21 khai báo relationship, 91 khai báo measure. 7 trang lần lượt 17/10/9/7/9/13/11 visual container, tổng 76 gồm 25 slicer, 15 card, 7 textbox và 2 nút. Trang 4, 5 có `Drillthrough`. So 84 JSON trang/visual trong PBIX với PBIP: không thiếu tên file; 6 khác biệt quan sát được thuộc cấu hình viền, trục phụ hoặc nhãn tổng. Không suy ra toàn bộ semantic model nhúng giống hệt TMDL. Hai KPI tip và tốc độ dùng tỷ số tổng, không lấy trung bình các tỷ lệ nhóm.

## 5. AI và tính nhất quán khi xuất

### A1 · Trung bình · Có thể xuất kết quả AI cũ dù bước export báo OK

[Exporter, dòng 210–255](../../../etl/mage_taxi/data_exporters/export_parquet_for_powerbi.py#L210-L255): dưới 400 ngày thì sao chép artifact có sẵn; khi sinh AI gặp exception thì dùng file dự phòng nếu đích chưa tồn tại. File cũ tại đích có thể được giữ lại. Kiểm tra cuối đếm 22 file, không đối chiếu phiên bản dữ liệu AI. **Đủ file không đồng nghĩa AI vừa được tính từ kho hiện tại.**

Đọc [artifact đã lưu](../../../ai/artifacts/): 18 dòng tóm tắt ghi `gemini_api`; `ALL|Toàn NYC` khớp 89.888.448 chuyến và 2.456.825.580,10 USD. Chuỗi toàn NYC có 731 ngày lịch sử, 22 ngày gắn cờ, 30 ngày dự báo với 98.004.366,07 USD và 3.966.226 chuyến. Đây là tổng dự báo, không phải doanh thu thực tế. [Mã mô hình](../../../ai/forecast_and_anomaly.py#L257-L294) dùng đường khớp trên tập huấn luyện cho lịch sử; không dùng độ khớp đó thay sai số backtest ngoài mẫu.

**Sửa/test:** ghi `run_id`, phạm vi ngày, trạng thái `fresh/fallback/stale` và lỗi đã loại thông tin nhạy cảm. Khi không cùng phiên dữ liệu, hiện cảnh báo hoặc dùng DAX thay vì công bố nhận định cũ. Thử chạy mẫu và giả lập lỗi AI trong thư mục thử có sẵn file cũ. Đối chiếu `ALL|Toàn NYC` với KPI cùng lần xuất. Trang 7 dùng hai bảng AI tách rời; nếu muốn slicer quận lọc bảng tóm tắt, cần ánh xạ rõ hoặc chú thích bảng hiển thị mọi lát cắt.

## 6. Chỉnh Final Report và tiêu chí bàn giao

| Mục Final Report | Cách ghi khuyến nghị |
|---|---|
| §1.1, §5.2 | 7 trang gồm 5 nghiệp vụ, 1 Audit, 1 AI. Nếu nêu 74 thì ghi rõ loại 2 nút khỏi 76 container, không gọi toàn bộ là biểu đồ. |
| §3.1 | 20 đầu ra BI/GIS + 2 Parquet AI = 22 theo log. Phân biệt cấu hình CRON và lịch đã kích hoạt. |
| §3.1, §6.1 | Lượt lưu: 0,05 giây tại loader bỏ qua 24 file; 1,25 giây tạo manifest; 140,81 giây cả lượt CLI không dựng DDS. Nếu giữ 0,02 giây, đính kèm log tương ứng. |
| §3.3–3.4 | Snapshot lưu thay đổi vùng, Fact dùng phiên bản hiện hành. 14 luật đang kiểm trực tiếp 6/7 bảng OLAP. Chênh lớn nhất log hiện có là 0,002637 USD. |
| §4.1 | 1,72–7,41 ms trên bảng tổng hợp cho log hiện có; thay số từng hàng hoặc dẫn đúng lần đo khác. |
| §5.1–5.2 | 20 bảng, 21 quan hệ, 91 khai báo measure; nếu loại nhóm nào cần ghi quy ước. Thay cam kết lọc toàn bộ bằng ma trận B1. |
| §5.4 | Không suy từ KPI không lọc khớp sang mọi lát cắt đều đúng. Đính kèm ảnh và SQL cùng điều kiện lọc. |

### Checklist cho lần kiểm chứng tiếp theo

- [ ] Dùng DB thử độc lập cho E1–E4; không ghi đè minh chứng gốc. Lưu phiên bản môi trường, mã commit và tham số chạy.
- [ ] Chạy full từ DB sạch, đếm Raw từng file độc lập, lưu log đủ các bước gồm DDS. Chạy lại không đổi và reload có kiểm soát.
- [ ] Bổ sung R15/R16, chạy lại dbt và reconciliation. Lưu kết quả kể cả trường hợp âm tính khi cố ý làm thiếu một vai trò ở dữ liệu thử.
- [ ] Refresh trên máy demo, đối chiếu trang 1–7, kiểm tra Top 15, heatmap, biểu giá, giờ, drill-through, Audit và nguồn AI.
- [ ] Đồng bộ script sinh, PBIP, PBIX và Final Report; chỉ cập nhật số PASS sau khi có log mới.
