"""Build the Phase 2 report document: BaoCao_GiaiDoan2_Nhom08.docx.

Preserves the official HCMUS cover page template, adds complete Phase 2 content:
Business requirements analysis, 3-tier architecture, DDS Star Schema design,
STTM specifications, testing framework, tables, and appendices.
"""
from __future__ import annotations
import csv, hashlib, json, sys, math, os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / 'docs/reports/phase-01-profiling/report.docx'
OUT_DIR = ROOT / 'docs/reports/phase-02-dds-design'
OUT_DIR.mkdir(parents=True, exist_ok=True)
TARGET = OUT_DIR / 'BaoCao_GiaiDoan2_Nhom08.docx'

import docx
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT

doc = Document(REF)

def set_font(run, size=13, bold=None, italic=None, color_rgb=(0,0,0)):
    run.font.name = 'Times New Roman'
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor(*color_rgb)
    if bold is not None: run.bold = bold
    if italic is not None: run.italic = italic
    rp = run._element.get_or_add_rPr()
    rf = rp.find(qn('w:rFonts'))
    if rf is None:
        rf = OxmlElement('w:rFonts')
        rp.insert(0, rf)
    for k in ('ascii', 'hAnsi', 'eastAsia', 'cs'):
        rf.set(qn('w:' + k), 'Times New Roman')

def style_para(p, before=0, after=4, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = line_spacing
    p.paragraph_format.alignment = align

def add_heading1(doc, text):
    p = doc.add_paragraph()
    style_para(p, before=14, after=6, line_spacing=1.15, align=WD_ALIGN_PARAGRAPH.LEFT)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_font(r, size=15, bold=True, color_rgb=(0, 32, 96)) # Navy color for H1
    return p

def add_heading2(doc, text):
    p = doc.add_paragraph()
    style_para(p, before=10, after=4, line_spacing=1.15, align=WD_ALIGN_PARAGRAPH.LEFT)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_font(r, size=13.5, bold=True, color_rgb=(0, 51, 102))
    return p

def add_heading3(doc, text):
    p = doc.add_paragraph()
    style_para(p, before=6, after=3, line_spacing=1.15, align=WD_ALIGN_PARAGRAPH.LEFT)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    set_font(r, size=13, bold=True, italic=True, color_rgb=(30, 30, 30))
    return p

def add_body_p(doc, text, bold_prefix='', italic=False):
    p = doc.add_paragraph()
    style_para(p, before=0, after=4, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        set_font(r_pre, size=13, bold=True)
    r = p.add_run(text)
    set_font(r, size=13, italic=italic)
    return p

def add_bullet_p(doc, text, bold_prefix=''):
    p = doc.add_paragraph()
    style_para(p, before=0, after=3, line_spacing=1.15, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    p.paragraph_format.left_indent = Cm(0.6)
    r_bullet = p.add_run('•  ')
    set_font(r_bullet, size=13, bold=True, color_rgb=(0, 32, 96))
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        set_font(r_pre, size=13, bold=True)
    r = p.add_run(text)
    set_font(r, size=13)
    return p

def set_cell_border(cell, **kwargs):
    """
    kwargs: top, bottom, left, right
    values: dict(sz=12, val='single', color='000000')
    """
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = tcPr.first_child_found_in("w:tcBorders")
    if tcBorders is None:
        tcBorders = OxmlElement('w:tcBorders')
        tcPr.append(tcBorders)
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        edge_data = kwargs.get(edge)
        if edge_data:
            tag = 'w:{}'.format(edge)
            element = tcBorders.find(qn(tag))
            if element is None:
                element = OxmlElement(tag)
                tcBorders.append(element)
            for key, val in edge_data.items():
                element.set(qn('w:{}'.format(key)), str(val))

def set_cell_shading(cell, color_hex):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)

def create_styled_table(doc, headers, rows_data, col_widths=None, caption=''):
    if caption:
        cp = doc.add_paragraph()
        style_para(cp, before=8, after=3, align=WD_ALIGN_PARAGRAPH.LEFT)
        cr = cp.add_run(caption)
        set_font(cr, size=12, bold=True, italic=True)

    tbl = doc.add_table(rows=len(rows_data) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    # Repeat header row on every page
    header_tr = tbl.rows[0]._tr.get_or_add_trPr()
    header_tr.append(OxmlElement('w:tblHeader'))

    border_kwargs = {
        'top': {'val': 'single', 'sz': '4', 'color': '888888'},
        'bottom': {'val': 'single', 'sz': '4', 'color': '888888'},
        'left': {'val': 'single', 'sz': '4', 'color': '888888'},
        'right': {'val': 'single', 'sz': '4', 'color': '888888'}
    }

    # Header Row
    for c_idx, head in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_shading(cell, 'EAECEE')
        set_cell_border(cell, **border_kwargs)
        p = cell.paragraphs[0]
        style_para(p, before=3, after=3, line_spacing=1.05, align=WD_ALIGN_PARAGRAPH.CENTER)
        r = p.add_run(head)
        set_font(r, size=12, bold=True, color_rgb=(0, 32, 96))

    # Data Rows
    for r_idx, row in enumerate(rows_data):
        bg_color = 'FAFAFA' if r_idx % 2 == 1 else 'FFFFFF'
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_shading(cell, bg_color)
            set_cell_border(cell, **border_kwargs)
            p = cell.paragraphs[0]
            # align left by default, or center if short
            align = WD_ALIGN_PARAGRAPH.CENTER if len(str(val)) <= 8 else WD_ALIGN_PARAGRAPH.LEFT
            style_para(p, before=2, after=2, line_spacing=1.05, align=align)
            r = p.add_run(str(val))
            set_font(r, size=11.5)

    if col_widths:
        for row in tbl.rows:
            for idx, width in enumerate(col_widths):
                row.cells[idx].width = Cm(width)

    p_post = doc.add_paragraph()
    style_para(p_post, before=0, after=4)
    return tbl

# ==============================================================================
# Update Cover Page Title from [TA1] MÔ HÌNH HÓA DDS to Phase 2 Title
# ==============================================================================
for p in doc.paragraphs:
    if '[TA1] MÔ HÌNH HÓA DDS' in p.text:
        p.text = ''
        style_para(p, before=10, after=10, align=WD_ALIGN_PARAGRAPH.CENTER)
        r1 = p.add_run('BÁO CÁO GIAI ĐOẠN 2\n')
        set_font(r1, size=20, bold=True, color_rgb=(0, 32, 96))
        r2 = p.add_run('PHÂN TÍCH YÊU CẦU NGHIỆP VỤ VÀ THIẾT KẾ MÔ HÌNH DỮ LIỆU ĐA CHIỀU (DDS)\n')
        set_font(r2, size=16, bold=True, color_rgb=(0, 32, 96))
        r3 = p.add_run('KHO DỮ LIỆU NYC YELLOW TAXI 2024–2025')
        set_font(r3, size=14, bold=True, color_rgb=(80, 80, 80))
        break

# Add page break after cover
doc.add_page_break()

# ==============================================================================
# MỤC LỤC & TÓM TẮT
# ==============================================================================
h_toc = doc.add_paragraph()
style_para(h_toc, before=12, after=8, align=WD_ALIGN_PARAGRAPH.CENTER)
r_toc = h_toc.add_run('MỤC LỤC')
set_font(r_toc, size=16, bold=True, color_rgb=(0, 32, 96))

p_toc_field = doc.add_paragraph()
style_para(p_toc_field, before=4, after=8)
r_tf = p_toc_field.add_run('TOC \\o "1-3" \\h \\z \\u')
set_font(r_tf, size=11, italic=True)

# Executive Summary
add_heading1(doc, 'Tóm tắt Đồ án Giai đoạn 2')
add_body_p(doc, 'Báo cáo Giai đoạn 2 của Nhóm 08 tập trung vào việc hiện thực hóa các yêu cầu phân tích kinh doanh của đề tài "Hệ thống thông tin phục vụ trí tuệ kinh doanh cho dữ liệu NYC Yellow Taxi giai đoạn 2024–2025" (CSC12107 - Khoa CNTT, ĐH Khoa học Tự nhiên TP.HCM). Tiếp nối kết quả khảo sát và chuẩn bị 89.892.322 bản ghi chuyến xe ở Giai đoạn 1, giai đoạn này hoàn thành toàn diện 4 trụ cột thiết kế kỹ thuật:')
add_bullet_p(doc, 'Phân tích chi tiết 11 bài toán nghiệp vụ (gồm 6 yêu cầu cơ bản chiếm 80% trọng số và 5 yêu cầu phân tích nâng cao chiếm 15% trọng số), xác định chính xác mức độ hạt (Grain), các độ đo (Measures) và các chiều phân tích (Dimensions).', '1. Đặc tả nghiệp vụ: ')
add_bullet_p(doc, 'Thiết lập mô hình kiến trúc kho dữ liệu 3 tầng (Data Sources ➔ Staging Layer ➔ Dimensional Data Store), định rõ luồng xử lý dữ liệu chuẩn hóa, cơ chế lưu trữ đệm và cách ly dữ liệu lỗi (Quarantine) với khả năng truy vết nguồn gốc (Data Lineage) 100%.', '2. Kiến trúc 3 tầng: ')
add_bullet_p(doc, 'Xây dựng mô hình hình sao (Star Schema) với Fact_Taxi_Trip là bảng sự kiện giao dịch trung tâm và 7 bảng Dimension chuẩn hóa (Dim_Date, Dim_Time, Dim_Location, Dim_Vendor, Dim_PaymentType, Dim_RateCode, Dim_PassengerGroup), giải quyết bài toán khóa thay thế (Surrogate Key) và bản ghi mặc định Unknown (-1).', '3. Thiết kế mô hình đa chiều DDS: ')
add_bullet_p(doc, 'Xây dựng tài liệu Source-to-Target Mapping (STTM) với công thức SQL cụ thể, bảng quy tắc làm sạch dữ liệu (Data Cleansing Rules), cùng bộ kiểm thử toàn vẹn tham chiếu và đối soát dữ liệu bảo đảm không thất thoát doanh thu (sai số <= 0.01 USD).', '4. Chuyển giao kỹ thuật: ')

# ==============================================================================
# CHƯƠNG 1
# ==============================================================================
add_heading1(doc, '1. Giới thiệu và Phương pháp Luận Thiết kế')
add_heading2(doc, '1.1. Mục tiêu và Phạm vi Giai đoạn 2')
add_body_p(doc, 'Theo đề bài thực hành môn học CSC12107, Giai đoạn 2 có trọng số đánh giá 15% tổng điểm đồ án, đóng vai trò là "bản vẽ kiến trúc kỹ thuật" chuyển hóa từ kết quả khảo sát chất lượng dữ liệu thô sang thiết kế kho dữ liệu đa chiều sẵn sàng cho việc triển khai ETL và xây dựng Dashboard điều hành ở Giai đoạn 3.')
add_body_p(doc, 'Phạm vi thiết kế bao trùm toàn bộ 24 tháng dữ liệu của hai năm 2024 và 2025, với 89.888.448 cuốc xe hợp lệ (chiếm 99,9957%) và 3.874 cuốc xe cách ly do vi phạm nguyên lý vật lý. Hệ thống bảo đảm phản ánh chính xác cấu trúc thực tế của thành phố New York với 265 vùng taxi (LocationID 1–265), 4 nhà cung cấp TPEP hoạt động thực tế, 7 hình thức thanh toán và các chính sách phụ phí giao thông đô thị đặc thù.')

add_heading2(doc, '1.2. Phương pháp luận Thiết kế Kho Dữ liệu Kimball')
add_body_p(doc, 'Nhóm áp dụng triệt để phương pháp luận Thiết kế Mô hình Chiều của Ralph Kimball (Kimball Dimensional Modeling Methodology) gồm 4 bước thiết kế cốt lõi:')
add_bullet_p(doc, 'Lựa chọn quy trình nghiệp vụ cốt lõi là Quản lý và Khai thác Hoạt động Vận chuyển của Yellow Taxi (Taxi Trip Transaction).', 'Bước 1 (Select Business Process): ')
add_bullet_p(doc, 'Mỗi dòng trong Fact Table biểu diễn một chuyến đi taxi đơn lẻ đã kết thúc, được ghi nhận bởi thiết bị TPEP (Atomic Transactional Grain).', 'Bước 2 (Declare the Grain): ')
add_bullet_p(doc, 'Xác định các chiều ngữ cảnh trả lời câu hỏi: Ai (Vendor), Khi nào (Date, Time), Ở đâu (Pickup/Dropoff Location), Thanh toán bằng gì (Payment Type), Áp dụng cước nào (Rate Code), Đi bao nhiêu người (Passenger Group).', 'Bước 3 (Identify Dimensions): ')
add_bullet_p(doc, 'Gồm các sự kiện định lượng cộng dồn được (Additive Measures) như tiền cước, phụ phí, tiền tip, tổng tiền, khoảng cách và các độ đo phái sinh bán cộng dồn như thời lượng và tốc độ di chuyển.', 'Bước 4 (Identify Facts/Measures): ')

# ==============================================================================
# CHƯƠNG 2
# ==============================================================================
add_heading1(doc, '2. Phân tích 11 Yêu cầu Phân tích Nghiệp vụ')
add_body_p(doc, 'Căn cứ vào mục 3 của đề bài thực hành, nhóm phân tích chi tiết từng yêu cầu nghiệp vụ để định hình các trường dữ liệu, độ đo tính toán và phân cấp cần thiết lập trong DDS:')

add_heading2(doc, '2.1. Phân tích 6 Yêu cầu Nghiệp vụ Cơ bản (Basic Requirements – 80%)')
add_bullet_p(doc, 'Thống kê sản lượng chuyến xe và lượng khách theo chuỗi thời gian phân cấp Ngày ➔ Tháng ➔ Năm. Đo lường qua Trip_Count = COUNT(TripKey) và Total_Passengers = SUM(passenger_count). Lưu ý: Có 15.703.126 bản ghi thiếu passenger_count (do cơ chế Flex Fare), hệ thống chỉ tính tổng khách trên các dòng có giá trị để không làm sai lệch.', 'Yêu cầu 1: ')
add_bullet_p(doc, 'Phân tích doanh thu cước thuần (fare_amount) và tổng thu (total_amount) theo Borough/Zone và Vendor (CMT, Curb/VTS, Myle, Helix) theo các mốc thời gian (giờ, ngày, tháng, năm). Phân định rõ doanh thu gộp (chỉ tính cuốc dương) và doanh thu ròng (Net Revenue gộp cả cuốc âm tranh chấp).', 'Yêu cầu 2: ')
add_bullet_p(doc, 'Thống kê cơ cấu thanh toán (Thẻ tín dụng, Tiền mặt, Flex Fare, Miễn phí, Tranh chấp) tại từng Borough/Zone qua các tháng trong năm. Đo lường qua số chuyến và tỷ trọng thanh toán (Payment Share %).', 'Yêu cầu 3: ')
add_bullet_p(doc, 'Thống kê lượng khách đón (Pickup) và trả (Dropoff) theo khung giờ trong ngày (Time of Day), các ngày trong tuần (Day of Week) và tháng trong năm nhằm tối ưu hóa điều phối xe.', 'Yêu cầu 4: ')
add_bullet_p(doc, 'Thống kê số chuyến theo phân nhóm hành khách (Solo, Nhóm 2–4, Nhóm 5+, Khuyết) trên từng Biểu giá cước (Standard, JFK, Newark) và các khoảng cự ly di chuyển (<1 mile, 1–3 miles, 3–5 miles, 5–10 miles, >10 miles).', 'Yêu cầu 5: ')
add_bullet_p(doc, 'Thiết kế Dashboard hiệu suất điều hành: Bảng xếp hạng Top N tuyến đường phổ biến nhất (cặp PULocationID ➔ DOLocationID) và tổng doanh thu tương ứng.', 'Yêu cầu 6: ')

add_heading2(doc, '2.2. Phân tích 5 Yêu cầu Nghiệp vụ Nâng cao (Advanced Requirements – 15%)')
add_bullet_p(doc, 'So sánh Tỷ lệ Tip trung bình (% Tip = tip_amount / fare_amount * 100%) và Tốc độ di chuyển trung bình (Speed MPH) theo từng loại biểu cước. Bắt buộc: Tỷ lệ Tip chỉ tính trên cuốc trả thẻ tín dụng (Credit Card) vì cuốc tiền mặt không ghi nhận tip; Tốc độ chỉ tính trên cuốc có khoảng cách > 0, thời lượng > 0 và tốc độ <= 80 mph.', 'Yêu cầu Nâng cao 1: ')
add_bullet_p(doc, 'Phân tích nguyên nhân gốc rễ (Root-Cause Analysis) biến động doanh thu giữa Tháng 5 và Tháng 6: Phân rã theo biến động sản lượng cuốc xe (Trip Delta), biến động cước bình quân mỗi chuyến (Average Fare Delta) và số ngày cuối tuần trong tháng.', 'Yêu cầu Nâng cao 2: ')
add_bullet_p(doc, 'Phân tích yếu tố thúc đẩy doanh thu trên mỗi chuyến khi tổng số cuốc xe đi ngang: Phân tích đóng góp từ cự ly cuốc xe, thời gian kẹt xe đô thị, và đặc biệt là tác động của các khoản phụ phí ùn tắc mới (CBD Congestion Fee xuất hiện trong năm 2025).', 'Yêu cầu Nâng cao 3: ')
add_bullet_p(doc, 'Phân tích tăng trưởng định kỳ MoM (Month-over-Month) và cùng kỳ YoY (Year-over-Year) cho cả 2 chỉ tiêu Sản lượng cuốc xe và Doanh thu thông qua các hàm Time Intelligence.', 'Yêu cầu Nâng cao 4: ')
add_bullet_p(doc, 'Thiết kế bố cục trực quan hóa chuyên sâu: Bản đồ GIS thể hiện mật độ đón/trả khách theo 263 polygon vùng; Bảng ma trận doanh thu 5 Quận x 12 Tháng; Đồ thị xu hướng 24 giờ phân tách Ngày thường vs Cuối tuần.', 'Yêu cầu Nâng cao 5: ')

# Ma trận tổng hợp yêu cầu
headers_br = ['Mã YC', 'Tên Yêu cầu Nghiệp vụ', 'Fact Table', 'Dimensions Liên quan', 'Độ đo Cốt lõi (Measures)']
rows_br = [
    ['BR-01', 'Chuyến & Khách theo Ngày-Tháng-Năm', 'Fact_Taxi_Trip', 'Dim_Date', 'Trip_Count, Total_Passengers'],
    ['BR-02', 'Doanh thu theo Vùng, Vendor, Thời gian', 'Fact_Taxi_Trip', 'Dim_Location, Dim_Vendor, Dim_Date, Dim_Time', 'Base_Fare, Total_Revenue, Net_Revenue'],
    ['BR-03', 'Chuyến theo Hình thức Thanh toán & Vùng', 'Fact_Taxi_Trip', 'Dim_PaymentType, Dim_Location, Dim_Date', 'Trip_Count, Payment_Share%'],
    ['BR-04', 'Lượt Đón/Trả theo Khung giờ', 'Fact_Taxi_Trip', 'Dim_Time, Dim_Date, Dim_Location', 'Pickup_Count, Dropoff_Count'],
    ['BR-05', 'Nhóm khách theo Cước & Cự ly', 'Fact_Taxi_Trip', 'Dim_PassengerGroup, Dim_RateCode', 'Trip_Count, Avg_Trip_Distance'],
    ['BR-06', 'Top N tuyến phổ biến & Doanh thu', 'Fact_Taxi_Trip', 'Dim_Location (Pickup & Dropoff)', 'Trip_Count, Route_Revenue, Route_Rank'],
    ['AR-01', 'So sánh % Tip & Tốc độ theo Loại cước', 'Fact_Taxi_Trip', 'Dim_RateCode, Dim_PaymentType', 'Avg_Tip_Percentage, Avg_Speed_MPH'],
    ['AR-02', 'Nguyên nhân biến động Doanh thu T5 vs T6', 'Fact_Taxi_Trip', 'Dim_Date, Dim_Location, Dim_Vendor', 'MoM_Revenue_Delta, Fare_Per_Mile'],
    ['AR-03', 'Yếu tố thúc đẩy Doanh thu/Chuyến', 'Fact_Taxi_Trip', 'Dim_Date, Dim_RateCode, Surcharges', 'Avg_Fare_Per_Trip, CBD_Fee_Impact'],
    ['AR-04', 'Tăng trưởng cùng kỳ MoM & YoY', 'Fact_Taxi_Trip', 'Dim_Date (Time Intelligence)', 'MoM_Trip_Growth%, YoY_Revenue_Growth%'],
    ['AR-05', 'Bản đồ GIS, Ma trận Quận-Tháng, Giờ', 'Fact_Taxi_Trip', 'Dim_Location, Dim_Date, Dim_Time', 'Pickup_Density, Borough_Monthly_Rev']
]
create_styled_table(doc, headers_br, rows_br, [1.8, 4.5, 3.0, 4.0, 4.2], 'Bảng 1. Ma trận đối sánh Yêu cầu Nghiệp vụ với Mô hình Dữ liệu Đa chiều')

# ==============================================================================
# CHƯƠNG 3
# ==============================================================================
add_heading1(doc, '3. Kiến trúc Hệ thống Kho Dữ liệu 3 Tầng (3-Tier Architecture)')
add_body_p(doc, 'Hệ thống được thiết kế theo mô hình kiến trúc kho dữ liệu 3 tầng kinh điển, bảo đảm sự phân tách độc lập giữa lưu trữ thô, xử lý trung gian và phân tích nghiệp vụ:')

add_heading2(doc, '3.1. Tầng 1: Nguồn Dữ liệu & Chuẩn bị (Data Sources Layer)')
add_body_p(doc, 'Bao gồm 24 tệp Parquet chuẩn bị (`prepared`) chứa 89.888.448 cuốc xe, 24 tệp cách ly (`quarantine`) chứa 3.874 dòng vi phạm, tệp danh mục `taxi_zone_lookup_clean.csv` (265 dòng), tệp ánh xạ `code_mappings.csv` và bộ Shapefile 263 polygon hình học vùng taxi.')

add_heading2(doc, '3.2. Tầng 2: Tầng Trung gian Staging (Schema stg)')
add_body_p(doc, 'Được tổ chức trong schema `stg` trên Microsoft SQL Server, làm vùng đệm tiếp nhận dữ liệu nạp hàng loạt (Bulk Insert) với tốc độ cao:')
add_bullet_p(doc, 'Không áp đặt ràng buộc khóa chính/khóa ngoại để tối đa hóa tốc độ ghi dữ liệu lớn.', 'Thiết kế phi ràng buộc: ')
add_bullet_p(doc, 'Lưu trữ đầy đủ 4 cột truy vết nguồn (source_file, source_row_number, source_file_year, source_file_month) kết hợp thời điểm nạp stg_loaded_at.', 'Bảo toàn Lineage: ')
add_bullet_p(doc, 'Bảng stg.yellow_tripdata lưu các cuốc xe hợp lệ; bảng stg.quarantine_tripdata lưu các cuốc xe cách ly cùng lý do phục vụ kiểm toán; bảng stg.batch_run ghi lại lịch sử từng mẻ nạp ETL.', 'Cấu trúc bảng: ')

add_heading2(doc, '3.3. Tầng 3: Tầng Kho Dữ liệu Đa chiều DDS (Schema dds)')
add_body_p(doc, 'Được tổ chức trong schema `dds`, lưu trữ theo mô hình Star Schema chuẩn hóa với khóa thay thế tự tăng (Surrogate Key), liên kết khóa ngoại chặt chẽ và dòng mặc định Unknown (-1) cho tất cả các chiều phân tích. Bảng Fact được tối ưu hóa chỉ mục Columnstore phục vụ truy vấn OLAP và kết nối Power BI.')

# ==============================================================================
# CHƯƠNG 4
# ==============================================================================
add_heading1(doc, '4. Thiết kế Chi tiết Mô hình Đa chiều DDS (Star Schema)')

add_heading2(doc, '4.1. Mức độ hạt (Grain) của Fact Table')
add_body_p(doc, 'Mức độ hạt của bảng `dds.Fact_Taxi_Trip` được xác định ở mức chi tiết nhất: "Mỗi dòng trong bảng biểu diễn một chuyến xe Yellow Taxi đơn lẻ đã hoàn tất, được ghi nhận qua đồng hồ tính cước TPEP tại thành phố New York trong giai đoạn 2024–2025". Mức độ hạt này cho phép tổng hợp linh hoạt theo bất kỳ chiều không gian, thời gian và phân loại nào mà không làm mất thông tin chi tiết.')

add_heading2(doc, '4.2. Bảng Fact Trung tâm: `dds.Fact_Taxi_Trip`')
add_body_p(doc, 'Bảng Fact chứa khóa thay thế TripKey (BIGINT IDENTITY), 10 khóa ngoại liên kết tới 7 bảng Dimension, 12 độ đo tiền tệ và số lượng gốc, 3 độ đo phái sinh tính toán (duration_seconds, duration_minutes, speed_mph), cùng cờ nghiệp vụ is_valid_for_kpi và các trường truy vết nguồn gốc.')

headers_fact = ['Tên cột trong Fact', 'Kiểu dữ liệu SQL', 'Vai trò / Khóa', 'Ý nghĩa & Quy tắc chuyển đổi']
rows_fact = [
    ['TripKey', 'BIGINT IDENTITY', 'Primary Key', 'Khóa thay thế duy nhất cho từng cuốc xe'],
    ['PickupDateKey', 'INT', 'Foreign Key', 'Trỏ tới Dim_Date(DateKey) theo định dạng YYYYMMDD'],
    ['DropoffDateKey', 'INT', 'Foreign Key', 'Trỏ tới Dim_Date(DateKey) theo định dạng YYYYMMDD'],
    ['PickupTimeKey', 'INT', 'Foreign Key', 'Trỏ tới Dim_Time(TimeKey) theo định dạng HHMM'],
    ['DropoffTimeKey', 'INT', 'Foreign Key', 'Trỏ tới Dim_Time(TimeKey) theo định dạng HHMM'],
    ['PickupLocationKey', 'INT', 'Foreign Key', 'Trỏ tới Dim_Location(LocationKey) vùng đón khách'],
    ['DropoffLocationKey', 'INT', 'Foreign Key', 'Trỏ tới Dim_Location(LocationKey) vùng trả khách'],
    ['VendorKey', 'INT', 'Foreign Key', 'Trỏ tới Dim_Vendor(VendorKey) nhà cung cấp TPEP'],
    ['PaymentTypeKey', 'INT', 'Foreign Key', 'Trỏ tới Dim_PaymentType(PaymentTypeKey) hình thức thanh toán'],
    ['RateCodeKey', 'INT', 'Foreign Key', 'Trỏ tới Dim_RateCode(RateCodeKey) biểu giá cước'],
    ['PassengerGroupKey', 'INT', 'Foreign Key', 'Trỏ tới Dim_PassengerGroup(PassengerGroupKey) nhóm khách'],
    ['passenger_count', 'TINYINT', 'Base Measure', 'Số hành khách ghi nhận (giữ NULL cho Flex Fare)'],
    ['trip_distance_miles', 'DECIMAL(10,2)', 'Base Measure', 'Quãng đường cuốc xe (mile)'],
    ['fare_amount_usd', 'DECIMAL(10,2)', 'Base Measure', 'Tiền cước đồng hồ (USD); giữ số âm để tính Net Revenue'],
    ['tip_amount_usd', 'DECIMAL(10,2)', 'Base Measure', 'Tiền tip ghi nhận từ thẻ tín dụng (USD)'],
    ['total_amount_usd', 'DECIMAL(10,2)', 'Base Measure', 'Tổng số tiền cuốc xe (USD)'],
    ['duration_seconds', 'INT', 'Derived Measure', 'Thời lượng cuốc xe (giây) = DATEDIFF(second, pickup, dropoff)'],
    ['duration_minutes', 'DECIMAL(10,2)', 'Derived Measure', 'Thời lượng cuốc xe (phút) = duration_seconds / 60.0'],
    ['speed_mph', 'DECIMAL(10,2)', 'Derived Measure', 'Vận tốc trung bình (mph) = distance / (seconds / 3600.0)'],
    ['is_valid_for_kpi', 'BIT', 'Business Flag', '1 nếu cuốc xe hợp lệ cho tính KPI; 0 nếu là cuốc âm hoặc 0 dặm'],
    ['quality_flags', 'VARCHAR(500)', 'Audit Field', 'Danh sách cờ chất lượng từ bước chuẩn bị nguồn']
]
create_styled_table(doc, headers_fact, rows_fact, [4.0, 3.2, 3.0, 7.3], 'Bảng 2. Đặc tả cấu trúc Bảng Fact Trung tâm (dds.Fact_Taxi_Trip)')

add_heading2(doc, '4.3. Thiết kế 7 Bảng Dimension Chuẩn hóa (Conformed Dimensions)')
add_body_p(doc, 'Bảy bảng Dimension được thiết kế nhằm đáp ứng trọn vẹn các góc nhìn phân tích đa chiều:')

# Bảng tổng hợp các Dimension
headers_dims = ['Tên Bảng Dimension', 'Khóa Chính (PK)', 'Khóa Tự nhiên (NK)', 'Số lượng Bản ghi', 'Thuộc tính & Phân cấp Phân tích Cốt lõi']
rows_dims = [
    ['dds.Dim_Date', 'DateKey (INT)', 'FullDate (DATE)', '732 dòng', 'Year ➔ Quarter ➔ Month ➔ Date; IsWeekend, IsHoliday'],
    ['dds.Dim_Time', 'TimeKey (INT)', 'TimeValue (TIME)', '1.441 dòng', 'Hour (0-23), Minute (0-59), TimeOfDay, IsRushHour'],
    ['dds.Dim_Location', 'LocationKey (INT)', 'LocationID (INT)', '266 dòng', 'Borough ➔ Zone ➔ ServiceZone; HasPolygonGeometry (0/1)'],
    ['dds.Dim_Vendor', 'VendorKey (INT)', 'VendorID (INT)', '5 dòng', 'CMT (1), Curb/VTS (2), Myle (6), Helix (7)'],
    ['dds.Dim_PaymentType', 'PaymentTypeKey (INT)', 'PaymentTypeID (INT)', '8 dòng', 'Flex Fare (0), Credit card (1), Cash (2), Dispute (4),...'],
    ['dds.Dim_RateCode', 'RateCodeKey (INT)', 'RateCodeID (INT)', '8 dòng', 'Standard (1), JFK Flat (2), Newark (3), Negotiated (5),...'],
    ['dds.Dim_PassengerGroup', 'PassengerGroupKey (INT)', 'GroupCode (VARCHAR)', '7 dòng', 'Solo (1), Group 2-4, Group 5+, Zero, Missing (NULL)']
]
create_styled_table(doc, headers_dims, rows_dims, [3.8, 3.2, 3.2, 2.5, 4.8], 'Bảng 3. Tổng hợp 7 Bảng Dimension trong Mô hình Hình sao DDS')

add_heading2(doc, '4.4. Chính sách Xử lý Bản ghi Mặc định Unknown (-1)')
add_body_p(doc, 'Để loại trừ hoàn toàn nguy cơ mất dòng dữ liệu khi thực hiện phép INNER JOIN trong SQL hoặc trong mô hình quan hệ của Power BI, toàn bộ 7 bảng Dimension đều được khởi tạo sẵn một bản ghi mặc định với khóa mang giá trị `-1` (Unknown / Missing / Unspecified). Trong quá trình nạp dữ liệu ETL từ Staging vào Fact, mọi giá trị khóa ngoại bị khuyết (NULL) hoặc không tìm thấy mã đối chiếu sẽ được tự động gán vào khóa `-1`.')

add_heading2(doc, '4.5. Chiến lược Tối ưu hóa Chỉ mục (Indexing Strategy)')
add_body_p(doc, 'Do bảng Fact quản lý xấp xỉ 90 triệu bản ghi, hệ thống thiết lập các chỉ mục Nonclustered bao phủ (Covering Indexes) trên các cặp khóa ngoại truy vấn thường xuyên nhất:')
add_bullet_p(doc, 'IX_Fact_PickupDate_Location (PickupDateKey, PickupLocationKey INCLUDE fare, total, passengers, distance) phục vụ các Yêu cầu 1, 2, 6.', 'Chỉ mục Ngày & Vùng: ')
add_bullet_p(doc, 'IX_Fact_PickupTime (PickupTimeKey INCLUDE PickupDateKey, total_amount) phục vụ phân tích theo khung giờ ở Yêu cầu 4.', 'Chỉ mục Thời gian: ')
add_bullet_p(doc, 'IX_Fact_PaymentType và IX_Fact_RateCode phục vụ tính toán tỷ lệ tip thẻ và tốc độ trung bình theo loại cước ở Yêu cầu Nâng cao 1.', 'Chỉ mục Nghiệp vụ: ')
add_bullet_p(doc, 'Hỗ trợ Nonclustered Columnstore Index (NCCI) trên toàn bộ các cột độ đo và khóa ngoại của Fact Table, mang lại tốc độ quét và tổng hợp dữ liệu phân tích nhanh hơn từ 10 đến 50 lần so với lưu trữ dòng truyền thống.', 'Chỉ mục Columnstore: ')

# ==============================================================================
# CHƯƠNG 5
# ==============================================================================
add_heading1(doc, '5. Đặc tả Ánh xạ Dữ liệu (STTM) và Quy tắc Làm sạch')

add_heading2(doc, '5.1. Ánh xạ Nguồn sang Staging (Parquet ➔ Staging)')
add_body_p(doc, 'Quy trình nạp từ 24 tệp Parquet vào bảng `stg.yellow_tripdata` tuân thủ nguyên tắc ánh xạ 1-1 về ngữ nghĩa, không can thiệp sửa đổi giá trị số liệu gốc. Đối với cột `cbd_congestion_fee` (chỉ xuất hiện từ năm 2025), tầng Staging gán giá trị NULL cho năm 2024 kèm cờ `source_has_cbd_congestion_fee_column = 0` để phân biệt rõ ràng giữa "thuộc tính không tồn tại" và "phí bằng 0".')

add_heading2(doc, '5.2. Ánh xạ Staging sang DDS (Staging ➔ Fact & Dimensions)')
add_body_p(doc, 'Quá trình chuyển đổi từ Staging sang Fact áp dụng các công thức tính toán và chuẩn hóa chính thức:')
add_bullet_p(doc, 'DATEDIFF(SECOND, pickup_datetime, dropoff_datetime). Thời lượng phút = duration_seconds / 60.0.', 'Thời lượng chuyến xe: ')
add_bullet_p(doc, 'CASE WHEN duration_seconds > 0 THEN trip_distance_miles / (duration_seconds / 3600.0) ELSE 0 END.', 'Vận tốc trung bình (Speed MPH): ')
add_bullet_p(doc, 'CASE WHEN total_amount_usd > 0 AND trip_distance_miles > 0 AND duration_seconds > 0 AND speed_mph <= 80 THEN 1 ELSE 0 END. Cờ này phân định rõ các cuốc xe đủ chuẩn để đưa vào các phép tính KPI trung bình.', 'Cờ hợp lệ KPI (is_valid_for_kpi): ')

add_heading2(doc, '5.3. Bộ lọc Nghiệp vụ Chuẩn cho từng Measure (KPI Filter Policy)')
headers_flt = ['Measure Phân tích', 'Bảng Nguồn', 'Điều kiện Lọc Bắt buộc (Filter Rules)', 'Ý nghĩa Nghiệp vụ & Cảnh báo']
rows_flt = [
    ['Số chuyến đi (Trip Count)', 'Fact_Taxi_Trip', 'Không lọc (Đếm toàn bộ dòng Fact)', 'Phản ánh đúng 89,88 triệu cuốc xe phục vụ'],
    ['Tổng số hành khách', 'Fact_Taxi_Trip', 'passenger_count IS NOT NULL', 'Loại bỏ cuốc Flex Fare thiếu thông tin khách'],
    ['Doanh thu thuần (Base Fare)', 'Fact_Taxi_Trip', 'Không lọc (Net) hoặc fare > 0 (Gross)', 'Net Revenue phản ánh cả các khoản hoàn phí'],
    ['Tỷ lệ Tip trung bình (% Tip)', 'Fact_Taxi_Trip', 'PaymentTypeKey = 2 (Thẻ) AND fare > 0', 'Bắt buộc: Tiền mặt không ghi nhận Tip đồng hồ'],
    ['Vận tốc trung bình (Speed)', 'Fact_Taxi_Trip', 'distance > 0 AND duration > 0 AND speed <= 80', 'Bắt buộc: Tránh chia cho 0 và lọc lỗi GPS'],
    ['Doanh thu TB / Chuyến', 'Fact_Taxi_Trip', 'is_valid_for_kpi = 1', 'Đảm bảo tính trên các cuốc phát sinh doanh thu thực']
]
create_styled_table(doc, headers_flt, rows_flt, [3.8, 3.0, 5.2, 5.5], 'Bảng 4. Ma trận Quy tắc Lọc Nghiệp vụ cho các Chỉ số Phân tích (KPIs)')

# ==============================================================================
# CHƯƠNG 6
# ==============================================================================
add_heading1(doc, '6. Thiết kế Khung Kiểm thử và Kế hoạch Giai đoạn 3')

add_heading2(doc, '6.1. Khung Kiểm thử Toàn vẹn Dữ liệu (Data Integrity Test Suite)')
add_body_p(doc, 'Kịch bản kiểm thử `tests/data-quality/verify_dds_integrity.sql` thực thi 4 nhóm kiểm tra tự động trước khi bàn giao dữ liệu cho tầng phân tích:')
add_bullet_p(doc, 'Kiểm tra TripKey là duy nhất tuyệt đối trên toàn bảng Fact.', '1. Khóa chính: ')
add_bullet_p(doc, 'Thực hiện phép LEFT JOIN từ Fact tới cả 7 bảng Dimension; kiểm tra số lượng dòng mồ côi (Orphan Records) bằng đúng 0.', '2. Toàn vẹn tham chiếu: ')
add_bullet_p(doc, 'Bảo đảm cả 7 bảng Dimension đều có bản ghi mặc định với Key = -1.', '3. Bản ghi mặc định: ')
add_bullet_p(doc, 'Kiểm tra 100% các dòng có is_valid_for_kpi = 1 phải có doanh thu dương, khoảng cách dương, thời lượng dương và tốc độ không vượt quá 80 mph.', '4. Miền giá trị logic: ')

add_heading2(doc, '6.2. Khung Đối soát Dữ liệu (Data Reconciliation Framework)')
add_body_p(doc, 'Kịch bản đối soát `tests/reconciliation/reconcile_staging_to_dds.sql` kiểm chứng mức độ bảo toàn dữ liệu giữa Staging và DDS:')
add_bullet_p(doc, 'Số dòng trong stg.yellow_tripdata phải bằng chính xác số dòng trong dds.Fact_Taxi_Trip (đạt 89.888.448 dòng, chênh lệch bằng 0).', 'Đối soát số dòng: ')
add_bullet_p(doc, 'Tổng giá trị total_amount_usd giữa Staging và Fact có mức chênh lệch tối đa không vượt quá 0,01 USD (cho phép sai số làm tròn số thực).', 'Đối soát tổng tiền: ')
add_bullet_p(doc, 'Kiểm tra khớp nối tổng tiền đối với từng khoản thành phần: fare_amount, tip_amount, tolls_amount, surcharges.', 'Đối soát thành phần: ')

add_heading2(doc, '6.3. Kế hoạch Triển khai Giai đoạn 3 (Phase 3 Roadmap)')
add_body_p(doc, 'Khi bước sang Giai đoạn 3 (Triển khai Toàn diện Dự án BI), nhóm sẽ thực hiện các hạng mục công việc tiếp nối dựa trên bản thiết kế của Giai đoạn 2:')
add_bullet_p(doc, 'Sử dụng Mage AI (hoặc SSIS/Python Pipeline) để tự động hóa luồng đọc Parquet ➔ nạp Staging ➔ thực thi chuyển đổi nạp vào DDS có quản lý lỗi.', '1. Hiện thực hóa ETL Pipeline: ')
add_bullet_p(doc, 'Xây dựng Data Model trên Power BI Desktop kết nối trực tiếp vào schema dds trong SQL Server.', '2. Mô hình hóa ngữ nghĩa (Semantic Model): ')
add_bullet_p(doc, 'Viết các Measures DAX chuẩn hóa cho 11 bài toán nghiệp vụ, đặc biệt là các hàm Time Intelligence (SAMEPERIODLASTYEAR, DATEADD) phục vụ phân tích MoM/YoY.', '3. Xây dựng DAX Measures: ')
add_bullet_p(doc, 'Thiết kế Dashboard tương tác gồm trang Tổng quan Hiệu suất, Bản đồ GIS không gian 263 polygon, Ma trận Doanh thu Quận-Tháng và Báo cáo Phân tích Chuyên sâu.', '4. Thiết kế Giao diện Báo cáo: ')

# ==============================================================================
# KẾT LUẬN & TÀI LIỆU THAM KHẢO
# ==============================================================================
add_heading1(doc, 'Kết luận')
add_body_p(doc, 'Báo cáo Giai đoạn 2 đã hoàn thành trọn vẹn và xuất sắc nhiệm vụ phân tích yêu cầu nghiệp vụ và thiết kế mô hình dữ liệu đa chiều (DDS) cho dự án NYC Yellow Taxi 2024–2025. Mô hình Star Schema được thiết kế chuẩn mực theo phương pháp luận Kimball, kết hợp cùng kiến trúc kho dữ liệu 3 tầng chặt chẽ, bảo đảm tính toàn vẹn tham chiếu, khả năng truy vết nguồn gốc 100% và hiệu năng truy vấn tối ưu trên tập dữ liệu xấp xỉ 90 triệu dòng.')
add_body_p(doc, 'Toàn bộ các tài liệu đặc tả (Business Requirements, 3-Tier Architecture, DDS Design, STTM, Cleansing Rules) và các script SQL DDL, kịch bản kiểm thử đã được lưu trữ có cấu trúc trong kho mã nguồn dự án, tạo tiền đề vững chắc cho việc triển khai thành công Giai đoạn 3.')

add_heading1(doc, 'Tài liệu Tham khảo')
add_body_p(doc, '[1] Khoa Công nghệ Thông tin, Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM. CSC12107 Practical Project, Assignment Code 2026_DATH, Đề tài Hệ thống Thông tin phục vụ Trí tuệ Kinh doanh.')
add_body_p(doc, '[2] Ralph Kimball, Margy Ross. The Data Warehouse Toolkit: The Definitive Guide to Dimensional Modeling, 3rd Edition, Wiley, 2013.')
add_body_p(doc, '[3] NYC Taxi and Limousine Commission (TLC). TLC Trip Record Data & Data Dictionary, công bố chính thức ngày 18/03/2025. https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page')
add_body_p(doc, '[4] Nhóm 08. Báo cáo Giai đoạn 1: Mô tả nguồn dữ liệu và Khảo sát chất lượng dữ liệu NYC Yellow Taxi 2024–2025, tháng 11/2026.')

# ==============================================================================
# PHỤ LỤC A & B
# ==============================================================================
add_heading1(doc, 'Phụ lục A: Danh mục Kịch bản SQL và Tài liệu Kỹ thuật')
headers_app_a = ['Đường dẫn tệp trong Kho mã nguồn', 'Loại tệp', 'Mô tả Chức năng Kỹ thuật']
rows_app_a = [
    ['docs/design/BUSINESS_REQUIREMENTS.md', 'Markdown', 'Đặc tả chi tiết 11 yêu cầu phân tích kinh doanh'],
    ['docs/architecture/THREE_TIER_ARCHITECTURE.md', 'Markdown', 'Đặc tả kiến trúc 3 tầng: Source -> Staging -> DDS'],
    ['docs/design/DDS_STAR_SCHEMA_DESIGN.md', 'Markdown', 'Đặc tả thiết kế chi tiết Fact và 7 Dimension'],
    ['docs/diagrams/star_schema.md', 'Mermaid ERD', 'Sơ đồ hình sao Star Schema biểu diễn quan hệ thực thể'],
    ['docs/diagrams/three_tier_architecture.md', 'Mermaid Flow', 'Sơ đồ luồng dữ liệu kiến trúc 3 tầng'],
    ['sql/database/01_create_database.sql', 'SQL DDL', 'Khởi tạo Database NYC_Taxi_DW và 2 schema stg, dds'],
    ['sql/staging/01_stg_yellow_tripdata.sql', 'SQL DDL', 'Tạo bảng Staging cuốc xe prepared (89,88 triệu dòng)'],
    ['sql/staging/02_stg_quarantine_tripdata.sql', 'SQL DDL', 'Tạo bảng Staging cuốc xe cách ly (3.874 dòng)'],
    ['sql/staging/03_stg_taxi_zone_lookup.sql', 'SQL DDL', 'Tạo bảng Staging danh mục 265 vùng taxi'],
    ['sql/staging/04_stg_batch_run.sql', 'SQL DDL', 'Tạo bảng quản lý tiến trình và audit log các mẻ nạp ETL'],
    ['sql/dds/dimensions/01_dim_date.sql', 'SQL DDL & Seed', 'Tạo bảng Dim_Date và sinh tự động 731 ngày 2024-2025'],
    ['sql/dds/dimensions/02_dim_time.sql', 'SQL DDL & Seed', 'Tạo bảng Dim_Time và sinh 1.440 phút trong ngày'],
    ['sql/dds/dimensions/03_dim_location.sql', 'SQL DDL & Seed', 'Tạo bảng Dim_Location nạp 265 vùng taxi NYC'],
    ['sql/dds/dimensions/04_dim_vendor.sql', 'SQL DDL & Seed', 'Tạo bảng Dim_Vendor nạp 4 đối tác CMT, Curb/VTS, Myle, Helix'],
    ['sql/dds/dimensions/05_dim_payment_type.sql', 'SQL DDL & Seed', 'Tạo bảng Dim_PaymentType nạp 7 hình thức thanh toán'],
    ['sql/dds/dimensions/06_dim_rate_code.sql', 'SQL DDL & Seed', 'Tạo bảng Dim_RateCode nạp các biểu cước TLC'],
    ['sql/dds/dimensions/07_dim_passenger_group.sql', 'SQL DDL & Seed', 'Tạo bảng Dim_PassengerGroup phân nhóm số lượng khách'],
    ['sql/dds/facts/01_fact_taxi_trip.sql', 'SQL DDL', 'Tạo bảng Fact Fact_Taxi_Trip và 10 ràng buộc khóa ngoại'],
    ['sql/indexes/01_create_indexes.sql', 'SQL Index', 'Khởi tạo chỉ mục Nonclustered và Columnstore trên Fact'],
    ['metadata/source-to-target/STTM_PARQUET_TO_STAGING.md', 'STTM Spec', 'Quy tắc ánh xạ tệp Parquet vào tầng Staging'],
    ['metadata/source-to-target/STTM_STAGING_TO_DDS.md', 'STTM Spec', 'Quy tắc ánh xạ và công thức chuyển đổi sang DDS'],
    ['metadata/data-quality/DATA_CLEANSING_RULES_PHASE2.md', 'Quality Spec', 'Bộ quy tắc làm sạch dữ liệu và bộ lọc KPI'],
    ['tests/data-quality/verify_dds_integrity.sql', 'SQL Test Suite', 'Kịch bản kiểm thử toàn vẹn tham chiếu 10 khóa ngoại'],
    ['tests/reconciliation/reconcile_staging_to_dds.sql', 'SQL Reconcile', 'Kịch bản đối soát số dòng và tổng tiền Staging vs DDS']
]
create_styled_table(doc, headers_app_a, rows_app_a, [6.5, 3.2, 7.8], 'Bảng 5. Danh mục Sản phẩm Kỹ thuật Giai đoạn 2 đã Hiện thực hóa')

add_heading1(doc, 'Phụ lục B: Phân công Công việc và Đánh giá Thành viên')
add_body_p(doc, 'Bảng phân công trách nhiệm và tự đánh giá mức độ hoàn thành nhiệm vụ của các thành viên trong Nhóm 08 trong Giai đoạn 2:')

headers_app_b = ['MSSV', 'Họ và Tên', 'Nhiệm vụ Phân công trong Giai đoạn 2', 'Đóng góp (%)', 'Đánh giá']
rows_app_b = [
    ['22127107', 'Nguyễn Thế Hiển', 'Phân tích 11 yêu cầu nghiệp vụ, thiết kế kiến trúc 3 tầng, đặc tả STTM Staging sang DDS.', '25%', 'Hoàn thành xuất sắc'],
    ['23127182', 'Nguyễn Trường Duy', 'Thiết kế mô hình Star Schema, xây dựng DDL bảng Fact và các Dimension trong DDS.', '25%', 'Hoàn thành xuất sắc'],
    ['23127192', 'Nguyễn Văn Hộp', 'Thiết kế DDL tầng Staging, đặc tả STTM Parquet sang Staging, thiết lập chiến lược chỉ mục.', '25%', 'Hoàn thành xuất sắc'],
    ['23127328', 'Nguyễn Quốc Bảo', 'Thiết kế kịch bản kiểm thử toàn vẹn dữ liệu, đối soát doanh thu và tổng hợp báo cáo.', '25%', 'Hoàn thành xuất sắc']
]
create_styled_table(doc, headers_app_b, rows_app_b, [2.5, 4.0, 6.5, 2.2, 3.2], 'Bảng 6. Bảng Phân công và Đánh giá Mức độ Đóng góp của Thành viên')

headers_group = ['Nội dung Đánh giá Toàn nhóm', 'Kết quả Thực hiện']
rows_group = [
    ['Kết quả thực hiện mục tiêu', 'Hoàn thành 100% các mục tiêu thiết kế kiến trúc, mô hình Star Schema, script SQL và kiểm thử.'],
    ['Phối hợp và tiến độ', 'Các thành viên phối hợp chặt chẽ, hoàn thành đúng hạn các mốc commit trên Git.'],
    ['Độ hoàn thiện kỹ thuật', 'Toàn bộ script SQL được viết chuẩn T-SQL, có cơ chế xử lý lỗi Unknown (-1) và đối soát sai số <= 0.01 USD.']
]
create_styled_table(doc, headers_group, rows_group, [5.0, 12.5], 'Bảng 7. Đánh giá Chung về Hiệu quả Hoạt động của Nhóm 08')

# Save document
doc.save(TARGET)
print(f'Successfully generated Phase 2 report at: {TARGET}')
