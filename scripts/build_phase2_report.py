"""Build the Phase 2 submission report:
docs/reports/phase-02-dds-design/Nhom08_22127107_23127182_23127192_22127328.docx

Strict typography & formatting rules:
- 100% black text (#000000) on white background (#FFFFFF) throughout document.
- All content tables: pure white background (#FFFFFF), black text (#000000),
  crisp black borders (#000000), fixed column widths summing to 15.90 cm
  (exact fit inside A4 printable width 15.926 cm with 2.54 cm margins).
- 100% Times New Roman across all runs, styles, tables, captions, TOC, footer.
- Clean line breaking & pagination: widow/orphan control, keep_with_next on all
  headings and captions, cantSplit on all table rows, clean wrapping of code/paths.
- Preserves official HCMUS cover page (fixing 'Hệ thông' -> 'Hệ thống').
- Team assignment & individual + whole-team evaluation right after cover page.
"""
from __future__ import annotations
import re
from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "docs/reports/phase-01-profiling/report.docx"
OUT_DIR = ROOT / "docs/reports/phase-02-dds-design"
FIG_DIR = OUT_DIR / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)
TARGET = OUT_DIR / "Nhom08_22127107_23127182_23127192_22127328.docx"

BLACK = RGBColor(0, 0, 0)
PRINT_WIDTH_CM = 15.90


def set_run_font(run, size: float = 13, bold: bool | None = None, italic: bool | None = None):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.font.color.rgb = BLACK
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
        rFonts.set(qn(f"w:{attr}"), "Times New Roman")


def get_base_normal_style(doc: Document) -> str:
    names = {s.name for s in doc.styles}
    return "Normal" if "Normal" in names else "normal"


def configure_styles(doc: Document):
    base_normal = get_base_normal_style(doc)
    style_specs = [
        (base_normal, 13, False, False, 0, 6, 1.3),
        ("Heading 1", 15, True, False, 14, 6, 1.2),
        ("Heading 2", 13.5, True, False, 10, 4, 1.2),
        ("Heading 3", 13, True, True, 6, 3, 1.2),
    ]
    available = {s.name: s for s in doc.styles}
    for name, size, bold, italic, sb, sa, ls in style_specs:
        st = available.get(name)
        if st is None:
            continue
        st.font.name = "Times New Roman"
        st.font.size = Pt(size)
        st.font.bold = bold
        st.font.italic = italic
        st.font.color.rgb = BLACK
        rPr = st._element.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = OxmlElement("w:rFonts")
            rPr.insert(0, rFonts)
        for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
            rFonts.set(qn(f"w:{attr}"), "Times New Roman")
        pf = st.paragraph_format
        pf.space_before = Pt(sb)
        pf.space_after = Pt(sa)
        pf.line_spacing = ls
        pf.widow_control = True
        if name.startswith("Heading"):
            pf.keep_with_next = True
            pf.alignment = WD_ALIGN_PARAGRAPH.LEFT

    # Enable automatic field update (TOC + PAGE) when opened in Word
    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        uf = OxmlElement("w:updateFields")
        uf.set(qn("w:val"), "true")
        settings.append(uf)


def add_field(paragraph, instr_text: str, placeholder_text: str = "", size: float = 11.5):
    run_begin = paragraph.add_run()
    set_run_font(run_begin, size=size)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    run_begin._r.append(fld_begin)

    run_instr = paragraph.add_run()
    set_run_font(run_instr, size=size)
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instr_text} "
    run_instr._r.append(instr)

    run_sep = paragraph.add_run()
    set_run_font(run_sep, size=size)
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    run_sep._r.append(fld_sep)

    if placeholder_text:
        r_ph = paragraph.add_run(placeholder_text)
        set_run_font(r_ph, size=size, italic=True)

    run_end = paragraph.add_run()
    set_run_font(run_end, size=size)
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run_end._r.append(fld_end)


def clean_single_spaces(text: str) -> str:
    """Normalize horizontal whitespace inside each line to strictly 1 single space."""
    lines = []
    for ln in str(text).split("\n"):
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        lines.append(ln)
    return "\n".join(lines)


def add_page_number_footer(doc: Document):
    sec = doc.sections[0]
    sec.different_first_page_header_footer = True
    footer = sec.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    r1 = p.add_run("Nhóm 08 – CSC12107 – Báo cáo Giai đoạn 2 | Trang ")
    set_run_font(r1, size=11, italic=False)
    add_field(p, "PAGE", "", size=11)
    r2 = p.add_run(" / ")
    set_run_font(r2, size=11, italic=False)
    add_field(p, "NUMPAGES", "", size=11)


def style_para(p, before=0, after=6, line_spacing=1.3, align=WD_ALIGN_PARAGRAPH.LEFT):
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line_spacing
    pf.alignment = align
    pf.widow_control = True


def add_h(doc: Document, text: str, level: int = 1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.widow_control = True
    r = p.add_run(clean_single_spaces(text))
    if level == 1:
        set_run_font(r, size=15, bold=True, italic=False)
    elif level == 2:
        set_run_font(r, size=13.5, bold=True, italic=False)
    else:
        set_run_font(r, size=13, bold=True, italic=True)
    return p


def add_body(doc: Document, text: str, bold_prefix: str = "", italic: bool = False):
    base_normal = get_base_normal_style(doc)
    p = doc.add_paragraph(style=base_normal)
    # LEFT alignment guarantees strictly 1 normal space between words (never stretched by justify)
    style_para(p, before=0, after=6, line_spacing=1.3, align=WD_ALIGN_PARAGRAPH.LEFT)
    if bold_prefix:
        rp = p.add_run(clean_single_spaces(bold_prefix) + " ")
        set_run_font(rp, size=13, bold=True, italic=False)
    r = p.add_run(soft_wrap_tokens(clean_single_spaces(text)))
    set_run_font(r, size=13, bold=False, italic=italic)
    return p


def add_bullet(doc: Document, text: str, bold_prefix: str = ""):
    base_normal = get_base_normal_style(doc)
    p = doc.add_paragraph(style=base_normal)
    style_para(p, before=0, after=4, line_spacing=1.25, align=WD_ALIGN_PARAGRAPH.LEFT)
    p.paragraph_format.left_indent = Cm(0.5)
    p.paragraph_format.first_line_indent = Cm(0)
    if bold_prefix:
        rp = p.add_run(clean_single_spaces(bold_prefix) + " ")
        set_run_font(rp, size=13, bold=True)
    r = p.add_run(soft_wrap_tokens(clean_single_spaces(text)))
    set_run_font(r, size=13, bold=False)
    return p


def set_cell_border_black(cell):
    tcPr = cell._tc.get_or_add_tcPr()
    old = tcPr.find(qn("w:tcBorders"))
    if old is not None:
        tcPr.remove(old)
    tcBorders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        tcBorders.append(el)
    tcPr.append(tcBorders)


def set_cell_white_bg(cell):
    tcPr = cell._tc.get_or_add_tcPr()
    old = tcPr.find(qn("w:shd"))
    if old is not None:
        tcPr.remove(old)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="FFFFFF"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110):
    tcPr = cell._tc.get_or_add_tcPr()
    old = tcPr.find(qn("w:tcMar"))
    if old is not None:
        tcPr.remove(old)
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_fixed_layout(tbl, col_widths_cm: list[float]):
    tblPr = tbl._tbl.tblPr
    # Remove old tblW / tblLayout if present
    for tag in ("w:tblW", "w:tblLayout"):
        el = tblPr.find(qn(tag))
        if el is not None:
            tblPr.remove(el)
    total_dxa = int(round(sum(col_widths_cm) * 566.929))
    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(total_dxa))
    tblW.set(qn("w:type"), "dxa")
    tblPr.append(tblW)

    tblLayout = OxmlElement("w:tblLayout")
    tblLayout.set(qn("w:type"), "fixed")
    tblPr.append(tblLayout)

    # Set explicit tblGrid
    old_grid = tbl._tbl.find(qn("w:tblGrid"))
    if old_grid is not None:
        tbl._tbl.remove(old_grid)
    tblGrid = OxmlElement("w:tblGrid")
    for w in col_widths_cm:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(int(round(w * 566.929))))
        tblGrid.append(gc)
    tblPr.addnext(tblGrid)


def set_cell_width_dxa(cell, width_cm: float):
    tcPr = cell._tc.get_or_add_tcPr()
    old = tcPr.find(qn("w:tcW"))
    if old is not None:
        tcPr.remove(old)
    tcW = OxmlElement("w:tcW")
    tcW.set(qn("w:w"), str(int(round(width_cm * 566.929))))
    tcW.set(qn("w:type"), "dxa")
    tcPr.append(tcW)


def soft_wrap_tokens(text: str) -> str:
    """Insert zero-width spaces after / and _ in long tokens so Word wraps cleanly
    at natural separators instead of overflowing narrow columns or splitting mid-word.
    """
    out_lines = []
    for line in str(text).split("\n"):
        words = line.split(" ")
        fixed = []
        for w in words:
            if len(w) > 18 and ("/" in w or "_" in w):
                w = w.replace("/", "/\u200b").replace("_", "_\u200b")
            fixed.append(w)
        out_lines.append(" ".join(fixed))
    return "\n".join(out_lines)


TABLE_CAPTIONS: list[str] = []
FIGURE_CAPTIONS: list[str] = []


def add_table(
    doc: Document,
    headers: list[str],
    rows_data: list[list[str]],
    col_widths: list[float],
    caption: str = "",
    font_size: float = 11.5,
    center_cols: set[int] | None = None,
):
    assert abs(sum(col_widths) - PRINT_WIDTH_CM) <= 0.15, (
        f"Table '{caption}' widths sum to {sum(col_widths):.2f} cm (target {PRINT_WIDTH_CM} cm)"
    )
    base_normal = get_base_normal_style(doc)
    if caption:
        TABLE_CAPTIONS.append(caption)
        cp = doc.add_paragraph(style=base_normal)
        style_para(cp, before=8, after=4, line_spacing=1.15, align=WD_ALIGN_PARAGRAPH.LEFT)
        cp.paragraph_format.keep_with_next = True
        cr = cp.add_run(caption)
        set_run_font(cr, size=12, bold=True, italic=False)

    tbl = doc.add_table(rows=len(rows_data) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_fixed_layout(tbl, col_widths)

    # Repeat header row across page breaks & prevent splitting
    hdr_trPr = tbl.rows[0]._tr.get_or_add_trPr()
    hdr_trPr.append(OxmlElement("w:tblHeader"))
    hdr_trPr.append(OxmlElement("w:cantSplit"))

    for c_idx, head in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_white_bg(cell)
        set_cell_border_black(cell)
        set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
        set_cell_width_dxa(cell, col_widths[c_idx])
        p = cell.paragraphs[0]
        style_para(p, before=0, after=0, line_spacing=1.12, align=WD_ALIGN_PARAGRAPH.CENTER)
        r = p.add_run(head)
        set_run_font(r, size=font_size, bold=True, italic=False)

    center_cols = center_cols or set()
    for r_idx, row in enumerate(rows_data):
        trPr = tbl.rows[r_idx + 1]._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_white_bg(cell)
            set_cell_border_black(cell)
            set_cell_margins(cell, top=70, bottom=70, left=100, right=100)
            set_cell_width_dxa(cell, col_widths[c_idx])
            p = cell.paragraphs[0]
            txt = soft_wrap_tokens(clean_single_spaces(str(val)))
            align = WD_ALIGN_PARAGRAPH.CENTER if c_idx in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            style_para(p, before=0, after=0, line_spacing=1.15, align=align)
            r = p.add_run(txt)
            set_run_font(r, size=font_size, bold=False, italic=False)

    p_sp = doc.add_paragraph(style=base_normal)
    style_para(p_sp, before=0, after=4, line_spacing=1.0, align=WD_ALIGN_PARAGRAPH.LEFT)
    return tbl


def add_figure(doc: Document, filename: str, caption: str, width_cm: float = 15.5):
    img_path = FIG_DIR / filename
    assert img_path.exists(), f"Missing diagram: {img_path}"
    FIGURE_CAPTIONS.append(caption)
    base_normal = get_base_normal_style(doc)

    p_img = doc.add_paragraph(style=base_normal)
    style_para(p_img, before=6, after=3, line_spacing=1.0, align=WD_ALIGN_PARAGRAPH.CENTER)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Cm(width_cm))

    p_cap = doc.add_paragraph(style=base_normal)
    style_para(p_cap, before=0, after=8, line_spacing=1.15, align=WD_ALIGN_PARAGRAPH.CENTER)
    rc = p_cap.add_run(caption)
    set_run_font(rc, size=12, bold=True, italic=True)


def normalize_cover_page(doc: Document):
    # Ensure cover title is clean, Times New Roman, black text on white background
    for p in doc.paragraphs:
        if "[TA1] MÔ HÌNH HÓA DDS" in p.text:
            p.text = ""
            style_para(p, before=10, after=10, line_spacing=1.25, align=WD_ALIGN_PARAGRAPH.CENTER)
            r1 = p.add_run("BÁO CÁO GIAI ĐOẠN 2\n")
            set_run_font(r1, size=20, bold=True)
            r2 = p.add_run("PHÂN TÍCH YÊU CẦU NGHIỆP VỤ VÀ THIẾT KẾ MÔ HÌNH ĐA CHIỀU (DDS & OLAP)\n")
            set_run_font(r2, size=14.5, bold=True)
            r3 = p.add_run("KHO DỮ LIỆU NYC YELLOW TAXI 2024–2025\n")
            set_run_font(r3, size=14, bold=True)
            r4 = p.add_run("(Nền tảng: DuckDB • dbt • Mage.ai • OLAP Cube • Power BI)")
            set_run_font(r4, size=12, bold=False, italic=True)
        else:
            for r in p.runs:
                if r.text.strip():
                    r.text = re.sub(r"[ \t]+", " ", r.text).strip()
                    sz = r.font.size.pt if r.font.size else 13
                    set_run_font(r, size=sz, bold=r.bold, italic=r.italic)

    # Normalize cover tables: fix typo, collapse multi-spaces to 1 space, white fill + black Times New Roman
    for tb in doc.tables:
        for row in tb.rows:
            for cell in row.cells:
                set_cell_white_bg(cell)
                for para in cell.paragraphs:
                    for run in para.runs:
                        if "Hệ thông" in run.text:
                            run.text = run.text.replace("Hệ thông", "Hệ thống")
                        if run.text.strip():
                            run.text = clean_single_spaces(run.text)
                            sz = run.font.size.pt if run.font.size else 13
                            set_run_font(run, size=sz, bold=run.bold, italic=run.italic)


def build():
    doc = Document(REF)
    configure_styles(doc)
    add_page_number_footer(doc)
    normalize_cover_page(doc)

    doc.add_page_break()

    # ==========================================================================
    # PHẦN ĐẦU BÀI NỘP: THÔNG TIN NHÓM, PHÂN CÔNG & ĐÁNH GIÁ (MỤC 4 ĐỀ BÀI)
    # ==========================================================================
    add_h(doc, "Thông tin Nhóm, Phân công Công việc và Đánh giá Hoàn thành", 1)
    add_body(
        doc,
        "Thực hiện đúng quy định trình bày ở đầu bài nộp của đề cương CSC12107 (Assignment Code: 2026_DATH), "
        "hai bảng dưới đây tổng hợp đầy đủ Mã nhóm (Nhóm 08), MSSV, Họ tên, phân công nhiệm vụ cụ thể và "
        "đánh giá hiệu quả hoàn thành của từng thành viên cũng như toàn nhóm trong Giai đoạn 2."
    )
    add_table(
        doc,
        ["MSSV", "Họ và Tên", "Nhiệm vụ Phân công trong Giai đoạn 2", "Đóng góp", "Đánh giá"],
        [
            ["22127107", "Nguyễn Thế Hiển", "Phân tích 8 mục cơ bản và 5 mục nâng cao; thiết kế kiến trúc 4 tầng DuckDB + dbt + Mage.ai; đặc tả STTM Staging → DDS.", "25%", "Hoàn thành 100%, đúng tiến độ"],
            ["23127182", "Nguyễn Trường Duy", "Thiết kế Star Schema DDS (Fact_Taxi_Trip và 7 Dimensions); chuyển đổi DDL sang DuckDB SQL; thiết kế 3 OLAP Cube và 5 phép toán OLAP.", "25%", "Hoàn thành 100%, đúng tiến độ"],
            ["23127192", "Nguyễn Văn Hộp", "Thiết kế tầng Staging và etl.metadata (lset/cet); đặc tả STTM nguồn gốc → Staging; thiết kế luồng ETL Pipeline Mage.ai và tối ưu DuckDB.", "25%", "Hoàn thành 100%, đúng tiến độ"],
            ["22127328", "Nguyễn Quốc Bảo", "Thiết kế khung kiểm thử toàn vẹn 10 khóa ngoại và đối soát (DuckDB SQL + dbt schema.yml); thiết kế wireframe 4 trang Power BI; chạy kiểm chứng và tổng hợp báo cáo.", "25%", "Hoàn thành 100%, đúng tiến độ"],
            ["Cả nhóm", "Nhóm 08\n(4 thành viên)", "Họp rà soát chéo thiết kế theo yêu cầu đồ án, chạy kiểm chứng thực tế trên DuckDB 2.0.0 và thống nhất bản nộp cuối cùng.", "100%", "Đạt 100% mục tiêu Giai đoạn 2"],
        ],
        [2.1, 3.2, 6.2, 1.6, 2.8],
        "Bảng 1. Phân công nhiệm vụ và đánh giá mức độ hoàn thành từng thành viên Nhóm 08",
        font_size=11.0,
        center_cols={0, 3},
    )
    add_table(
        doc,
        ["Tiêu chí Đánh giá Toàn nhóm", "Kết quả Tự đánh giá"],
        [
            ["Mức độ đáp ứng yêu cầu", "Hoàn thành 100% các hạng mục Design Requirements (DDS, kiến trúc 3 tầng mở rộng OLAP, ETL tự động, khung kiểm thử, wireframe Dashboard) trên nền tảng DuckDB + dbt + Mage.ai + OLAP Cube + Parquet → Power BI."],
            ["Chất lượng kỹ thuật", "14 DDL, 3 OLAP Cube + 4 bảng tổng hợp, 9 truy vấn OLAP/BR-02, 16 test toàn vẹn và 8 đối soát chạy thật trên DuckDB 2.0.0 đạt PASS 100% (chênh lệch = 0,0)."],
            ["Phối hợp và tiến độ", "Các thành viên phối hợp nhịp nhàng, rà soát chéo kỹ lưỡng, quản lý mã nguồn qua Git/GitHub và hoàn thành đúng tiến độ."],
        ],
        [4.6, 11.3],
        "Bảng 2. Đánh giá tổng thể hiệu quả làm việc của toàn Nhóm 08",
        font_size=11.0,
    )

    doc.add_page_break()

    # ==========================================================================
    # MỤC LỤC, DANH MỤC BẢNG, DANH MỤC HÌNH
    # ==========================================================================
    base_normal = get_base_normal_style(doc)
    p_toc_t = doc.add_paragraph(style=base_normal)
    style_para(p_toc_t, before=0, after=8, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.CENTER)
    r_tt = p_toc_t.add_run("MỤC LỤC")
    set_run_font(r_tt, size=15, bold=True)

    p_toc = doc.add_paragraph(style=base_normal)
    style_para(p_toc, before=0, after=10, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.LEFT)
    add_field(
        p_toc,
        'TOC \\o "1-3" \\h \\z \\u',
        "(Mở trong Microsoft Word, chọn Yes khi được hỏi cập nhật trường hoặc nhấn Ctrl+A rồi F9 để cập nhật số trang tự động)",
        size=12,
    )

    p_lot_t = doc.add_paragraph(style=base_normal)
    style_para(p_lot_t, before=12, after=6, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.CENTER)
    r_lt = p_lot_t.add_run("DANH MỤC BẢNG")
    set_run_font(r_lt, size=14, bold=True)
    p_lot_slot = doc.add_paragraph(style=base_normal)
    style_para(p_lot_slot, before=0, after=10, line_spacing=1.25, align=WD_ALIGN_PARAGRAPH.LEFT)

    p_lof_t = doc.add_paragraph(style=base_normal)
    style_para(p_lof_t, before=10, after=6, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.CENTER)
    r_lf = p_lof_t.add_run("DANH MỤC HÌNH")
    set_run_font(r_lf, size=14, bold=True)
    p_lof_slot = doc.add_paragraph(style=base_normal)
    style_para(p_lof_slot, before=0, after=8, line_spacing=1.25, align=WD_ALIGN_PARAGRAPH.LEFT)

    doc.add_page_break()

    # ==========================================================================
    # TÓM TẮT
    # ==========================================================================
    add_h(doc, "Tóm tắt Giai đoạn 2", 1)
    add_body(
        doc,
        "Tiếp nối kết quả Giai đoạn 1 khảo sát toàn bộ 89.892.322 bản ghi của 24 tệp Yellow Taxi Parquet (2024–2025), "
        "265 vùng lookup và 263 polygon Shapefile, Giai đoạn 2 của Nhóm 08 hoàn thiện bản thiết kế kỹ thuật "
        "cho hệ thống Kho dữ liệu và Trí tuệ kinh doanh theo kiến trúc DuckDB + dbt + Mage.ai + OLAP Cube + Export Parquet → Power BI:"
    )
    add_bullet(doc, "Đặc tả trọn vẹn 8 mục Yêu cầu Cơ bản (80%) và 5 Yêu cầu Phân tích Nâng cao (15%), ánh xạ rõ Grain, KPI, phân cấp chiều và điều kiện lọc chất lượng dữ liệu.", "1. Phân tích yêu cầu nghiệp vụ: ")
    add_bullet(doc, "Thiết kế 4 schema trên DuckDB (etl, stage, dds, olap), đọc trực tiếp 30 tệp nguồn gốc từ thư mục data/, quản lý watermark (etl.metadata: lset, cet) và cách ly 3.874 dòng vi phạm cứng.", "2. Kiến trúc tổng thể và tầng Staging: ")
    add_bullet(doc, "Thiết kế Star Schema gồm 1 bảng Fact giao dịch (dds.Fact_Taxi_Trip với khóa chính xác định SHA-256 và 10 khóa ngoại NOT NULL) liên kết 7 Conformed Dimensions (sentinel Unknown = -1, Dim_Date kéo dài đến 31/01/2026).", "3. Mô hình đa chiều DDS: ")
    add_bullet(doc, "Thiết kế 3 bảng OLAP Cube chuyên đề (ROLLUP, CUBE, GROUPING SETS, lưu đủ mẫu số hợp lệ cho phép tính trung bình) và 4 bảng tổng hợp chuyên dụng (gồm doanh thu theo Giờ/Ngày × Khu vực × Vendor, tuyến Top N và bản đồ GIS), sẵn sàng thực thi đủ 5 phép toán OLAP.", "4. Tầng OLAP Cube: ")
    add_bullet(doc, "Thiết kế DAG tự động hóa trên Mage.ai + dbt (chống tràn RAM cho ~90 triệu dòng), khung kiểm thử 16 tiêu chí toàn vẹn cùng 8 tiêu chí đối soát (đã kiểm chứng PASS 100% trên DuckDB 2.0.0) và wireframe 4 trang Dashboard Power BI.", "5. ETL Pipeline, Kiểm thử và Dashboard: ")

    # ==========================================================================
    # CHƯƠNG 1: GIỚI THIỆU & PHƯƠNG PHÁP LUẬN
    # ==========================================================================
    add_h(doc, "1. Giới thiệu và Định hướng Thiết kế", 1)
    add_h(doc, "1.1. Mục tiêu và Phạm vi Giai đoạn 2", 2)
    add_body(
        doc,
        "Giai đoạn 2 chuyển hóa các phát hiện về chất lượng dữ liệu từ Giai đoạn 1 "
        "thành đặc tả kiến trúc, mô hình đa chiều DDS, tầng OLAP Cube, luồng ETL tự động, khung kiểm thử và thiết kế "
        "giao diện Dashboard. Phạm vi bao trùm 24 tháng dữ liệu năm 2024–2025: 89.892.322 bản ghi gốc được phân tách "
        "thành 89.888.448 bản ghi hợp lệ nạp vào DDS (99,9957%) và 3.874 bản ghi cách ly tại Staging (0,0043%)."
    )
    add_h(doc, "1.2. Quy trình Thiết kế Kimball và Nền tảng Công nghệ", 2)
    add_body(
        doc,
        "Nhóm áp dụng quy trình thiết kế 4 bước của Ralph Kimball (Chọn quy trình nghiệp vụ → Xác định Grain → Xác định Dimensions → "
        "Xác định Facts/Measures), kết hợp với bộ công nghệ triển khai kho dữ liệu gồm:"
    )
    add_bullet(doc, "Hệ quản trị CSDL phân tích nhúng lưu trữ dạng cột (In-process Columnar OLAP), đọc trực tiếp tệp Parquet, CSV và Shapefile (extension spatial), thực thi vector hóa (SIMD) và hỗ trợ tràn đĩa an toàn (SET memory_limit, SET temp_directory) mà không cần cài đặt máy chủ cơ sở dữ liệu nặng.", "DuckDB: ")
    add_bullet(doc, "Khung chuyển đổi dữ liệu theo tư duy mô hình hóa phần mềm (SQL + Jinja), quản lý đồ thị phụ thuộc DAG, hỗ trợ chiến lược Table / Incremental (SCD Type 1) / Snapshot (SCD Type 2) và tự động hóa kiểm thử chất lượng dữ liệu (unique, not_null, accepted_values, relationships).", "dbt (dbt-core và dbt-duckdb): ")
    add_bullet(doc, "Công cụ điều phối luồng dữ liệu dạng khối trực quan (Custom, Data Loader, dbt blocks, Data Exporter), hỗ trợ lập lịch CRON / Trigger và đóng gói Docker Compose đồng nhất cho toàn nhóm.", "Mage.ai: ")
    add_bullet(doc, "Khối Data Exporter cuối pipeline chạy lệnh COPY (...) TO '.../*.parquet' (FORMAT PARQUET, COMPRESSION ZSTD) để Power BI Desktop nạp trực tiếp (Get Data → Parquet), tránh xung đột Single-Writer Lock của DuckDB.", "Export Parquet → Power BI: ")

    # ==========================================================================
    # CHƯƠNG 2: PHÂN TÍCH YÊU CẦU NGHIỆP VỤ
    # ==========================================================================
    add_h(doc, "2. Phân tích Yêu cầu Nghiệp vụ và Định nghĩa KPI", 1)
    add_h(doc, "2.1. Yêu cầu Cơ bản (Basic Requirements – 80%)", 2)
    add_bullet(doc, "Thống kê số chuyến (Trip_Count) và tổng số hành khách ghi nhận (SUM(passenger_count) FILTER (WHERE passenger_count >= 0)) theo phân cấp Ngày → Tháng → Năm. Luôn hiển thị kèm tỷ lệ thiếu hành khách (15.703.126 dòng NULL gắn với payment_type = 0 – Flex Fare, không tự điền 1).", "BR-01 (Cơ bản 1): ")
    add_bullet(doc, "Phân tích doanh thu theo Borough/Zone (Manhattan, Brooklyn, Queens, Bronx, Staten Island, kèm EWR/Unknown/N/A để đối soát) và 4 Vendor thực tế (1: CMT, 2: Curb Mobility/VTS, 6: Myle, 7: Helix) theo giờ, ngày, tháng, năm. Phân tách rõ Net Revenue (SUM(total_amount_usd), giữ số âm hoàn/hủy) và Gross Revenue (> 0).", "BR-02 (Cơ bản 2): ")
    add_bullet(doc, "Thống kê số chuyến và tỷ trọng theo hình thức thanh toán (mã 0–6 theo chuẩn TLC 18/03/2025, giữ riêng mã 0 = Flex Fare) tại từng Borough/Zone theo tháng.", "BR-03 (Cơ bản 3): ")
    add_bullet(doc, "Thống kê lượt đón (Pickup) và lượt trả (Dropoff) độc lập theo khung giờ (5 mức TimeOfDay), thứ trong tuần (DayOfWeekISO, Weekday/Weekend) và tháng trong năm.", "BR-04 (Cơ bản 4): ")
    add_bullet(doc, "Thống kê số chuyến theo nhóm hành khách (Solo, 2–4, 5–6, 0 khách, Missing, Ngoài chuẩn) trên từng biểu giá cước (RateCode 1–6, 99) và 6 mức cự ly di chuyển (trip_distance_bucket).", "BR-05 (Cơ bản 5): ")
    add_bullet(doc, "Xây dựng Dashboard hiệu suất theo Borough/Zone: Tổng doanh thu, sản lượng chuyến và bảng xếp hạng Top N tuyến đường có hướng phổ biến nhất (PickupZone → DropoffZone, dùng DENSE_RANK()).", "BR-06 (Cơ bản 6, 7, 8): ")

    add_h(doc, "2.2. Yêu cầu Phân tích Nâng cao (Advanced Requirements – 15%)", 2)
    add_bullet(doc, "So sánh Tỷ lệ Tip trung bình (% Tip = 100 × tip/fare, bắt buộc lọc is_tip_eligible: chỉ thẻ tín dụng payment_type = 1, fare > 0, tip >= 0) và Tốc độ trung bình (mph, bắt buộc lọc is_speed_eligible: distance > 0, duration > 0, speed <= 80 mph) theo từng RateCode, hiển thị kèm số chuyến mẫu số.", "AR-01 (Nâng cao 1): ")
    add_bullet(doc, "So sánh doanh thu Tháng 5 với Tháng 6 trong cùng năm và giải thích nguyên nhân gốc rễ bằng mô hình phân rã ΔR = Hiệu ứng sản lượng + Hiệu ứng giá/chuyến + Hiệu ứng tương tác, đối chiếu số ngày lịch (31 vs 30 ngày) và số ngày cuối tuần.", "AR-02 (Nâng cao 2): ")
    add_bullet(doc, "Phân tích động lực tăng doanh thu/chuyến khi số chuyến ít đổi: phân rã bình quân từng thành phần tiền (fare, tip, tolls, extra, congestion_surcharge, airport_fee và đặc biệt là phí cbd_congestion_fee mới xuất hiện từ năm 2025).", "AR-03 (Nâng cao 3): ")
    add_bullet(doc, "So sánh doanh thu và số chuyến cùng kỳ theo tháng liền trước (MoM) và năm trước (YoY); các kỳ ngoài phạm vi dữ liệu (tháng 01/2024 cho MoM, năm 2024 cho YoY) trả về NULL và hiển thị rõ \"Chưa có dữ liệu\".", "AR-04 (Nâng cao 4): ")
    add_bullet(doc, "Trực quan hóa chuyên sâu: (5a) Bản đồ không gian GIS 263 polygon hiển thị khối lượng đón và trả (kèm thẻ riêng cho mã 264/265 thiếu polygon); (5b) Ma trận Doanh thu Borough × 12 Tháng và đồ thị xu hướng 24 giờ tách Ngày thường với Cuối tuần.", "AR-05 (Nâng cao 5a, 5b): ")

    add_table(
        doc,
        ["Mã YC", "Nội dung Nghiệp vụ", "Bảng DDS / OLAP", "Chiều chính", "Độ đo Cốt lõi"],
        [
            ["BR-01", "Chuyến và Khách theo Ngày → Tháng → Năm", "Fact_Taxi_Trip\ncube_pickup_dropoff_time", "Dim_Date", "Trip_Count,\nTotal_Passengers,\nMissing_Rate"],
            ["BR-02", "Doanh thu theo Vùng, Vendor, Thời gian", "Fact_Taxi_Trip\ncube_trip_revenue\nagg_revenue_hourly/daily", "Dim_Location, Dim_Vendor,\nDim_Date, Dim_Time", "Total_Revenue,\nGross_Revenue,\nAvg_RPT"],
            ["BR-03", "Chuyến theo Thanh toán, Vùng, Tháng", "Fact_Taxi_Trip\ncube_trip_revenue", "Dim_PaymentType,\nDim_Location, Dim_Date", "Trip_Count,\nPayment_Share%"],
            ["BR-04", "Lượt Đón và Trả theo Khung giờ/Thứ/Tháng", "Fact_Taxi_Trip\ncube_pickup_dropoff_time", "Dim_Time, Dim_Date\n(Pickup và Dropoff)", "Pickup_Count,\nDropoff_Count"],
            ["BR-05", "Nhóm khách theo Loại cước và Cự ly", "Fact_Taxi_Trip\ncube_passenger_rate", "Dim_PassengerGroup,\nDim_RateCode, Bucket", "Trip_Count,\nAvg_Trip_Distance"],
            ["BR-06", "Hiệu suất Vùng, Top N tuyến, Tổng DT", "Fact_Taxi_Trip\nagg_routes_monthly", "Dim_Location (PU & DO),\nDim_Date", "Route_Trip_Count,\nDENSE_RANK,\nTotal_Revenue"],
            ["AR-01", "% Tip và Tốc độ TB theo Loại cước", "Fact_Taxi_Trip\ncube_passenger_rate", "Dim_RateCode,\nDim_PaymentType", "Avg_Tip_Pct,\nAvg_Speed_MPH,\nEligible_Trips"],
            ["AR-02", "So sánh và Giải thích Doanh thu T5 vs T6", "Fact_Taxi_Trip\ncube_trip_revenue", "Dim_Date, Dim_Location,\nDim_Vendor", "Delta_Rev,\nVolume_Effect,\nPrice_Effect"],
            ["AR-03", "Động lực tăng Doanh thu/Chuyến", "Fact_Taxi_Trip\ncube_trip_revenue", "Dim_Date, Dim_RateCode,\nSurcharges", "Thành phần tiền/chuyến,\nCBD_Fee_Impact"],
            ["AR-04", "So sánh cùng kỳ MoM và YoY", "Fact_Taxi_Trip\ncube_trip_revenue", "Dim_Date\n(Year → Month)", "MoM_Growth%,\nYoY_Growth%"],
            ["AR-05", "Bản đồ GIS, Ma trận Quận×Tháng, 24 Giờ", "cube_trip_revenue\nagg_zone_spatial", "Dim_Location (GeoJSON),\nDim_Date, Dim_Time", "Pickup/Dropoff Density,\nHourly Trend"],
        ],
        [1.5, 3.8, 3.6, 3.6, 3.4],
        "Bảng 3. Ma trận ánh xạ Yêu cầu Nghiệp vụ sang DDS, OLAP Cube và Độ đo",
        font_size=10.5,
        center_cols={0},
    )

    # ==========================================================================
    # CHƯƠNG 3: KIẾN TRÚC TỔNG THỂ
    # ==========================================================================
    add_h(doc, "3. Kiến trúc Kho Dữ liệu 3 Tầng Mở rộng OLAP", 1)
    add_body(
        doc,
        "Kiến trúc tổng thể gồm 4 tầng logic trong một tệp kho duy nhất (data/duckdb/warehouse.duckdb) kết hợp tầng "
        "điều phối Mage.ai, tầng biến đổi dbt và cầu nối xuất Parquet sang Power BI Desktop. Hệ thống đọc trực tiếp "
        "30 tệp nguồn gốc trong thư mục data/ mà không cần bước tiền xử lý thủ công bên ngoài."
    )
    add_figure(doc, "01_architecture_duckdb_dbt_mage.png", "Hình 1. Kiến trúc tổng thể Kho dữ liệu NYC Yellow Taxi (DuckDB + dbt + Mage.ai + OLAP + Power BI)", 15.5)

    add_table(
        doc,
        ["Schema / Tầng", "Bảng / Thành phần chính", "Công cụ tạo và cập nhật", "Vai trò kỹ thuật"],
        [
            ["Tier 1:\nSource", "24 Parquet (89,89M dòng),\nCSV Lookup (265),\nShapefile (263)", "Tệp gốc cục bộ (data/),\nkiểm chứng SHA-256", "Nguồn dữ liệu bất biến (Immutable Raw Sources)."],
            ["Control:\netl", "etl.metadata (lset, cet),\netl.batch_run", "Mage.ai Custom\nvà Data Loader", "Quản lý watermark nạp incremental và nhật ký kiểm toán từng tệp."],
            ["Tier 2:\nstage", "stage.yellow_tripdata,\nstage.quarantine_tripdata,\nstage.taxi_zone_lookup,\nstage.taxi_zone_boundary", "Mage.ai + DuckDB SQL\n(read_parquet, ST_Read)", "Hợp nhất lệch schema 19/20 cột, tách 3.874 dòng cách ly cứng, chuyển GeoJSON EPSG:4326."],
            ["Tier 3:\ndds", "dds.Fact_Taxi_Trip và\n7 Conformed Dimensions", "dbt-duckdb\n(table / incremental / snapshot)", "Mô hình Star Schema chuẩn Kimball, khóa SHA-256, 10 khóa ngoại NOT NULL."],
            ["Tier 4:\nolap", "3 OLAP Cube chuyên đề và\n4 bảng tổng hợp chuyên dụng", "dbt-duckdb\n(ROLLUP / CUBE / GROUPING SETS)", "Tổng hợp sẵn đa chiều, phục vụ 5 phép toán OLAP và truy vấn tốc độ cao."],
            ["BI Export", "data/exports/parquet/*.parquet\n+ taxi_zones_wgs84.geojson", "Mage.ai Data Exporter\n(COPY TO PARQUET ZSTD)", "Cầu nối siêu nhẹ cho Power BI Desktop, tránh xung đột lock DuckDB."],
        ],
        [2.2, 4.7, 3.8, 5.2],
        "Bảng 4. Phân tầng kiến trúc và trách nhiệm từng công cụ trong hệ thống",
        font_size=11.0,
    )

    # ==========================================================================
    # CHƯƠNG 4: THIẾT KẾ MÔ HÌNH ĐA CHIỀU DDS & OLAP CUBE
    # ==========================================================================
    add_h(doc, "4. Thiết kế Mô hình Đa chiều DDS (Star Schema) và Tầng OLAP Cube", 1)
    add_h(doc, "4.1. Sơ đồ Hình sao (Star Schema) và Grain", 2)
    add_body(
        doc,
        "Bảng sự kiện trung tâm dds.Fact_Taxi_Trip có mức độ hạt (Grain) là một cuốc xe Yellow Taxi hoàn tất sau khi "
        "cách ly 3 quy tắc cứng và loại trùng hoàn toàn (89.888.448 dòng). Bảy bảng Dimension chuẩn hóa liên kết với Fact "
        "qua 10 khóa ngoại NOT NULL, trong đó Dim_Date, Dim_Time và Dim_Location đóng vai trò Role-Playing (tách biệt "
        "vai trò Đón khách và Trả khách)."
    )
    add_figure(doc, "02_dds_star_schema.png", "Hình 2. Sơ đồ mô hình hình sao Star Schema tầng DDS (DuckDB / dbt)", 15.5)

    add_h(doc, "4.2. Đặc tả Bảng Fact Trung tâm và 7 Bảng Dimension", 2)
    add_body(
        doc,
        "Thiết kế bảng Fact và các bảng Dimension trên DuckDB xử lý triệt để 3 rủi ro thực tế phát hiện ở Giai đoạn 1: "
        "(1) Khóa chính TripKey dùng hàm băm SHA-256 xác định giúp bảo đảm tính nhất quán (idempotent) khi nạp lại; "
        "(2) Kiểu số dùng BIGINT và DOUBLE giúp tránh lỗi tràn số (Arithmetic Overflow) khi gặp quãng đường ngoại lệ ~398.608 mile "
        "hoặc tốc độ bất thường; "
        "(3) Dim_Date sinh từ 2024-01-01 đến 2026-01-31 (763 dòng gồm bản ghi Unknown -1) để 774 chuyến đón cuối năm 2025 trả khách "
        "đầu tháng 01/2026 không bị rơi vào khóa Unknown."
    )
    add_table(
        doc,
        ["Bảng DDS", "Khóa Chính / Tự nhiên", "Số dòng", "Thuộc tính, Phân cấp và Chiến lược dbt"],
        [
            ["dds.Fact_Taxi_Trip", "PK: TripKey VARCHAR(64)\n10 FK INTEGER NOT NULL", "89.888.448", "12 Base Measures (BIGINT/DOUBLE), trip_distance_bucket, 3 Derived Measures, 4 cờ nghiệp vụ, Lineage. Sắp xếp theo (PickupDateKey, PickupLocationKey)."],
            ["dds.Dim_Date", "PK: DateKey (YYYYMMDD, -1)\nAK: FullDate", "763", "2024-01-01 → 2026-01-31 (bảo toàn 774 chuyến trả đầu 01/2026). Phân cấp: Year → Quarter → Month → FullDate; DayOfWeekISO, IsWeekend, IsHoliday (đủ lễ cố định và động Mỹ gồm Memorial Day)."],
            ["dds.Dim_Time", "PK: TimeKey (HHMM, -1)", "1.441", "1.440 phút (00:00–23:59) + Unknown (-1 có Hour = -1 để không trộn vào 00h). TimeOfDay (5 khung giờ) → Hour → Minute; IsRushHour."],
            ["dds.Dim_Location", "PK: LocationKey (-1, 1..265)\nAK: LocationID", "266", "Borough → Zone; ServiceZone; HasPolygonGeometry = (GeometryGeoJSON IS NOT NULL) (263 TRUE, 3 FALSE); GeometryGeoJSON EPSG:4326."],
            ["dds.Dim_Vendor", "PK: VendorKey (-1, 1..4)\nAK: VendorID (1, 2, 6, 7)", "5", "Chuẩn TLC 18/03/2025: CMT (1), Curb Mobility/VTS (2), Myle (6), Helix (7) (SCD1)."],
            ["dds.Dim_PaymentType", "PK: PaymentTypeKey (-1, 1..7)\nAK: PaymentTypeID (0..6)", "8", "0: Flex Fare, 1: Credit card, 2: Cash, 3: No charge, 4: Dispute, 5: Unknown, 6: Voided; IsDigitalPayment (SCD1)."],
            ["dds.Dim_RateCode", "PK: RateCodeKey (-1, 1..7)\nAK: RateCodeID (1..6, 99)", "8", "1: Standard, 2: JFK Flat, 3: Newark, 4: Nassau/Westchester, 5: Negotiated, 6: Group ride, 99: Null/Unknown; IsFlatRate (SCD1)."],
            ["dds.Dim_PassengerGroup", "PK: PassengerGroupKey (-1..6)\nAK: GroupCode", "7", "solo (1), group_2_4 (2–4), group_5_plus (5–6), zero_or_unspecified (0), missing (NULL), out_of_range (<0 hoặc >6) (dbt table)."],
        ],
        [3.3, 3.8, 2.0, 6.8],
        "Bảng 5. Tổng hợp cấu trúc 1 bảng Fact và 7 bảng Dimension trong schema dds",
        font_size=10.8,
        center_cols={2},
    )

    add_h(doc, "4.3. Thiết kế Tầng OLAP Cube và 5 Phép toán OLAP", 2)
    add_body(
        doc,
        "Nhóm xây dựng schema olap trên DuckDB bằng dbt SQL OLAP (ROLLUP, CUBE, "
        "GROUPING SETS, GROUPING(), GROUPING_ID()). Để tránh bùng nổ tổ hợp trên gần 90 triệu dòng, hệ thống tách "
        "thành 3 bảng OLAP Cube chuyên đề cùng 4 bảng tổng hợp chuyên dụng:"
    )
    add_table(
        doc,
        ["Bảng OLAP", "Toán tử GROUP BY (DuckDB)", "Phép toán OLAP và Yêu cầu phục vụ"],
        [
            ["olap.cube_trip_revenue", "ROLLUP(year, quarter, month),\nROLLUP(pickup_borough, (pickup_location_id, pickup_zone)),\nCUBE(vendor_abbr, payment_type_name)", "Giữ pickup_location_id (không gộp Corona 56/57, Governor's Island 103/104/105) và lưu đủ mẫu số non-NULL cho AVG. Phục vụ ROLL-UP, SLICE, DICE, PIVOT, BR-02, BR-03, AR-02–AR-05b."],
            ["olap.cube_pickup_dropoff_time", "event_role,\nROLLUP(year, quarter, month, full_date),\nGROUPING SETS((time_of_day, hour, is_weekend), (time_of_day, day_of_week_iso, day_name), ...)", "Đủ 7 Thứ trong tuần (DayOfWeekISO) và 24 Giờ cho Heatmap Trang 2, BR-01, BR-04, AR-05b. Lọc year IN (2024, 2025) khi báo cáo năm cho Dropoff."],
            ["olap.cube_passenger_rate", "ROLLUP(year, month),\nCUBE(passenger_group_name,\nrate_code_name, trip_distance_bucket)", "Lưu đủ mẫu số (tip_eligible, speed_eligible, distance_valid, total_nonnull) để tính AVG chuẩn không lệch NULL; phục vụ BR-05, AR-01."],
            ["4 bảng tổng hợp Power BI:\nagg_revenue_location_vendor_hourly,\nagg_revenue_daily_borough_vendor,\nagg_routes_monthly, agg_zone_spatial", "GROUP BY chuyên biệt theo Giờ/Ngày × Vùng × Vendor, Tuyến (PU → DO) và LocationID × Tháng", "Trả lời trực tiếp BR-02 theo Giờ/Ngày × Vùng × Vendor, Top N tuyến (DENSE_RANK) và bản đồ GIS 263 polygon (BR-06, AR-05a)."],
        ],
        [4.1, 5.7, 6.1],
        "Bảng 6. Thiết kế các bảng OLAP Cube chuyên đề trong schema olap",
        font_size=10.8,
    )
    add_body(
        doc,
        "Tệp olap/queries/01_olap_operations_demo.sql cài đặt đầy đủ 5 phép toán OLAP kinh điển trên DuckDB: "
        "(1) ROLL-UP từ Tháng lên Quý và Năm; (2) DRILL-DOWN từ Tháng 05/2025 xuống từng Ngày; "
        "(3) SLICE cố định Quận Manhattan; (4) DICE đồng thời 4 chiều (Năm 2025, Manhattan/Queens, CMT/Curb, Credit/Cash); "
        "(5) PIVOT xoay trục Borough × Tháng/Quý bằng cả cú pháp PIVOT ... ON ... USING gốc của DuckDB lẫn CASE WHEN chuẩn SQL."
    )

    # ==========================================================================
    # CHƯƠNG 5: THIẾT KẾ LUỒNG ETL TỰ ĐỘNG, STTM & LÀM SẠCH DỮ LIỆU
    # ==========================================================================
    add_h(doc, "5. Thiết kế Luồng ETL Tự động, STTM và Quy tắc Làm sạch", 1)
    add_h(doc, "5.1. Luồng Tự động hóa Pipeline trên Mage.ai và dbt", 2)
    add_body(
        doc,
        "Pipeline ETL được điều phối theo đồ thị có hướng (DAG) gồm 8 bước trên Mage.ai (hỗ trợ cả môi trường .venv "
        "Python 3.11 và Docker Compose). Điểm tối ưu quan trọng cho tập dữ liệu 89,89 triệu dòng là khối Data Loader gọi "
        "trực tiếp SQL của DuckDB (read_parquet(..., union_by_name=true)) với cấu hình SET memory_limit = '4GB' và "
        "SET temp_directory = './tmp/duckdb_spill', không nạp toàn bộ gần 90 triệu dòng vào Pandas DataFrame để tránh tràn RAM."
    )
    add_figure(doc, "03_etl_pipeline_dag.png", "Hình 3. Sơ đồ DAG tự động hóa ETL Pipeline trên Mage.ai + dbt + DuckDB", 15.5)

    add_h(doc, "5.2. Quy tắc Cách ly 3 Lớp và Bộ lọc Nghiệp vụ KPI", 2)
    add_body(
        doc,
        "Hệ thống áp dụng cơ chế kiểm soát chất lượng 3 lớp: (1) Cách ly vật lý 3.874 dòng vi phạm 3 quy tắc cứng "
        "vào stage.quarantine_tripdata (pickup ngoài 2024–2025: 59 dòng; dropoff < pickup: 3.810 dòng; dòng dư trùng 100%: 5 dòng); "
        "(2) Giữ nguyên số liệu tiền tệ và giá trị NULL gốc kèm cờ cảnh báo quality_flags và source_has_cbd_column trong Fact; "
        "(3) Áp dụng bộ cờ lọc chuẩn hóa (is_tip_eligible, is_speed_eligible, is_valid_for_kpi) thống nhất từ DDS sang OLAP và DAX."
    )
    add_table(
        doc,
        ["Chỉ tiêu (KPI)", "Biểu thức chuẩn DuckDB / dbt / DAX", "Rủi ro được ngăn chặn"],
        [
            ["Số chuyến (Trip_Count)", "COUNT(*)", "Đếm đủ 89.888.448 chuyến hợp lệ, không mất dòng khi JOIN."],
            ["Hành khách ghi nhận", "SUM(passenger_count)\nFILTER (WHERE passenger_count >= 0)", "Tránh tự điền 1 cho 15,7 triệu dòng Flex Fare bị NULL."],
            ["Tổng doanh thu (Net)", "SUM(total_amount_usd)", "Khớp 100% đối soát Staging ↔ DDS (sai số <= 0,01 USD)."],
            ["Tỷ lệ Tip TB (% Tip)", "AVG(100.0 * tip_amount / fare_amount)\nFILTER (WHERE is_tip_eligible)", "Bắt buộc lọc Credit Card (payment = 1); tránh tiền mặt kéo tụt % tip."],
            ["Tốc độ TB (Avg Speed)", "AVG(speed_mph)\nFILTER (WHERE is_speed_eligible)", "Loại duration = 0, distance = 0 và lỗi nhảy GPS > 80 mph."],
            ["Doanh thu TB chuyến hợp lệ", "AVG(total_amount_usd)\nFILTER (WHERE is_valid_for_kpi)", "Tính trên các cuốc phát sinh doanh thu và vận hành hợp lệ."],
        ],
        [3.8, 6.4, 5.7],
        "Bảng 7. Ma trận quy tắc lọc nghiệp vụ chuẩn hóa cho các KPI cốt lõi",
        font_size=11.0,
    )

    # ==========================================================================
    # CHƯƠNG 6: THIẾT KẾ KHUNG KIỂM THỬ & KẾT QUẢ KIỂM CHỨNG THỰC TẾ
    # ==========================================================================
    add_h(doc, "6. Thiết kế Khung Kiểm thử và Kết quả Kiểm chứng trên DuckDB", 1)
    add_body(
        doc,
        "Khung kiểm thử được tổ chức thành 3 lớp tự động hóa, đóng vai trò bước kiểm soát chất lượng (Fail-Fast Gate) ở Bước 6 "
        "của Pipeline trước khi xây dựng tầng OLAP Cube và xuất dữ liệu Parquet sang Power BI:"
    )
    add_bullet(doc, "Khai báo trong tests/data-quality/dbt_schema_tests_spec.yml gồm unique, not_null, accepted_values (có quote: false cho cột số nguyên) và relationships trên toàn bộ 7 bảng Dimension, 10 khóa ngoại của Fact_Taxi_Trip và các bảng OLAP.", "1. dbt Schema Tests (.yml): ")
    add_bullet(doc, "Tệp tests/data-quality/verify_dds_integrity.sql kiểm tra 16 tiêu chí: tính duy nhất và NOT NULL của TripKey (T01), không có dòng mồ côi trên đầy đủ 10 khóa ngoại (T02.1–T02.10), đủ 7 dòng sentinel Unknown -1 gồm Hour = -1 ở Dim_Time (T03), logic 3 cờ KPI (T04.1–T04.3) và tính nhất quán HasPolygonGeometry <=> GeometryGeoJSON IS NOT NULL (T05).", "2. Kiểm thử Toàn vẹn (16 Checks): ")
    add_bullet(doc, "Tệp tests/reconciliation/reconcile_staging_to_dds.sql dùng các CTE tổng hợp độc lập đối soát 8 chỉ tiêu (R01–R08): số dòng và 5 khoản tiền (total_amount, fare, tip, tolls, cbd_congestion_fee) giữa Stage ↔ DDS Fact, cùng số dòng và tổng tiền giữa DDS Fact ↔ OLAP Cube Grand Total (ngưỡng sai số <= 0,01 USD).", "3. Đối soát 3 Tầng (8 Checks): ")

    add_body(
        doc,
        "Nhóm đã xây dựng và thực thi kịch bản tests/data-quality/verify_phase2_duckdb.py trên DuckDB 2.0.0 với dữ liệu "
        "thật trích từ 2024-01.parquet (19 cột), 2025-05.parquet (20 cột), 2025-12.parquet, 265 vùng trong taxi+_zone_lookup.csv "
        "và 263 vùng hình học trong taxi_zones.dbf (60.000 dòng mẫu kết hợp). Kết quả: 7/7 bảng Dimension đúng số dòng thiết kế "
        "(chạy lại Dimension sau khi đã có Fact thành công, 263 TRUE / 3 FALSE ở HasPolygonGeometry), 7/7 bảng tầng olap dựng thành công, "
        "9/9 truy vấn OLAP và BR-02 theo giờ thực thi thành công, 16/16 bài kiểm thử toàn vẹn PASS (0 vi phạm) và 8/8 phép đối soát PASS (chênh lệch = 0,0).",
        bold_prefix="Kết quả chạy kiểm chứng thực tế Giai đoạn 2: ",
    )

    # ==========================================================================
    # CHƯƠNG 7: THIẾT KẾ GIAO DIỆN DASHBOARD POWER BI
    # ==========================================================================
    add_h(doc, "7. Thiết kế Giao diện Dashboard Power BI (Wireframe)", 1)
    add_body(
        doc,
        "Giao diện báo cáo trên Power BI Desktop được thiết kế gồm 4 trang tương tác, kết nối trực tiếp vào bộ tệp "
        ".parquet nén ZSTD trong data/exports/parquet/ cùng tệp hình học taxi_zones_wgs84.geojson (263 polygon chuẩn EPSG:4326). "
        "Mọi trang đều đồng bộ thanh Global Slicers (Năm, Tháng, Borough, Vendor, Payment) và hiển thị minh bạch tỷ lệ "
        "thiếu hành khách cũng như thẻ riêng cho 2 mã vùng thiếu hình học (264 và 265)."
    )
    add_figure(doc, "04_dashboard_wireframe.png", "Hình 4. Thiết kế Wireframe 4 trang Dashboard Power BI cho NYC Yellow Taxi 2024–2025", 15.5)

    # ==========================================================================
    # KẾT LUẬN & TÀI LIỆU THAM KHẢO
    # ==========================================================================
    add_h(doc, "Kết luận và Kế hoạch Giai đoạn 3", 1)
    add_body(
        doc,
        "Giai đoạn 2 của Nhóm 08 đã hoàn thành đầy đủ và đồng bộ từ phân tích yêu cầu nghiệp vụ, kiến trúc kho dữ liệu "
        "4 tầng (etl, stage, dds, olap), mô hình hình sao Star Schema, thiết kế 3 OLAP Cube cùng 4 bảng tổng hợp chuyên dụng, luồng tự động hóa ETL "
        "Mage.ai + dbt, khung kiểm thử tự động đến wireframe 4 trang Power BI. Toàn bộ mã nguồn SQL DDL, OLAP Cube "
        "và bộ kiểm thử đã được xác minh thực thi thành công 100% trên DuckDB 2.0.0."
    )
    add_body(
        doc,
        "Trong Giai đoạn 3, nhóm sẽ kích hoạt trực tiếp pipeline Mage.ai và dự án dbt-duckdb từ bản thiết kế này để nạp "
        "toàn bộ 89.892.322 bản ghi 2024–2025, chạy kiểm chứng toàn tập, xuất bộ tệp Parquet/GeoJSON và hoàn thiện "
        "Dashboard tương tác cùng báo cáo phân tích chuyên sâu trên Power BI Desktop."
    )

    add_h(doc, "Tài liệu Tham khảo", 1)
    add_body(doc, "[1] Khoa Công nghệ Thông tin, Trường ĐH Khoa học Tự nhiên, ĐHQG-HCM. Đề cương Đồ án Thực hành CSC12107 – Information Systems for Business Intelligence (2026_DATH).")
    add_body(doc, "[2] Khoa Công nghệ Thông tin, Trường ĐH Khoa học Tự nhiên, ĐHQG-HCM. Tài liệu hướng dẫn thực hành môn CSC12107: Cài đặt và vận hành DuckDB, dbt, Mage.ai, xây dựng OLAP Cube và khai thác Power BI, 2026.")
    add_body(doc, "[3] Ralph Kimball, Margy Ross. The Data Warehouse Toolkit: The Definitive Guide to Dimensional Modeling, 3rd Edition, Wiley, 2013.")
    add_body(doc, "[4] NYC Taxi and Limousine Commission (TLC). Yellow Taxi Trip Records Data Dictionary (18/03/2025). https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page")
    add_body(doc, "[5] Nhóm 08. Báo cáo Giai đoạn 1: Mô tả nguồn dữ liệu và Khảo sát chất lượng dữ liệu NYC Yellow Taxi 2024–2025, tháng 11/2026.")

    # ==========================================================================
    # PHỤ LỤC: DANH MỤC SẢN PHẨM KỸ THUẬT GIAI ĐOẠN 2
    # ==========================================================================
    add_h(doc, "Phụ lục: Danh mục Sản phẩm Kỹ thuật Giai đoạn 2 trong Repository", 1)
    add_table(
        doc,
        ["Đường dẫn tệp trong Repository", "Loại tệp", "Mô tả Chức năng Kỹ thuật"],
        [
            ["docs/architecture/THREE_TIER_ARCHITECTURE.md", "Đặc tả Kiến trúc", "Kiến trúc DuckDB + dbt + Mage.ai + OLAP + Export Parquet."],
            ["docs/design/BUSINESS_REQUIREMENTS.md", "Đặc tả Nghiệp vụ", "Phân tích 8 mục cơ bản và 5 mục nâng cao, KPI và ma trận ánh xạ."],
            ["docs/design/DDS_STAR_SCHEMA_DESIGN.md", "Đặc tả DDS & OLAP", "Chi tiết Fact_Taxi_Trip, 7 Dimensions và 3 OLAP Cube."],
            ["docs/design/ETL_WORKFLOW_DESIGN.md", "Thiết kế ETL", "Luồng DAG 8 bước Mage.ai + dbt, chống OOM và lịch CRON."],
            ["dashboards/design/DASHBOARD_UI_DESIGN.md", "Thiết kế UI BI", "Wireframe chi tiết 4 trang Power BI và kết nối Parquet/GeoJSON."],
            ["docs/diagrams/three_tier_architecture.md\ndocs/diagrams/star_schema.md\ndocs/diagrams/etl_pipeline_dag.md", "Mermaid Source", "Mã nguồn sơ đồ kiến trúc, Star Schema và ETL Pipeline DAG."],
            ["metadata/data-quality/DATA_CLEANSING_RULES_PHASE2.md", "Quality Rules", "Phân cấp làm sạch 3 lớp và ma trận lọc KPI chuẩn."],
            ["metadata/source-to-target/STTM_PARQUET_TO_STAGING.md", "STTM Spec", "Ánh xạ trực tiếp 30 tệp nguồn gốc data/ → DuckDB stage.*."],
            ["metadata/source-to-target/STTM_STAGING_TO_DDS.md", "STTM & dbt Spec", "Công thức DuckDB SQL và mẫu model dbt cho Fact_Taxi_Trip."],
            ["sql/database/01_create_database.sql", "DuckDB DDL", "Cấu hình memory_limit/temp_directory, 4 schema và etl.metadata."],
            ["sql/staging/01..04_stg_*.sql", "DuckDB DDL", "Bảng stage.yellow_tripdata, quarantine, zone_lookup/boundary, etl.batch_run."],
            ["sql/dds/dimensions/01..07_dim_*.sql", "DuckDB DDL & Seed", "Tạo và nạp 7 Dimensions (Dim_Date tới 2026-01-31, đủ sentinel -1)."],
            ["sql/dds/facts/01_fact_taxi_trip.sql\nsql/indexes/01_create_indexes.sql", "DuckDB DDL", "Fact_Taxi_Trip (SHA-256 PK, 10 FK, DOUBLE/BIGINT) và chiến lược ART/Zone Map."],
            ["olap/models/01_olap_cubes.sql\nolap/queries/01_olap_operations_demo.sql", "DuckDB OLAP", "3 bảng OLAP Cube + 4 bảng Agg và 9 truy vấn cho 5 phép toán OLAP + BR-02 theo giờ."],
            ["tests/data-quality/verify_dds_integrity.sql\ntests/data-quality/dbt_schema_tests_spec.yml\ntests/data-quality/verify_phase2_duckdb.py", "Test Suite", "16 kiểm tra toàn vẹn (10 FK + GeoJSON), dbt schema.yml và script kiểm chứng tự động."],
            ["tests/reconciliation/reconcile_staging_to_dds.sql", "Reconciliation", "8 kiểm tra đối soát Stage ↔ DDS Fact ↔ OLAP Cube (<= 0,01 USD)."],
        ],
        [6.3, 2.8, 6.8],
        "Bảng 8. Danh mục đầy đủ tài liệu, mã nguồn DuckDB SQL, OLAP và kiểm thử Giai đoạn 2",
        font_size=10.5,
    )

    # Populate Danh mục Bảng & Danh mục Hình dynamically (black Times New Roman)
    for idx, cap in enumerate(TABLE_CAPTIONS):
        r = p_lot_slot.add_run(cap + ("\n" if idx < len(TABLE_CAPTIONS) - 1 else ""))
        set_run_font(r, size=12, bold=False, italic=False)
    for idx, cap in enumerate(FIGURE_CAPTIONS):
        r = p_lof_slot.add_run(cap + ("\n" if idx < len(FIGURE_CAPTIONS) - 1 else ""))
        set_run_font(r, size=12, bold=False, italic=False)

    doc.save(TARGET)
    print(f"Successfully generated clean black-on-white Phase 2 report: {TARGET}")
    print(f"Tables: {len(TABLE_CAPTIONS)}, Figures: {len(FIGURE_CAPTIONS)}")


if __name__ == "__main__":
    build()
