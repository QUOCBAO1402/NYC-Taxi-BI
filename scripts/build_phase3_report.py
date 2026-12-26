"""Build the official Final Submission Report:
docs/reports/phase-03-final/Nhom08_22127107_23127182_23127192_23127328.docx

Strict HCMUS academic typography & formatting rules:
- 100% pure black text (#000000) on pure white background (#FFFFFF) throughout.
- 100% Times New Roman across all 4 OOXML font slots (ascii, hAnsi, eastAsia, cs).
- Strictly LEFT alignment on all body/list/caption paragraphs (0 JUSTIFY anywhere).
- Strictly 1 single space between words (0 double spaces), clean hanging-indent '- ' bullets.
- Natural Vietnamese ranges ('từ ... đến ...'), single standard hyphen '-' only where appropriate
  (0 em-dash, 0 en-dash, 0 '..', 0 '--' outside code blocks, 0 ASCII '->' or '<->').
- Zero orphaned table headers (keep_with_next on Row 0 of every table + full keep for compact tables).
- Clickable TOC (levels 1-3) + Clickable LOT & LOF with dot leaders and Word PAGEREF fields.
- Real clickable external hyperlinks (HTTP 200 OK verified) in References with zero soft-wrap chars.
- Textbook 300 DPI black-and-white Times New Roman Crow's Foot Star Schema diagram + 16 other figures.
- Each of the 7 Power BI Dashboard pages explained in its own subsection paired directly with its figure.
"""
from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path
from PIL import Image
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT

ROOT = Path(__file__).resolve().parents[1]
REF_COVER = ROOT / "docs/reports/phase-01-profiling/report.docx"
OUT_DIR = ROOT / "docs/reports/phase-03-final"
FIG_P1_DIR = ROOT / "docs/reports/phase-01-profiling/figures"
FIG_P2_DIR = ROOT / "docs/reports/phase-02-dds-design/figures"
FIG_P3_DIR = OUT_DIR / "figures"
EVIDENCE_DIR = OUT_DIR / "evidence"
AI_METRICS_PATH = ROOT / "ai/artifacts/forecast_metrics.json"
TARGET = OUT_DIR / "Nhom08_22127107_23127182_23127192_23127328.docx"

BLACK = RGBColor(0, 0, 0)
PRINT_WIDTH_CM = 15.90

_BOOKMARK_ID = 100
TABLE_ENTRIES: list[tuple[str, str]] = []
FIGURE_ENTRIES: list[tuple[str, str]] = []


# ==============================================================================
# FORMATTING HELPERS
# ==============================================================================
def fmt_int(n: int | float) -> str:
    return f"{int(round(n)):,}".replace(",", ".")


def fmt_dec(n: float, digits: int = 2) -> str:
    s = f"{n:,.{digits}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def fmt_usd(n: float, digits: int = 2, signed: bool = False) -> str:
    sign = ""
    if n < 0:
        sign = "-"
        n = abs(n)
    elif signed and n > 0:
        sign = "+"
    return f"{sign}${fmt_dec(n, digits)}"


def fmt_pct(n: float | None, digits: int = 2, signed: bool = False, missing: str = "-") -> str:
    if n is None:
        return missing
    sign = "+" if (signed and n > 0) else ""
    return f"{sign}{fmt_dec(n, digits)}%"


def clean_single_spaces(text: str, is_code: bool = False) -> str:
    s = str(text)
    if not is_code:
        s = (
            s.replace("\u2014", "-")
            .replace("\u2013", "-")
            .replace("\u2212", "-")
            .replace("\u2022", "|")
            .replace("<->", "↔")
            .replace("->", "→")
        )
        s = re.sub(r"-{2,}", "-", s)
    lines = []
    for ln in s.split("\n"):
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        lines.append(ln)
    return "\n".join(lines)


def soft_wrap_table_cell(text: str) -> str:
    """Only used inside narrow table cells to wrap very long snake_case/path identifiers (never URLs)."""
    out_lines = []
    for line in str(text).split("\n"):
        words = line.split(" ")
        fixed = []
        for w in words:
            if w.startswith("http://") or w.startswith("https://"):
                fixed.append(w)
            elif len(w) > 16 and ("/" in w or "_" in w):
                w = w.replace("/", "/\u200b").replace("_", "_\u200b")
                fixed.append(w)
            else:
                fixed.append(w)
        out_lines.append(" ".join(fixed))
    return "\n".join(out_lines)


# ==============================================================================
# OOXML / DOCX LOW-LEVEL HELPERS
# ==============================================================================
def set_run_font(run, size: float = 13.0, bold: bool | None = None, italic: bool | None = None):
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
    color = rPr.find(qn("w:color"))
    if color is None:
        color = OxmlElement("w:color")
        rPr.append(color)
    color.set(qn("w:val"), "000000")
    for theme_attr in ("themeColor", "themeTint", "themeShade"):
        if qn(f"w:{theme_attr}") in color.attrib:
            del color.attrib[qn(f"w:{theme_attr}")]


def get_base_normal_style(doc: Document) -> str:
    names = {s.name for s in doc.styles}
    return "Normal" if "Normal" in names else "normal"


def configure_styles(doc: Document):
    base_normal = get_base_normal_style(doc)
    style_specs = [
        (base_normal, 13.0, False, False, 0, 6, 1.3),
        ("Heading 1", 15.0, True, False, 12, 6, 1.2),
        ("Heading 2", 13.5, True, False, 10, 4, 1.2),
        ("Heading 3", 13.0, True, False, 8, 3, 1.2),
        ("TOC 1", 12.0, True, False, 3, 2, 1.15),
        ("TOC 2", 11.5, False, False, 1, 1, 1.15),
        ("TOC 3", 11.0, False, False, 0, 1, 1.15),
        ("Hyperlink", 12.0, False, False, 0, 0, 1.15),
    ]
    available = {s.name for s in doc.styles}
    style_map = {s.name: s for s in doc.styles}
    for name, size, bold, italic, sb, sa, ls in style_specs:
        if name not in available:
            continue
        st = style_map[name]
        if st.type != 1 and name != "Hyperlink":
            continue
        st.font.name = "Times New Roman"
        st.font.size = Pt(size)
        st.font.bold = bold
        st.font.italic = italic
        st.font.color.rgb = BLACK
        if name == "Hyperlink":
            st.font.underline = False
        rPr = st._element.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            rFonts = OxmlElement("w:rFonts")
            rPr.insert(0, rFonts)
        for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
            rFonts.set(qn(f"w:{attr}"), "Times New Roman")
        if hasattr(st, "paragraph_format") and name != "Hyperlink":
            pf = st.paragraph_format
            pf.space_before = Pt(sb)
            pf.space_after = Pt(sa)
            pf.line_spacing = ls
            pf.widow_control = True
            pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
            if name.startswith("Heading"):
                pf.keep_with_next = True

    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.54)
    sec.bottom_margin = Cm(2.54)
    sec.left_margin = Cm(2.54)
    sec.right_margin = Cm(2.54)

    settings = doc.settings.element
    uf = settings.find(qn("w:updateFields"))
    if uf is not None:
        settings.remove(uf)


def add_field(paragraph, instr_text: str, placeholder_text: str = "", size: float = 12.0):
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
        set_run_font(r_ph, size=size, italic=False)

    run_end = paragraph.add_run()
    set_run_font(run_end, size=size)
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run_end._r.append(fld_end)


def wrap_paragraph_with_bookmark(paragraph, bookmark_name: str):
    global _BOOKMARK_ID
    _BOOKMARK_ID += 1
    bm_start = OxmlElement("w:bookmarkStart")
    bm_start.set(qn("w:id"), str(_BOOKMARK_ID))
    bm_start.set(qn("w:name"), bookmark_name)
    bm_end = OxmlElement("w:bookmarkEnd")
    bm_end.set(qn("w:id"), str(_BOOKMARK_ID))

    p_el = paragraph._p
    pPr = p_el.find(qn("w:pPr"))
    if pPr is not None:
        pPr.addnext(bm_start)
    else:
        p_el.insert(0, bm_start)
    p_el.append(bm_end)


def add_clickable_entry_with_pageref(doc: Document, anchor: str, caption_text: str, size: float = 11.5):
    base_normal = get_base_normal_style(doc)
    p = doc.add_paragraph(style=base_normal)
    style_para(p, before=0, after=3, line_spacing=1.18, align=WD_ALIGN_PARAGRAPH.LEFT)
    p.paragraph_format.tab_stops.add_tab_stop(
        Cm(PRINT_WIDTH_CM), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
    )

    hl = OxmlElement("w:hyperlink")
    hl.set(qn("w:anchor"), anchor)
    hl.set(qn("w:history"), "1")

    def make_r(text: str | None = None, fld_type: str | None = None, instr: str | None = None, is_tab: bool = False):
        r = OxmlElement("w:r")
        rPr = OxmlElement("w:rPr")
        rFonts = OxmlElement("w:rFonts")
        for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
            rFonts.set(qn(f"w:{attr}"), "Times New Roman")
        rPr.append(rFonts)
        color = OxmlElement("w:color")
        color.set(qn("w:val"), "000000")
        rPr.append(color)
        sz = OxmlElement("w:sz")
        sz.set(qn("w:val"), str(int(round(size * 2))))
        rPr.append(sz)
        szCs = OxmlElement("w:szCs")
        szCs.set(qn("w:val"), str(int(round(size * 2))))
        rPr.append(szCs)
        u = OxmlElement("w:u")
        u.set(qn("w:val"), "none")
        rPr.append(u)
        r.append(rPr)
        if text is not None:
            t = OxmlElement("w:t")
            t.set(qn("xml:space"), "preserve")
            t.text = text
            r.append(t)
        elif is_tab:
            r.append(OxmlElement("w:tab"))
        elif fld_type is not None:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), fld_type)
            r.append(fc)
        elif instr is not None:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = instr
            r.append(it)
        return r

    hl.append(make_r(text=clean_single_spaces(caption_text)))
    hl.append(make_r(is_tab=True))
    hl.append(make_r(fld_type="begin"))
    hl.append(make_r(instr=f" PAGEREF {anchor} \\h "))
    hl.append(make_r(fld_type="separate"))
    hl.append(make_r(text="1"))
    hl.append(make_r(fld_type="end"))
    p._p.append(hl)
    return p


def add_external_hyperlink(paragraph, url: str, size: float = 13.0):
    """Attach a real clickable external Word hyperlink in pure black Times New Roman (0 soft-wrap chars)."""
    part = paragraph.part
    r_id = part.relate_to(url, RT.HYPERLINK, is_external=True)
    hl = OxmlElement("w:hyperlink")
    hl.set(qn("r:id"), r_id)
    hl.set(qn("w:history"), "1")

    r = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")
    rFonts = OxmlElement("w:rFonts")
    for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
        rFonts.set(qn(f"w:{attr}"), "Times New Roman")
    rPr.append(rFonts)
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "000000")
    rPr.append(color)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(round(size * 2))))
    rPr.append(sz)
    szCs = OxmlElement("w:szCs")
    szCs.set(qn("w:val"), str(int(round(size * 2))))
    rPr.append(szCs)
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "none")
    rPr.append(u)
    r.append(rPr)

    t = OxmlElement("w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = url
    r.append(t)
    hl.append(r)
    paragraph._p.append(hl)


def add_reference(doc: Document, prefix: str, url: str | None = None, suffix: str = ""):
    base_normal = get_base_normal_style(doc)
    p = doc.add_paragraph(style=base_normal)
    style_para(p, before=0, after=4.0, line_spacing=1.28, align=WD_ALIGN_PARAGRAPH.LEFT)
    r1 = p.add_run(clean_single_spaces(prefix))
    set_run_font(r1, size=13.0, bold=False, italic=False)
    if url:
        r_sp = p.add_run(" ")
        set_run_font(r_sp, size=13.0, bold=False, italic=False)
        add_external_hyperlink(p, url, size=13.0)
    if suffix:
        r2 = p.add_run(" " + clean_single_spaces(suffix))
        set_run_font(r2, size=13.0, bold=False, italic=False)
    return p


def add_page_number_footer(doc: Document):
    sec = doc.sections[0]
    sec.different_first_page_header_footer = True
    footer = sec.footer
    p = footer.paragraphs[0]
    p.text = ""
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    r1 = p.add_run("Nhóm 08 - CSC12107 - Báo cáo Tổng kết Đồ án | Trang ")
    set_run_font(r1, size=11.0, italic=False)
    add_field(p, "PAGE", "1", size=11.0)
    r2 = p.add_run(" / ")
    set_run_font(r2, size=11.0, italic=False)
    add_field(p, "NUMPAGES", "1", size=11.0)


def style_para(p, before=0, after=6, line_spacing=1.3, align=WD_ALIGN_PARAGRAPH.LEFT):
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line_spacing
    pf.alignment = align
    pf.widow_control = True


def add_h(doc: Document, text: str, level: int = 1, page_break_before: bool = False):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.widow_control = True
    if page_break_before:
        p.paragraph_format.page_break_before = True
    r = p.add_run(clean_single_spaces(text))
    if level == 1:
        set_run_font(r, size=15.0, bold=True, italic=False)
    elif level == 2:
        set_run_font(r, size=13.5, bold=True, italic=False)
    else:
        set_run_font(r, size=13.0, bold=True, italic=False)
    return p


def add_body(doc: Document, text: str, bold_prefix: str = "", italic: bool = False, after: float = 6.0):
    """Standard prose paragraph (never injects soft-wrap chars so variable names stay intact)."""
    base_normal = get_base_normal_style(doc)
    p = doc.add_paragraph(style=base_normal)
    style_para(p, before=0, after=after, line_spacing=1.3, align=WD_ALIGN_PARAGRAPH.LEFT)
    if bold_prefix:
        rp = p.add_run(clean_single_spaces(bold_prefix) + " ")
        set_run_font(rp, size=13.0, bold=True, italic=False)
    r = p.add_run(clean_single_spaces(text))
    set_run_font(r, size=13.0, bold=False, italic=italic)
    return p


def add_bullet(doc: Document, text: str, indent_cm: float = 1.27):
    """Native Word-style hanging-indent bullet ('-' + TAB) so text aligns crisply with generous gap."""
    base_normal = get_base_normal_style(doc)
    p = doc.add_paragraph(style=base_normal)
    style_para(p, before=0, after=4, line_spacing=1.25, align=WD_ALIGN_PARAGRAPH.LEFT)
    p.paragraph_format.left_indent = Cm(indent_cm)
    p.paragraph_format.first_line_indent = Cm(-0.63)
    p.paragraph_format.tab_stops.add_tab_stop(Cm(indent_cm), WD_TAB_ALIGNMENT.LEFT)
    r_dash = p.add_run("-\t")
    set_run_font(r_dash, size=13.0, bold=False, italic=False)
    r = p.add_run(clean_single_spaces(text))
    set_run_font(r, size=13.0, bold=False, italic=False)
    return p


def add_formula(doc: Document, text: str):
    base_normal = get_base_normal_style(doc)
    p = doc.add_paragraph(style=base_normal)
    style_para(p, before=4, after=6, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.CENTER)
    r = p.add_run(clean_single_spaces(text))
    set_run_font(r, size=12.5, bold=False, italic=True)
    return p


def add_code_block(doc: Document, lines: list[str]):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_fixed_layout(tbl, [PRINT_WIDTH_CM])
    set_table_seamless_borders(tbl)
    cell = tbl.cell(0, 0)
    set_cell_white_bg(cell)
    set_cell_margins(cell, top=80, bottom=80, left=140, right=140)
    set_cell_width_dxa(cell, PRINT_WIDTH_CM)
    trPr = tbl.rows[0]._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))
    p = cell.paragraphs[0]
    style_para(p, before=0, after=0, line_spacing=1.18, align=WD_ALIGN_PARAGRAPH.LEFT)
    for idx, ln in enumerate(lines):
        r = p.add_run(clean_single_spaces(ln, is_code=True) + ("\n" if idx < len(lines) - 1 else ""))
        set_run_font(r, size=11.0, bold=False, italic=False)
    base_normal = get_base_normal_style(doc)
    p_sp = doc.add_paragraph(style=base_normal)
    style_para(p_sp, before=0, after=4, line_spacing=1.0, align=WD_ALIGN_PARAGRAPH.LEFT)
    return tbl


# ==============================================================================
# TABLE HELPERS (ZERO ORPHANED HEADERS, SEAMLESS BORDERS, 15.90 CM FIXED WIDTH)
# ==============================================================================
def set_table_seamless_borders(tbl):
    tblPr = tbl._tbl.tblPr
    old = tblPr.find(qn("w:tblBorders"))
    if old is not None:
        tblPr.remove(old)
    tblBorders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        tblBorders.append(el)
    tblPr.append(tblBorders)


def set_cell_white_bg(cell):
    tcPr = cell._tc.get_or_add_tcPr()
    old = tcPr.find(qn("w:shd"))
    if old is not None:
        tcPr.remove(old)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="FFFFFF"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=60, bottom=60, left=75, right=75):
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
    for tag in ("w:tblW", "w:tblLayout", "w:tblCellSpacing"):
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


def add_table(
    doc: Document,
    headers: list[str],
    rows_data: list[list[str]],
    col_widths: list[float],
    caption: str = "",
    font_size: float = 10.2,
    center_cols: set[int] | None = None,
    right_cols: set[int] | None = None,
    bold_rows: set[int] | None = None,
):
    assert abs(sum(col_widths) - PRINT_WIDTH_CM) <= 0.10, (
        f"Table '{caption}' widths sum to {sum(col_widths):.2f} cm (target {PRINT_WIDTH_CM} cm)"
    )
    base_normal = get_base_normal_style(doc)
    if caption:
        bm = f"_tbl_{len(TABLE_ENTRIES) + 1:02d}"
        cap_clean = clean_single_spaces(caption)
        TABLE_ENTRIES.append((bm, cap_clean))
        cp = doc.add_paragraph(style=base_normal)
        style_para(cp, before=8, after=4, line_spacing=1.15, align=WD_ALIGN_PARAGRAPH.LEFT)
        cp.paragraph_format.keep_with_next = True
        cr = cp.add_run(cap_clean)
        set_run_font(cr, size=12.0, bold=True, italic=False)
        wrap_paragraph_with_bookmark(cp, bm)

    tbl = doc.add_table(rows=len(rows_data) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_fixed_layout(tbl, col_widths)
    set_table_seamless_borders(tbl)

    hdr_trPr = tbl.rows[0]._tr.get_or_add_trPr()
    hdr_trPr.append(OxmlElement("w:tblHeader"))
    hdr_trPr.append(OxmlElement("w:cantSplit"))

    # CRITICAL FIX (Note #5): keep_with_next=True on every header cell prevents orphaned headers!
    for c_idx, head in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_white_bg(cell)
        set_cell_margins(cell, top=60, bottom=60, left=70, right=70)
        set_cell_width_dxa(cell, col_widths[c_idx])
        p = cell.paragraphs[0]
        style_para(p, before=0, after=0, line_spacing=1.12, align=WD_ALIGN_PARAGRAPH.CENTER)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(clean_single_spaces(head))
        set_run_font(r, size=font_size, bold=True, italic=False)

    center_cols = center_cols or set()
    right_cols = right_cols or set()
    bold_rows = bold_rows or set()
    keep_whole_table = len(rows_data) <= 6

    for r_idx, row in enumerate(rows_data):
        trPr = tbl.rows[r_idx + 1]._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        is_bold_row = r_idx in bold_rows
        stick_next = keep_whole_table and (r_idx < len(rows_data) - 1)
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_white_bg(cell)
            set_cell_margins(cell, top=52, bottom=52, left=70, right=70)
            set_cell_width_dxa(cell, col_widths[c_idx])
            p = cell.paragraphs[0]
            txt = soft_wrap_table_cell(clean_single_spaces(str(val)))
            if c_idx in center_cols:
                align = WD_ALIGN_PARAGRAPH.CENTER
            elif c_idx in right_cols:
                align = WD_ALIGN_PARAGRAPH.RIGHT
            else:
                align = WD_ALIGN_PARAGRAPH.LEFT
            style_para(p, before=0, after=0, line_spacing=1.14, align=align)
            if stick_next:
                p.paragraph_format.keep_with_next = True
            r = p.add_run(txt)
            set_run_font(r, size=font_size, bold=is_bold_row, italic=False)

    p_sp = doc.add_paragraph(style=base_normal)
    style_para(p_sp, before=0, after=4, line_spacing=1.0, align=WD_ALIGN_PARAGRAPH.LEFT)
    return tbl


def add_figure(doc: Document, img_path: Path, caption: str, max_width_cm: float = 15.5, max_height_cm: float = 12.8):
    assert img_path.exists(), f"Missing figure: {img_path}"
    with Image.open(img_path) as im:
        w_px, h_px = im.size
        buf = io.BytesIO()
        im.convert("RGB").save(buf, format="PNG")
        buf.seek(0)
    ratio = w_px / max(h_px, 1)
    width_cm = max_width_cm
    height_cm = width_cm / ratio
    if height_cm > max_height_cm:
        height_cm = max_height_cm
        width_cm = height_cm * ratio

    bm = f"_fig_{len(FIGURE_ENTRIES) + 1:02d}"
    cap_clean = clean_single_spaces(caption)
    FIGURE_ENTRIES.append((bm, cap_clean))
    base_normal = get_base_normal_style(doc)

    p_img = doc.add_paragraph(style=base_normal)
    style_para(p_img, before=6, after=3, line_spacing=1.0, align=WD_ALIGN_PARAGRAPH.CENTER)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(buf, width=Cm(width_cm))

    p_cap = doc.add_paragraph(style=base_normal)
    style_para(p_cap, before=0, after=8, line_spacing=1.15, align=WD_ALIGN_PARAGRAPH.CENTER)
    rc = p_cap.add_run(cap_clean)
    set_run_font(rc, size=11.5, bold=True, italic=True)
    wrap_paragraph_with_bookmark(p_cap, bm)


# ==============================================================================
# COVER PAGE (UNIFIED FINAL REPORT COVER)
# ==============================================================================
def set_table_no_borders(tbl):
    tblPr = tbl._tbl.tblPr
    old = tblPr.find(qn("w:tblBorders"))
    if old is not None:
        tblPr.remove(old)
    tblBorders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "none")
        el.set(qn("w:sz"), "0")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "auto")
        tblBorders.append(el)
    tblPr.append(tblBorders)


def build_official_hcmus_cover(doc: Document):
    base_normal = get_base_normal_style(doc)

    p1 = doc.add_paragraph(style=base_normal)
    style_para(p1, before=6, after=3, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_run_font(p1.add_run("ĐẠI HỌC QUỐC GIA THÀNH PHỐ HỒ CHÍ MINH"), size=13.0, bold=True)

    p2 = doc.add_paragraph(style=base_normal)
    style_para(p2, before=0, after=3, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_run_font(p2.add_run("TRƯỜNG ĐẠI HỌC KHOA HỌC TỰ NHIÊN"), size=13.5, bold=True)

    p3 = doc.add_paragraph(style=base_normal)
    style_para(p3, before=0, after=14, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_run_font(p3.add_run("KHOA CÔNG NGHỆ THÔNG TIN"), size=13.0, bold=True)

    with zipfile.ZipFile(REF_COVER) as zf:
        logo_raw = zf.read("word/media/image1.png")
    with Image.open(io.BytesIO(logo_raw)) as lim:
        bg = Image.new("RGB", lim.size, (255, 255, 255))
        if lim.mode in ("RGBA", "LA"):
            bg.paste(lim, mask=lim.split()[-1])
        else:
            bg.paste(lim.convert("RGB"))
        bg.thumbnail((800, 800))
        logo_buf = io.BytesIO()
        bg.save(logo_buf, format="PNG")
        logo_buf.seek(0)
    p_logo = doc.add_paragraph(style=base_normal)
    style_para(p_logo, before=4, after=14, line_spacing=1.0, align=WD_ALIGN_PARAGRAPH.CENTER)
    p_logo.add_run().add_picture(logo_buf, width=Cm(5.2))

    p_t1 = doc.add_paragraph(style=base_normal)
    style_para(p_t1, before=6, after=6, line_spacing=1.25, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_run_font(p_t1.add_run("BÁO CÁO TỔNG KẾT ĐỒ ÁN MÔN HỌC"), size=16.5, bold=True)

    p_t2 = doc.add_paragraph(style=base_normal)
    style_para(p_t2, before=2, after=6, line_spacing=1.3, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_run_font(
        p_t2.add_run(
            "XÂY DỰNG HỆ THỐNG KHO DỮ LIỆU, PHÂN TÍCH ĐA CHIỀU OLAP\n"
            "VÀ BẢNG ĐIỀU KHIỂN TRÍ TUỆ KINH DOANH CHO DỮ LIỆU\n"
            "NYC YELLOW TAXI NĂM 2024 ĐẾN 2025"
        ),
        size=13.5,
        bold=True,
    )

    p_t3 = doc.add_paragraph(style=base_normal)
    style_para(p_t3, before=0, after=22, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_run_font(
        p_t3.add_run("(Nền tảng: DuckDB 2.0.1 | dbt | Mage.ai | OLAP Cube | Power BI | Grounded Gemini AI)"),
        size=11.5,
        bold=False,
        italic=True,
    )

    meta_rows = [
        ("Môn học:", "CSC12107 - Hệ thống Thông tin phục vụ Trí tuệ Kinh doanh"),
        ("Giảng viên hướng dẫn:", "Cô Hồ Thị Hoàng Vy\nThầy Tiết Gia Hồng"),
        ("Nhóm thực hiện:", "Nhóm 08"),
        (
            "Sinh viên thực hiện:",
            "22127107 - Nguyễn Thế Hiển\n"
            "23127182 - Nguyễn Trường Duy\n"
            "23127192 - Nguyễn Văn Hộp\n"
            "23127328 - Nguyễn Quốc Bảo",
        ),
    ]
    tbl = doc.add_table(rows=len(meta_rows), cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    col_w = [5.2, 10.7]
    set_table_fixed_layout(tbl, col_w)
    set_table_no_borders(tbl)
    for r_idx, (k, v) in enumerate(meta_rows):
        trPr = tbl.rows[r_idx]._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        for c_idx, txt in enumerate((k, v)):
            cell = tbl.cell(r_idx, c_idx)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
            set_cell_white_bg(cell)
            set_cell_margins(cell, top=60, bottom=60, left=140, right=80)
            set_cell_width_dxa(cell, col_w[c_idx])
            p = cell.paragraphs[0]
            style_para(p, before=0, after=0, line_spacing=1.35, align=WD_ALIGN_PARAGRAPH.LEFT)
            r = p.add_run(clean_single_spaces(txt))
            set_run_font(r, size=12.5, bold=(c_idx == 0), italic=False)

    p_loc = doc.add_paragraph(style=base_normal)
    style_para(p_loc, before=28, after=0, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_run_font(p_loc.add_run("Thành phố Hồ Chí Minh, tháng 12 năm 2026"), size=12.5, bold=True, italic=False)


# ==============================================================================
# BUILD REPORT CONTENT
# ==============================================================================
def build():
    m1 = json.loads((EVIDENCE_DIR / "phase3_milestone1_summary.json").read_text(encoding="utf-8"))
    olap_ops = json.loads((EVIDENCE_DIR / "olap_operations_results.json").read_text(encoding="utf-8"))
    an = json.loads((EVIDENCE_DIR / "phase3_analytics_13_requirements.json").read_text(encoding="utf-8"))
    ai_m = json.loads(AI_METRICS_PATH.read_text(encoding="utf-8"))

    step3a = m1["steps"]["3a_load_stage_trips"]["result"]
    step3a_sec = m1["steps"]["3a_load_stage_trips"]["elapsed_seconds"]
    step7 = m1["steps"]["7_run_dbt_olap_cubes"]["result"]
    step8 = m1["steps"]["8_export_parquet_for_powerbi"]["result"]
    reconcile_rows = step7["reconcile_results"]
    reconcile_count = len(reconcile_rows)
    olap_ms = [q["elapsed_ms"] for q in olap_ops]
    min_ms, max_ms = min(olap_ms), max(olap_ms)
    max_rev_delta = max(
        r["abs_delta"]
        for r in reconcile_rows
        if ("amount" in r["metric"].lower() or "fee" in r["metric"].lower())
    )

    br01_2024 = next(x for x in an["br01_yearly"] if x["year"] == 2024)
    br01_2025 = next(x for x in an["br01_yearly"] if x["year"] == 2025)
    total_trips = br01_2024["trip_count"] + br01_2025["trip_count"]
    total_net_rev = br01_2024["net_revenue_usd"] + br01_2025["net_revenue_usd"]
    total_passengers = br01_2024["recorded_passengers"] + br01_2025["recorded_passengers"]
    total_missing_pax = br01_2024["missing_passenger_trips"] + br01_2025["missing_passenger_trips"]
    total_missing_pct = 100.0 * total_missing_pax / total_trips
    overall_rpt = total_net_rev / total_trips
    yoy_trips = 100.0 * (br01_2025["trip_count"] - br01_2024["trip_count"]) / br01_2024["trip_count"]
    yoy_rev = 100.0 * (br01_2025["net_revenue_usd"] - br01_2024["net_revenue_usd"]) / br01_2024["net_revenue_usd"]

    m_2025_11 = next(x for x in an["ar04_mom_yoy"] if x["year"] == 2025 and x["month"] == 11)
    m_2025_12 = next(x for x in an["ar04_mom_yoy"] if x["year"] == 2025 and x["month"] == 12)
    nov_dec_rpt_diff = m_2025_12["rpt"] - m_2025_11["rpt"]

    cbd_total_usd = next(r["left_value"] for r in reconcile_rows if r["check_id"] == "R06")
    raw_total_rows = step3a["stage_valid_rows"] + step3a["stage_quarantine_rows"]
    clean_rate_pct = 100.0 * step3a["stage_valid_rows"] / raw_total_rows

    ai_all = ai_m["borough_metrics"]["Toàn NYC"]
    z_by_date = {x["date"]: x["z_score"] for x in ai_m["top_citywide_anomalies"]}

    def anom(iso_date):
        y, m, d = iso_date.split("-")
        return f"{d}/{m}/{y} (Z = {'+' if z_by_date[iso_date] > 0 else ''}{fmt_dec(z_by_date[iso_date])})"
    ai_si = ai_m["borough_metrics"]["Staten Island"]

    doc = Document()
    configure_styles(doc)
    add_page_number_footer(doc)
    build_official_hcmus_cover(doc)

    # ==========================================================================
    # THÔNG TIN NHÓM, PHÂN CÔNG CÔNG VIỆC VÀ ĐÁNH GIÁ HOÀN THÀNH
    # ==========================================================================
    add_h(doc, "Thông tin Nhóm, Phân công Công việc và Đánh giá Hoàn thành", 1, page_break_before=True)
    add_body(
        doc,
        "Theo yêu cầu trình bày của học phần CSC12107 (Hệ thống Thông tin phục vụ Trí tuệ Kinh doanh), hai bảng dưới "
        "đây ghi nhận phân công khối lượng công việc của các thành viên Nhóm 08 cùng kết quả tự đánh giá mức độ hoàn "
        "thành tổng thể của đồ án."
    )
    add_table(
        doc,
        ["STT", "MSSV", "Họ và tên", "Hạng mục phụ trách chính", "Hoàn thành", "Đóng góp"],
        [
            ["1", "22127107", "Nguyễn Thế Hiển", "Khảo sát toàn bộ nguồn dữ liệu; đặc tả 13 yêu cầu nghiệp vụ (BR-01 đến BR-08, AR-01 đến AR-05); thiết kế kiến trúc 4 tầng DuckDB, dbt và Mage.ai; đặc tả ánh xạ Staging sang DDS; phân tích chuyên sâu AR-02, AR-03, AR-04 và tổng hợp báo cáo.", "100%", "25%"],
            ["2", "23127182", "Nguyễn Trường Duy", "Thiết kế Star Schema DDS (Fact_Taxi_Trip và 7 bảng Dimension dùng chung) kèm SCD Type 2 (snap_dim_location); triển khai mô hình dbt DDS và 7 bảng OLAP Cube/Aggregate (công thức Tip và Tốc độ gia quyền, cự ly sạch); viết 9 truy vấn đại diện 5 phép toán OLAP.", "100%", "25%"],
            ["3", "23127192", "Nguyễn Văn Hộp", "Triển khai tầng Staging (stage.*), các bảng siêu dữ liệu etl.metadata (LSET/CET), etl.batch_run (chữ ký load_config), etl.dds_checkpoint, etl.dq_rules và etl.dq_audit_log (mức độ nghiêm trọng từ 1 đến 5); xử lý GIS (pyshp, pyproj, shapely); điều phối pipeline 9 bước trên Mage.ai và lập lịch CRON.", "100%", "25%"],
            ["4", "23127328", "Nguyễn Quốc Bảo", f"Xây dựng bộ kiểm thử tự động (98 bài kiểm thử dbt, 26 kiểm tra toàn vẹn DDS, {reconcile_count} luật đối soát R01 đến R16, 9 bài kiểm thử hồi quy); xây dựng Power BI Dashboard 7 trang (20 bảng, 21 quan hệ, 96 chỉ số DAX, 81 biểu đồ, dim_date Mark as Date Table, Drill-through, Audit DQ, Dự báo AI) và lớp Grounded AI.", "100%", "25%"],
            ["", "Nhóm 08", "Tổng cộng (4 thành viên)", "Rà soát chéo mã nguồn qua Git/GitHub, đối soát số liệu thực nghiệm và hoàn thiện hồ sơ nộp bài.", "100%", "100%"],
        ],
        [1.0, 2.1, 3.1, 6.9, 1.5, 1.3],
        "Bảng 0.1. Phân công nhiệm vụ và đánh giá đóng góp của các thành viên Nhóm 08",
        font_size=10.2,
        center_cols={0, 1, 4, 5},
        bold_rows={4},
    )

    add_table(
        doc,
        ["Tiêu chí đánh giá toàn nhóm", "Kết quả tự đánh giá thực tế"],
        [
            [
                "Mức độ đáp ứng yêu cầu đề bài",
                f"Đáp ứng đủ 13/13 yêu cầu phân tích (8 yêu cầu cơ bản BR-01 đến BR-08 và 5 yêu cầu nâng cao AR-01 đến AR-05) "
                f"trên toàn bộ {fmt_int(raw_total_rows)} bản ghi; bổ sung bảng quy tắc chất lượng động etl.dq_rules, kiểm toán "
                "theo mức độ nghiêm trọng từ 1 đến 5 (tách nhánh Reject và Suspect), dbt snapshot SCD Type 2, danh mục dữ liệu "
                "dbt docs, bảng lịch dim_date Mark as Date Table, thao tác Drill-through đa trang, Trang 6 Giám sát ETL và "
                "Trang 7 Dự báo AI 30 ngày đầu 2026 kèm ứng dụng Streamlit Gemini Copilot."
            ],
            [
                "Độ tin cậy và kiểm chứng kỹ thuật",
                f"Đạt 98/98 bài kiểm thử dbt, 26/26 kiểm tra toàn vẹn DDS không có dòng vi phạm, {reconcile_count}/{reconcile_count} "
                f"luật đối soát giữa Stage, DDS và OLAP khớp trong ngưỡng <= $0,01 (độ lệch tiền lớn nhất ${fmt_dec(max_rev_delta, 4)} "
                f"trên tổng {fmt_usd(total_net_rev)}, R15 lượt đón và R16 lượt trả lệch 0 dòng), 9/9 kiểm thử hồi quy đạt (gồm cả "
                f"kịch bản tệp quay lại A → B → A); 9 truy vấn OLAP trên các bảng tổng hợp chạy trong {fmt_dec(min_ms)} đến "
                f"{fmt_dec(max_ms)} ms; Power BI gồm 20 bảng, 21 quan hệ, 96 chỉ số DAX và 81 biểu đồ không phát sinh lỗi."
            ],
            [
                "Tính tái lập và quản lý mã nguồn",
                "Cố định phiên bản thư viện (duckdb==2.0.1 trong requirements.txt và Docker Compose), tổ chức thư mục tách bạch "
                "(etl/mage_taxi, etl/dbt_taxi, olap, dashboards/powerbi, ai, tests, docs) và bảo mật khóa API qua tệp .env nằm ngoài Git."
            ],
        ],
        [4.5, 11.4],
        "Bảng 0.2. Tự đánh giá mức độ hoàn thành tổng thể của Nhóm 08",
        font_size=10.2,
    )

    # ==========================================================================
    # MỤC LỤC, DANH MỤC BẢNG, DANH MỤC HÌNH
    # ==========================================================================
    base_normal = get_base_normal_style(doc)

    p_toc_t = doc.add_paragraph(style=base_normal)
    style_para(p_toc_t, before=0, after=8, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.CENTER)
    p_toc_t.paragraph_format.page_break_before = True
    p_toc_t.paragraph_format.keep_with_next = True
    set_run_font(p_toc_t.add_run("MỤC LỤC"), size=15.0, bold=True)

    p_toc = doc.add_paragraph(style=base_normal)
    style_para(p_toc, before=0, after=8, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.LEFT)
    add_field(
        p_toc,
        'TOC \\o "1-3" \\h \\z \\u',
        "(Cập nhật tự động qua Microsoft Word: nhấn Ctrl+A rồi F9 nếu cần làm mới số trang)",
        size=12.0,
    )

    p_lot_t = doc.add_paragraph(style=base_normal)
    style_para(p_lot_t, before=0, after=8, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.CENTER)
    p_lot_t.paragraph_format.page_break_before = True
    p_lot_t.paragraph_format.keep_with_next = True
    set_run_font(p_lot_t.add_run("DANH MỤC BẢNG"), size=15.0, bold=True)
    lot_anchor_para = p_lot_t

    p_lof_t = doc.add_paragraph(style=base_normal)
    style_para(p_lof_t, before=12, after=8, line_spacing=1.2, align=WD_ALIGN_PARAGRAPH.CENTER)
    p_lof_t.paragraph_format.keep_with_next = True
    set_run_font(p_lof_t.add_run("DANH MỤC HÌNH"), size=15.0, bold=True)
    lof_anchor_para = p_lof_t

    # ==========================================================================
    # TÓM TẮT & DANH MỤC CHỮ VIẾT TẮT
    # ==========================================================================
    add_h(doc, "Tóm tắt", 1, page_break_before=True)
    add_body(
        doc,
        f"Tập dữ liệu hành trình taxi vàng tại Thành phố New York (NYC Yellow Taxi) từ năm 2024 đến năm 2025 gồm "
        f"{fmt_int(raw_total_rows)} bản ghi chuyến xe, 265 vùng tra cứu và 263 đa giác bản đồ không gian. Trong thực "
        f"tế, dữ liệu này phát sinh nhiều thách thức điển hình của bài toán Kho dữ liệu: thay đổi cấu trúc cột giữa "
        f"năm 2024 và năm 2025 do chính sách thu phí tắc nghẽn khu trung tâm Manhattan (CBD), nhiễu tín hiệu GPS ở "
        f"cự ly và vận tốc, cùng tỷ lệ khuyết thông tin số hành khách tăng nhanh theo phương thức cước linh hoạt "
        f"(Flex Fare). Đề tài xây dựng hệ thống Kho dữ liệu, phân tích đa chiều OLAP và bảng điều khiển Trí tuệ Kinh "
        f"doanh theo kiến trúc 4 tầng dựa trên phương pháp luận Kimball, sử dụng DuckDB 2.0.1, dbt-duckdb, Mage.ai "
        f"và Power BI theo định dạng dự án mã nguồn (TMDL v4.2 và PBIR v4.0)."
    )
    add_body(
        doc,
        f"Sau khi cách ly cứng {fmt_int(step3a['stage_quarantine_rows'])} bản ghi lỗi vật lý (tỷ lệ bản ghi hợp lệ "
        f"đạt {fmt_dec(clean_rate_pct, 4)}%), toàn bộ {fmt_int(total_trips)} chuyến xe hợp lệ mang lại tổng doanh thu "
        f"thực {fmt_usd(total_net_rev)}, trong đó phí CBD năm 2025 đóng góp {fmt_usd(cbd_total_usd)}. Hệ thống vượt "
        f"qua 98/98 bài kiểm thử dbt, 26/26 kiểm tra toàn vẹn DDS, {reconcile_count}/{reconcile_count} luật đối soát "
        f"giữa Staging, DDS và OLAP (độ lệch tiền lớn nhất chỉ {fmt_usd(max_rev_delta, 4)}, nằm trong ngưỡng <= $0,01; "
        f"đối soát riêng lượt đón R15 và lượt trả R16 lệch 0 dòng) và 9/9 bài kiểm thử hồi quy tự động. Chín truy vấn "
        f"đại diện 5 phép toán OLAP trên các bảng tổng hợp sẵn phản hồi trong {fmt_dec(min_ms)} đến {fmt_dec(max_ms)} "
        f"ms; công thức tỷ lệ tip gia quyền khắc phục sai lệch ở biểu giá thỏa thuận từ 136,44% về 14,94%. Phần trình "
        f"bày gồm 7 trang Power BI Dashboard (20 bảng, 21 quan hệ, 96 chỉ số DAX, 81 trực quan hóa) kết hợp lớp AI có "
        f"đối chiếu số liệu (18/18 tóm tắt từ gemini-3.5-flash-lite, ứng dụng Streamlit AI Copilot kèm JSON kiểm chứng "
        f"và mô hình dự báo ML 30 ngày đầu năm 2026 đạt sai số Backtest Q4/2025 wMAPE {fmt_dec(ai_all['revenue_q4_wmape_pct'])}%)."
    )

    add_h(doc, "Danh mục Chữ viết tắt", 1)
    add_table(
        doc,
        ["Viết tắt", "Thuật ngữ tiếng Anh đầy đủ", "Nghĩa tiếng Việt"],
        [
            ["AR", "Advanced Requirement", "Yêu cầu phân tích nâng cao"],
            ["BI", "Business Intelligence", "Trí tuệ kinh doanh"],
            ["BR", "Basic Requirement", "Yêu cầu phân tích cơ bản"],
            ["CBD", "Central Business District", "Khu vực trung tâm thương mại (phía nam phố 60, Manhattan)"],
            ["CET", "Current Extraction Time", "Thời điểm chiết xuất hiện tại"],
            ["DAG", "Directed Acyclic Graph", "Đồ thị có hướng không chu trình"],
            ["DAX", "Data Analysis Expressions", "Ngôn ngữ biểu thức phân tích dữ liệu của Power BI"],
            ["DDS", "Dimensional Data Store", "Kho dữ liệu đa chiều (tầng Star Schema)"],
            ["DQ", "Data Quality", "Chất lượng dữ liệu"],
            ["ETL", "Extract, Transform, Load", "Quy trình trích xuất, biến đổi và nạp dữ liệu"],
            ["GIS", "Geographic Information System", "Hệ thống thông tin địa lý"],
            ["KPI", "Key Performance Indicator", "Chỉ số đo lường hiệu suất cốt lõi"],
            ["LSET", "Last Successful Extraction Time", "Thời điểm chiết xuất thành công gần nhất"],
            ["MAPE / wMAPE", "Mean / Weighted Absolute Percentage Error", "Sai số phần trăm tuyệt đối trung bình / có trọng số"],
            ["MoM", "Month-over-Month", "Tăng trưởng so với tháng liền trước"],
            ["OLAP", "Online Analytical Processing", "Xử lý phân tích trực tuyến đa chiều"],
            ["PBIP / PBIR", "Power BI Project / Power BI Report", "Định dạng dự án mã nguồn mở của Power BI Desktop"],
            ["RPT", "Revenue Per Trip", "Doanh thu bình quân mỗi chuyến"],
            ["SCD", "Slowly Changing Dimension", "Chiều dữ liệu biến đổi chậm"],
            ["STTM", "Source-to-Target Mapping", "Đặc tả ánh xạ dữ liệu từ nguồn sang đích"],
            ["TLC", "Taxi and Limousine Commission", "Ủy ban quản lý Taxi và Xe dịch vụ Thành phố New York"],
            ["TMDL", "Tabular Model Definition Language", "Ngôn ngữ định nghĩa mô hình ngữ nghĩa dạng bảng của Power BI"],
            ["TPEP", "Taxicab Passenger Enhancement Program", "Chương trình thu thập dữ liệu đồng hồ taxi điện tử NYC"],
            ["YoY", "Year-over-Year", "Tăng trưởng so với cùng kỳ năm trước"],
        ],
        [2.7, 6.2, 7.0],
        "Bảng 0.3. Danh mục các thuật ngữ và chữ viết tắt sử dụng trong báo cáo",
        font_size=10.2,
        center_cols={0},
    )

    # ==========================================================================
    # CHƯƠNG 1. TỔNG QUAN ĐỀ TÀI, NGUỒN DỮ LIỆU VÀ KẾT QUẢ KHẢO SÁT
    # ==========================================================================
    add_h(doc, "Chương 1. Tổng quan Đề tài, Nguồn dữ liệu và Kết quả Khảo sát", 1, page_break_before=True)

    add_h(doc, "1.1. Bối cảnh, Mục tiêu và Phạm vi Đề tài", 2)
    add_body(
        doc,
        "Dữ liệu hành trình taxi vàng Thành phố New York (NYC Yellow Taxi) do Ủy ban Taxi và Xe dịch vụ New York "
        "(TLC) công bố hàng tháng [2] là tập dữ liệu vận tải đô thị quy mô lớn tiêu biểu cho các bài toán kho dữ liệu "
        "và Trí tuệ kinh doanh (BI). Trong hai năm 2024 và 2025, thị trường taxi NYC chứng kiến hai thay đổi đáng chú "
        "ý: tỷ trọng đặt xe theo hình thức cước linh hoạt (Flex Fare, payment_type = 0) tăng rất nhanh và chính sách "
        "thu phí tắc nghẽn khu trung tâm Manhattan (CBD Congestion Relief Zone) bắt đầu có hiệu lực từ đầu năm 2025, "
        "làm phát sinh thêm cột dữ liệu mới cbd_congestion_fee."
    )
    add_body(
        doc,
        "Đề tài hướng tới việc xây dựng, triển khai và kiểm chứng một hệ thống BI khép kín có khả năng tái lập, đáp "
        "ứng đầy đủ 13 yêu cầu phân tích theo đề cương học phần CSC12107 của Khoa Công nghệ Thông tin, Trường Đại học "
        "Khoa học Tự nhiên - ĐHQG TP.HCM [8] (gồm 8 yêu cầu cơ bản BR-01 đến BR-08 và 5 yêu cầu nâng cao AR-01 đến "
        "AR-05). Hệ thống tập trung vào bốn mục tiêu chính:"
    )
    add_bullet(doc, f"Tự động hóa quy trình ETL cho toàn bộ {fmt_int(raw_total_rows)} bản ghi trên máy tính cá nhân mà không tràn bộ nhớ RAM, hỗ trợ nạp tăng dần ở tầng Staging và khôi phục an toàn khi gặp lỗi.")
    add_bullet(doc, "Xây dựng kho dữ liệu theo lược đồ hình sao Star Schema (tầng dds) kèm lịch sử biến đổi chậm SCD Type 2 và tầng tổng hợp OLAP (tầng olap) hỗ trợ đầy đủ 5 phép toán Roll-up, Drill-down, Slice, Dice và Pivot.")
    add_bullet(doc, "Thiết lập bộ quy tắc kiểm toán chất lượng dữ liệu theo thang mức độ nghiêm trọng từ 1 đến 5, tách rõ nhánh cách ly cứng (Reject) và cảnh báo nghi ngờ (Suspect) nhằm giữ sai số đối soát tài chính không vượt quá $0,01.")
    add_bullet(doc, "Thiết kế Power BI Dashboard gồm 7 trang theo chuẩn dự án mã nguồn .pbip (TMDL v4.2 và PBIR v4.0), tích hợp bảng lịch chuẩn Mark as Date Table, thao tác Drill-through đa trang, bản đồ GIS 263 khu vực, trang giám sát chất lượng dữ liệu và lớp AI dự báo 30 ngày đầu năm 2026.")

    add_h(doc, "1.2. Đặc điểm Ba Nguồn Dữ liệu Gốc và Hiện tượng Lệch Cấu trúc", 2)
    add_body(
        doc,
        "Hệ thống đọc trực tiếp từ 30 tệp nguồn nguyên bản đã được lưu mã băm SHA-256 kiểm tra toàn vẹn trong tệp "
        "metadata/data-dictionary/source_manifest.csv (Bảng 1.1). Nhóm không chỉnh sửa thủ công bất kỳ tệp nguồn nào "
        "trước khi nạp vào quy trình xử lý."
    )
    add_table(
        doc,
        ["Nhóm nguồn", "Vị trí lưu trữ cục bộ", "Số tệp", "Quy mô", "Đặc điểm kỹ thuật trọng yếu"],
        [
            ["Yellow Taxi Trip Records", "data/Yellow Taxi Trip Record Data/{2024,2025}/", "24 tệp .parquet", fmt_int(raw_total_rows) + " dòng", "Tổng dung lượng khoảng 1,52 GB nén cột; năm 2024 có 19 cột, năm 2025 có 20 cột (bổ sung cột cbd_congestion_fee)."],
            ["Taxi Zones Lookup", "data/Taxi Zones Lookup/taxi+_zone_lookup.csv", "1 tệp .csv", "265 vùng", "Danh mục LocationID từ 1 đến 265 gồm 5 quận NYC, sân bay EWR, mã 264 (Unknown) và mã 265 (Outside of NYC)."],
            ["Taxi Zones Boundary", "data/Taxi Zones Boundary/taxi_zones/", "5 tệp GIS (.shp/.shx/.dbf/.prj/.cpg)", "263 đa giác", "Hệ tọa độ gốc NAD83 / New York Long Island (EPSG:2263). Hai mã 264 và 265 không có đa giác hình học."],
        ],
        [3.1, 4.1, 2.2, 2.2, 4.3],
        "Bảng 1.1. Tổng hợp quy mô và cấu trúc 3 nhóm nguồn dữ liệu gốc NYC Yellow Taxi năm 2024 đến 2025",
        font_size=10.2,
        center_cols={2, 3},
    )

    add_h(doc, "1.3. Năm Phát hiện Trọng yếu về Chất lượng Dữ liệu", 2)
    add_body(
        doc,
        "Trước khi thiết kế kho dữ liệu, nhóm khảo sát trên 100% tập dữ liệu (không lấy mẫu) để nắm bắt quy luật "
        "biến động sản lượng qua 24 tháng (Hình 1.1)."
    )
    add_figure(
        doc,
        FIG_P1_DIR / "01_monthly_volume.png",
        "Hình 1.1. Biến động khối lượng bản ghi theo 12 tháng năm 2024 và năm 2025 trên toàn bộ nguồn dữ liệu gốc",
        max_width_cm=13.5,
        max_height_cm=7.0,
    )
    add_body(
        doc,
        "Hình 1.1 cho thấy sản lượng năm 2025 vượt rõ rệt so với năm 2024 ở cả 12 tháng và giữ đúng nhịp hai đỉnh "
        "mùa vụ (tháng 5 và quý IV). Tuy nhiên, khi đi sâu vào mức độ đầy đủ của từng trường dữ liệu, nhóm phát hiện "
        "tỷ lệ khuyết số hành khách tăng vọt mạnh trong năm 2025 như minh họa tại Hình 1.2."
    )
    add_figure(
        doc,
        FIG_P1_DIR / "02_missing_passengers.png",
        "Hình 1.2. Tỷ lệ khuyết thông tin số hành khách (passenger_count IS NULL) theo từng tháng năm 2024 và năm 2025",
        max_width_cm=13.5,
        max_height_cm=7.0,
    )
    add_body(
        doc,
        "Tổng hợp từ kết quả khảo sát toàn quần thể (Hình 1.1 và Hình 1.2), có năm đặc điểm chất lượng dữ liệu ảnh "
        "hưởng trực tiếp đến thiết kế bảng và công thức KPI:"
    )
    add_bullet(doc, "Lệch cấu trúc cột giữa hai năm (Schema Drift): 12 tệp năm 2024 không có cột cbd_congestion_fee, còn 12 tệp năm 2025 bổ sung cột này. Hệ thống giữ giá trị cbd_congestion_fee_usd = NULL cho năm 2024 kèm cờ source_has_cbd_column để phân biệt rõ thời điểm chưa áp dụng chính sách với các chuyến năm 2025 có mức phí bằng 0.")
    add_bullet(doc, f"Tỷ lệ khuyết số hành khách tăng nhanh gắn với Flex Fare: Có {fmt_int(total_missing_pax)} chuyến hợp lệ ({fmt_dec(total_missing_pct)}%) bị khuyết passenger_count, tăng từ {fmt_dec(br01_2024['missing_passenger_pct'])}% năm 2024 lên {fmt_dec(br01_2025['missing_passenger_pct'])}% năm 2025 (Hình 1.2), trùng khớp gần như hoàn toàn với phương thức payment_type = 0. Do đó bảng Fact giữ nguyên NULL, gom vào nhóm riêng (missing) và luôn báo cáo song song tỷ lệ khuyết khách.")
    add_bullet(doc, f"Ba nhóm lỗi vật lý cần cách ly cứng: Gồm 59 chuyến có thời điểm đón nằm ngoài khoảng 2024 đến 2025, 3.810 chuyến có thời điểm trả trước thời điểm đón (dropoff < pickup) và 5 bản ghi dư trùng lặp toàn bộ các cột nguồn, tổng cộng {fmt_int(step3a['stage_quarantine_rows'])} dòng ({fmt_dec(100.0 - clean_rate_pct, 4)}%).")
    add_bullet(doc, "Giao dịch giá trị âm và nhiễu GPS: Có 1.594.801 chuyến ghi nhận total_amount <= 0 USD (hoàn tiền, hủy chuyến, tranh chấp) được giữ lại trong kho để đối soát khớp doanh thu thực (Net Revenue) với nguồn. Đồng thời, nhiễu GPS tạo ra 4.483 chuyến có cự ly trên 100 dặm (cao nhất gần 398.608 dặm) và 26.943 chuyến tốc độ trên 80 mph, vì vậy hệ thống bổ sung cờ lọc is_speed_eligible cho mọi phép tính vận tốc và cự ly bình quân sạch.")
    add_bullet(doc, "Chênh lệch vùng bản đồ 265 so với 263 và chuyến vắt qua năm 2026: Có 249.001 lượt đón và 694.469 lượt trả rơi vào hai mã 264 và 265 không có đa giác hình học; ngoài ra có 774 chuyến đón cuối ngày 31/12/2025 nhưng trả khách đầu tháng 01/2026, buộc bảng lịch Dim_Date ở tầng DDS phải mở rộng đến hết ngày 31/01/2026 để giữ toàn vẹn khóa ngoại.")

    add_h(doc, "1.4. Hệ thống 13 Yêu cầu Nghiệp vụ và Ma trận Định nghĩa KPI", 2)
    add_body(
        doc,
        "Để bảo đảm mọi con số giữa truy vấn DuckDB SQL, mô hình dbt và 96 chỉ số DAX trên Power BI luôn thống nhất "
        "một cách tính duy nhất, 13 yêu cầu nghiệp vụ (gồm 8 yêu cầu cơ bản BR-01 đến BR-08 và 5 yêu cầu nâng cao "
        "AR-01 đến AR-05) được chuẩn hóa thành Ma trận KPI kèm mức chi tiết bản ghi (Grain) tại Bảng 1.2."
    )
    add_table(
        doc,
        ["Mã YC", "Chỉ tiêu (KPI) chính", "Công thức chuẩn (DuckDB SQL / DAX)", "Mức chi tiết bản ghi (Grain)", "Hành động quản trị hỗ trợ"],
        [
            ["BR-01", "Số chuyến, Hành khách ghi nhận, Tỷ lệ khuyết khách", "COUNT(*); SUM(passenger_count) FILTER (>=0); COUNT(NULL)/COUNT(*)", "Ngày → Tháng → Quý → Năm (Dim_Date)", "Điều phối đội xe theo mùa vụ và kiểm soát tỷ lệ thiếu thông tin hành khách."],
            ["BR-02", "Doanh thu Net theo giờ, ngày, khu vực và 4 hãng TPEP", "SUM(total_amount_usd); tỷ trọng theo hãng và khu vực", "Giờ / Ngày / Tháng x Quận / Vùng x Nhà cung cấp", "Phân bổ ca lái theo khung giờ vàng và theo dõi thị phần 4 nhà cung cấp."],
            ["BR-03", "Tỷ trọng Hình thức thanh toán", "Trip_Count(PaymentType) / Total_Trips_In_Scope", "Tháng x Quận x Hình thức thanh toán", "Theo dõi xu hướng thanh toán không tiền mặt và tốc độ tăng của Flex Fare."],
            ["BR-04", "Lượt Đón (Pickup) và Lượt Trả (Dropoff)", "COUNT(*) theo cặp Role-playing (PickupDate/Time) và (DropoffDate/Time)", "Thứ x 5 Khung giờ x 24 Giờ (Ngày thường/Cuối tuần)", "Bố trí điểm tập kết xe rỗng tại các khung giờ chênh lệch giữa đón và trả."],
            ["BR-05", "Sản lượng theo Nhóm khách, Biểu giá & Cự ly sạch", "COUNT(*); SUM(clean_distance)/SUM(clean_distance_trips)", "Nhóm khách x Biểu giá x 6 Mức cự ly", "Đánh giá cơ cấu nhu cầu theo quy mô nhóm khách và độ dài hành trình."],
            ["BR-06", "Phân bố hoạt động và doanh thu theo khu vực đón/trả", "SUM(total_amount_usd), COUNT(*) theo Quận và 265 Khu vực", "Quận / Khu vực (265 LocationID) x Tháng", "Phân vùng trọng điểm vận hành giữa nội đô Manhattan và cụm sân bay Queens."],
            ["BR-07", "Xếp hạng Top N tuyến đường phổ biến nhất", "DENSE_RANK() OVER (ORDER BY Route_Trip_Count DESC) kèm #LocationID", "Cặp có hướng (PickupLocationID → DropoffLocationID) x Tháng", "Nhận diện các hành lang có mật độ lưu thông cao để ưu tiên điều phối."],
            ["BR-08", "Tổng doanh thu thực (Net), doanh thu gộp (Gross) và RPT", "SUM(total_amount_usd); SUM(...) FILTER (>0); SUM(total)/COUNT(*)", "Toàn hệ thống / Năm / Tháng / Quận / Hãng", "Đo lường hiệu quả tài chính tổng thể và doanh thu bình quân mỗi chuyến."],
            ["AR-01", "Tip % Gia quyền (Thẻ), Trung vị Tip % & Tốc độ Gia quyền", "100xSUM(tip)/SUM(fare) (is_tip_eligible); PERCENTILE_CONT(0.5); SUM(dist)/(SUM(sec)/3600)", "Biểu giá cước x Quận x Tháng", "Đánh giá chất lượng dịch vụ và loại bỏ sai lệch từ ngoại lệ cước nhỏ."],
            ["AR-02", "Phân rã biến động Doanh thu Tháng 5 sang Tháng 6", "Delta_R = (N6-N5)xRPT5 + N5x(RPT6-RPT5) + (N6-N5)x(RPT6-RPT5)", "So sánh Tháng 5 và Tháng 6 cùng năm (2024, 2025) theo Quận", "Tách rõ tác động số ngày lịch (31 so với 30), sản lượng và đơn giá."],
            ["AR-03", "Phân rã Cấu phần RPT & Tác động Phí CBD 2025", "SUM(component_i) / Trip_Count (Cước gốc, Tip, CBD, Tắc nghẽn NYS, Cầu đường, Khác)", "Năm (2024 so với 2025) và chu kỳ Tháng", "Định lượng đóng góp của phí CBD và tác động pha loãng từ Flex Fare."],
            ["AR-04", "Tăng trưởng MoM % và YoY % (Chuyến & Doanh thu)", "(Current - Prev) / NULLIF(Prev, 0) (kỳ chưa có gốc hiển thị dấu -)", "Chuỗi 24 tháng (2024-01 đến 2025-12)", "Theo dõi đà tăng trưởng thực tế khi loại trừ yếu tố mùa vụ tháng và năm."],
            ["AR-05", "Mật độ Không gian GIS 263 vùng, Ma trận Quận x Tháng, 24h", "Tổng lượt Đón/Trả theo LocationID kèm thẻ kiểm soát vùng 264/265", "263 vùng đa giác WGS84 + 2 vùng ngoài bản đồ", "Nhận diện điểm nóng không gian theo vai trò Đón/Trả mà vẫn khớp đối soát 100%."],
        ],
        [1.4, 3.0, 4.1, 3.4, 4.0],
        "Bảng 1.2. Ma trận chuẩn hóa KPI, công thức tính, mức chi tiết bản ghi và ý nghĩa quản trị cho 13 yêu cầu nghiệp vụ",
        font_size=9.4,
        center_cols={0},
    )

    # ==========================================================================
    # CHƯƠNG 2. KIẾN TRÚC HỆ THỐNG 4 TẦNG, CÔNG NGHỆ VÀ THIẾT KẾ KHO DỮ LIỆU
    # ==========================================================================
    add_h(doc, "Chương 2. Kiến trúc Hệ thống 4 Tầng, Công nghệ và Thiết kế Kho Dữ liệu", 1, page_break_before=True)

    add_h(doc, "2.1. Kiến trúc Tổng thể 4 Tầng (Source → Staging → DDS → OLAP → BI/AI)", 2)
    add_body(
        doc,
        "Hệ thống được xây dựng theo kiến trúc 4 tầng lưu trữ trong một tệp cơ sở dữ liệu phân tích dạng cột DuckDB "
        "duy nhất (data/duckdb/warehouse.duckdb), kết hợp nguyên lý phân tầng Staging sang DDS và quản trị siêu dữ "
        "liệu theo tài liệu của Rainardi [7]. Nhiệm vụ được phân tách rõ ràng giữa lớp điều phối luồng dữ liệu "
        "(Mage.ai), lớp biến đổi và kiểm thử mô hình (dbt-duckdb), lớp tổng hợp đa chiều (OLAP SQL), lớp trực quan "
        "hóa (Power BI Desktop) và lớp AI đối chiếu số liệu (Grounded AI), như minh họa tại Hình 2.1."
    )
    add_figure(
        doc,
        FIG_P2_DIR / "01_architecture_duckdb_dbt_mage.png",
        "Hình 2.1. Kiến trúc tổng thể 4 tầng của hệ thống Kho dữ liệu NYC Yellow Taxi (DuckDB, dbt, Mage.ai, OLAP và Power BI)",
        max_width_cm=15.5,
        max_height_cm=11.0,
    )
    add_body(
        doc,
        f"Vì DuckDB chỉ cho phép một tiến trình ghi duy nhất tại một thời điểm (cơ chế Single-Writer Lock [3]), hệ "
        f"thống không để Power BI hay ứng dụng web kết nối trực tiếp vào warehouse.duckdb. Thay vào đó, bước cuối của "
        f"ETL xuất nguyên tử {len(step8['exported_files'])} tệp trung gian vào thư mục data/exports/parquet/ (20 tệp "
        f"Parquet nén ZSTD và 2 tệp bản đồ GeoJSON/TopoJSON). Cách tách lớp này giúp ETL chạy độc lập không bị khóa "
        f"tệp, đồng thời Power BI đọc các bảng đã tổng hợp sẵn nên tốc độ lọc chéo đạt dưới 1 giây."
    )

    add_h(doc, "2.2. Bảng Công nghệ, Phiên bản Cố định và Lựa chọn Thư viện Xử lý GIS", 2)
    add_body(
        doc,
        "Nhằm tránh lỗi lệch định dạng tệp cơ sở dữ liệu giữa các máy thành viên (Windows, macOS, Docker), toàn bộ "
        "thư viện cốt lõi được cố định phiên bản trong requirements.txt và docker/Dockerfile như tổng hợp tại Bảng 2.1."
    )
    add_table(
        doc,
        ["Thành phần kiến trúc", "Công nghệ và Phiên bản cố định", "Vai trò kỹ thuật trong hệ thống"],
        [
            ["Môi trường thực thi", "Python 3.11.x (kiểm thử thực tế trên Python 3.11.9 và 3.11.15)", "Môi trường chạy thống nhất giữa .venv cục bộ và Docker Image (python:3.11-slim)."],
            ["Hệ quản trị Kho dữ liệu", "duckdb==2.0.1", "Cơ sở dữ liệu phân tích dạng cột hỗ trợ xử lý vector hóa SIMD và tràn đĩa temp_directory chống tràn RAM."],
            ["Biến đổi & Kiểm thử mô hình", "dbt-core==1.10.3, dbt-duckdb==1.11.1", "Xây dựng 15 mô hình (dds và olap), 1 snapshot SCD Type 2, 98 bài kiểm thử tự động và danh mục dữ liệu dbt docs."],
            ["Điều phối đường ống ETL", "mage-ai==0.9.79 (giao diện chụp trên 0.9.81)", "Điều phối DAG 9 bước tuần tự (nyc_taxi_dw_pipeline), chạy thủ công @once và lập lịch tự động CRON."],
            ["Xử lý bảng & Parquet", "pandas==2.3.3, pyarrow==19.0.1+", "Trao đổi siêu dữ liệu với Mage.ai và kiểm tra cấu trúc tệp Parquet (không nạp 90 triệu dòng vào RAM)."],
            ["Xử lý Không gian GIS", "pyshp==3.1.13, pyproj==3.7.2, shapely==2.2.0", "Đọc trực tiếp Shapefile ngoại tuyến, chuyển tọa độ EPSG:2263 sang EPSG:4326, tính tâm hình học và xuất GeoJSON/TopoJSON."],
            ["Trực quan hóa BI", "Power BI Desktop (PBIP v4.2 TMDL + v4.0 PBIR)", "Mô hình ngữ nghĩa 20 bảng, 21 quan hệ, 96 chỉ số DAX tiếng Việt và 7 trang báo cáo (81 biểu đồ) có Drill-through."],
            ["Lớp AI & Dự báo ML", "google-genai (gemini-3.5-flash-lite), streamlit, scikit-learn==1.7.2", "Sinh 18/18 tóm tắt điều hành trực tiếp, chạy Streamlit AI Copilot không khóa DB kèm JSON đối chiếu và dự báo Ridge + IsolationForest."],
            ["Đóng gói môi trường", "Docker Desktop + Compose (docker-compose.yml)", "Đóng gói đồng bộ môi trường Mage.ai (localhost:6789) và dbt CLI cho toàn nhóm."],
        ],
        [3.6, 5.1, 7.2],
        "Bảng 2.1. Danh mục công nghệ, phiên bản cố định và vai trò kỹ thuật trong hệ thống",
        font_size=10.0,
    )
    add_body(
        doc,
        "Trong thiết kế ban đầu, nhóm dự kiến dùng extension spatial của DuckDB (INSTALL spatial; ST_Read). Tuy nhiên "
        "khi kiểm thử thực tế, việc tải extension trực tuyến phụ thuộc mạng và hệ điều hành, dễ gây lỗi khi chạy ngoại "
        "tuyến. Nhóm đã chuẩn hóa sang bộ thư viện Python địa không gian thuần pyshp, pyproj và shapely trong "
        "etl/mage_taxi/utils/etl_helpers.py: pyshp đọc trực tiếp Shapefile ngoại tuyến; pyproj chuyển đổi chính xác hệ "
        "tọa độ EPSG:2263 sang WGS84 (EPSG:4326); shapely tính tâm hình học thực (centroid, tự chuyển sang "
        "representative_point() nếu tâm rơi ngoài đa giác lõm) cho đủ 263 khu vực thay vì lấy trung bình hộp bao dễ "
        "lệch ra mặt nước, đồng thời rút gọn đường biên (tolerance = 0,0002) xuất taxi_zones_wgs84.topojson nhẹ 224,4 KB.",
        bold_prefix="Lý do chuyển sang xử lý GIS ngoại tuyến:",
    )

    add_h(doc, "2.3. Thiết kế Mô hình Star Schema DDS và Cơ chế SCD Type 2", 2)
    add_body(
        doc,
        "Theo phương pháp luận mô hình hóa đa chiều của Kimball và Ross [1], tầng DDS (schema: dds) tổ chức thành "
        "lược đồ hình sao (Hình 2.2) gồm bảng Fact trung tâm (dds.Fact_Taxi_Trip) liên kết với 7 bảng Dimension dùng "
        "chung qua 10 khóa ngoại NOT NULL. Ba bảng Dim_Date, Dim_Time và Dim_Location đóng vai trò chiều đa vai "
        "(Role-Playing Dimensions), nghĩa là một bảng chiều duy nhất được tham chiếu hai lần từ bảng Fact để phân biệt "
        "rõ thời điểm/địa điểm Đón khách (Pickup) với Trả khách (Dropoff)."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_dds_star_schema_bw.png",
        "Hình 2.2. Lược đồ hình sao Star Schema tầng dds gồm bảng Fact_Taxi_Trip và 7 bảng Dimension dùng chung (ký hiệu Crow's Foot)",
        max_width_cm=15.0,
        max_height_cm=15.8,
    )
    add_body(
        doc,
        "Tầng DDS áp dụng ba nguyên tắc kỹ thuật nhằm bảo toàn số liệu khi tổng hợp. Thứ nhất, cả 7 bảng Dimension đều "
        "chứa dòng mặc định Key = -1 (Unknown) để mọi khóa ngoại khuyết hoặc lạ ở Staging được ánh xạ qua "
        "COALESCE(..., -1), bảo đảm phép INNER JOIN không làm rớt bất kỳ bản ghi doanh thu nào. Thứ hai, khóa vị trí "
        "cố định theo LocationKey = LocationID để không bị trôi khóa khi mở rộng danh mục; song song với bảng hiện "
        "hành dds.Dim_Location (SCD Type 1), hệ thống thiết lập dbt snapshot SCD Type 2 tại "
        "etl/dbt_taxi/snapshots/snap_dim_location.sql (strategy = 'check', unique_key = 'location_id', theo dõi "
        "borough, zone và service_zone) tự động lưu vết lịch sử thay đổi bằng cặp cột dbt_valid_from và dbt_valid_to. "
        "Thứ ba, các trường tiền tệ, cự ly, tốc độ dùng kiểu DOUBLE và passenger_count dùng BIGINT nhằm tránh lỗi tràn "
        "số học khi gặp nhiễu GPS."
    )

    add_table(
        doc,
        ["Bảng tầng dds", "Khóa chính", "Số dòng", "Chiến lược dbt", "Điểm thiết kế nổi bật"],
        [
            ["dds.Dim_Date", "DateKey (INT)", "763", "Table (tự động)", "Phủ từ 2024-01-01 đến 2026-01-31 kèm sentinel -1 (giữ đủ 774 chuyến trả đầu tháng 01/2026); có cờ ngày lễ Mỹ."],
            ["dds.Dim_Time", "TimeKey (INT)", "1.441", "Table (tự động)", "Chi tiết từng phút từ 00:00 đến 23:59 kèm sentinel -1 (Hour = -1); chia 5 khung giờ TimeOfDay và cờ giờ cao điểm."],
            ["dds.Dim_Location", "LocationKey = LocationID", "266", "SCD Type 1 (Table)", "265 vùng TLC và sentinel -1; cờ HasPolygonGeometry (263 TRUE, 3 FALSE: -1, 264, 265) kèm GeometryGeoJSON."],
            ["dds.snap_dim_location", "dbt_scd_id", "265+", "SCD Type 2 (Snapshot)", "Lưu lịch sử thay đổi thuộc tính vùng (dbt_valid_from, dbt_valid_to) khi danh mục TLC cập nhật."],
            ["dds.Dim_Vendor", "VendorKey (INT)", "5", "SCD Type 1 (Table)", "Gồm 4 nhà cung cấp thực tế (CMT, VTS / Curb, Myle, Helix) và sentinel -1."],
            ["dds.Dim_PaymentType", "PaymentTypeKey (INT)", "8", "SCD Type 1 (Table)", "Tách riêng mã 0 (Flex Fare trip) với sentinel -1 (Unknown) theo từ điển TLC tháng 03/2025."],
            ["dds.Dim_RateCode", "RateCodeKey (INT)", "8", "SCD Type 1 (Table)", "Gồm mã từ 1 đến 6, mã 99 (Null/Unknown) và sentinel -1; gắn cờ IsFlatRate cho tuyến giá cố định."],
            ["dds.Dim_PassengerGroup", "PassengerGroupKey (INT)", "7", "Danh mục cố định", "Tách riêng missing (NULL), zero (0), solo (1), 2 đến 4, 5 đến 6, out_of_range (>6) và sentinel -1."],
            ["dds.Fact_Taxi_Trip", "TripKey (VARCHAR 64)", fmt_int(total_trips), "Xác định & Tái tạo", "Khóa SHA-256(source_file || '/' || source_row_number); 10 FK NOT NULL; cờ KPI và quality_flags; dựng theo thứ tự tệp tháng."],
        ],
        [3.3, 3.0, 2.0, 2.5, 5.1],
        "Bảng 2.2. Tổng hợp cấu trúc 7 bảng Dimension, 1 bảng Fact và bảng lịch sử SCD Type 2 trong tầng dds",
        font_size=9.8,
        center_cols={2},
    )

    add_h(doc, "2.4. Thiết kế Tầng OLAP Cube và Khắc phục Ngoại lệ Thống kê", 2)
    add_body(
        doc,
        "Để Power BI và các truy vấn phân tích phản hồi nhanh ở mức mili giây thay vì quét trực tiếp gần 90 triệu dòng "
        "mỗi lần lọc, tầng olap xây dựng trước 3 OLAP Cube (dùng cú pháp ROLLUP, CUBE, GROUPING SETS và GROUPING_ID()) "
        "cùng 4 bảng tổng hợp chuyên dụng (agg_*):"
    )
    olap_counts = step7["olap_counts"]
    add_bullet(doc, f"Bảng olap.cube_trip_revenue ({fmt_int(olap_counts['cube_trip_revenue'])} dòng): Tổ chức theo ROLLUP(year, quarter, month) x ROLLUP(pickup_borough, (pickup_location_id, pickup_zone)) x CUBE(vendor_abbr, payment_type_name), có thêm nhóm cột cự ly sạch (clean_distance_trips, clean_distance_sum, clean_duration_minutes_sum lọc theo is_speed_eligible) để tránh nhiễu GPS.")
    add_bullet(doc, f"Bảng olap.cube_pickup_dropoff_time ({fmt_int(olap_counts['cube_pickup_dropoff_time'])} dòng): Tổng hợp song song hai vai trò Đón khách (Pickup) và Trả khách (Dropoff) theo các cấp thời gian và khung giờ, phục vụ biểu đồ 24 giờ (Ngày thường so với Cuối tuần) và ma trận Thứ x 5 khung giờ.")
    add_bullet(doc, f"Bảng olap.cube_passenger_rate ({fmt_int(olap_counts['cube_passenger_rate'])} dòng): Tổ chức theo ROLLUP(year, month) x ROLLUP(pickup_borough) x CUBE(passenger_group_name, rate_code_name, trip_distance_bucket), lưu sẵn 4 thành phần cộng tính (tip_eligible_tip_sum, tip_eligible_fare_sum, speed_eligible_distance_sum, speed_eligible_duration_sec_sum) để tính chính xác Tip % gia quyền và Tốc độ gia quyền ở mọi cấp độ cuộn tổng hoặc khoan sâu.")
    add_bullet(doc, f"Bốn bảng tổng hợp chuyên dụng: agg_revenue_daily_borough_vendor ({fmt_int(olap_counts['agg_revenue_daily_borough_vendor'])} dòng, có recorded_passengers phục vụ theo dõi theo ngày trên dim_date), agg_revenue_location_vendor_hourly ({fmt_int(olap_counts['agg_revenue_location_vendor_hourly'])} dòng phục vụ doanh thu theo giờ), agg_routes_monthly ({fmt_int(olap_counts['agg_routes_monthly'])} dòng cho xếp hạng Top 15 tuyến động) và agg_zone_spatial ({fmt_int(olap_counts['agg_zone_spatial'])} dòng kèm tâm hình học Shapely cho bản đồ GIS).")

    add_h(doc, "2.5. So sánh Ba Phương án Khôi phục Dữ liệu (Recovery) giữa Staging và Fact", 2)
    add_body(
        doc,
        "Trong vận hành thực tế, sự cố gián đoạn giữa chừng, thay đổi tệp nguồn hoặc thay đổi cấu hình lọc có thể gây "
        "lệch giữa các tầng dữ liệu. Bảng 2.3 so sánh 3 cơ chế khôi phục dữ liệu và cách hệ thống kết hợp đồng thời "
        "cả ba lớp bảo vệ này."
    )
    add_table(
        doc,
        ["Tiêu chí so sánh", "Phương án 1: Dựng lại toàn phần (Full Rebuild dbt)", "Phương án 2: Nạp tăng dần theo tệp (Staging Incremental)", "Phương án 3: Hoàn tác giao dịch + Watermark (Atomic Rollback)"],
        [
            ["Cơ chế hoạt động", "Dựng lại toàn bộ dds.Dim_*, Fact_Taxi_Trip và olap.* từ stage.* theo đúng thứ tự DAG của dbt và ghi mốc vào etl.dds_checkpoint.", "So sánh mã băm SHA-256 và load_config với lần nạp thành công gần nhất của tệp trong etl.batch_run; chỉ nạp lại tệp thay đổi.", "Bao bọc từng tệp nạp trong BEGIN / COMMIT / ROLLBACK; nếu lỗi thì hoàn tác toàn bộ thay đổi ở stage.*, giữ nguyên LSET/CET và ghi FAILED."],
            ["Thời gian khôi phục (RTO)", "Trung bình (khoảng 2 đến 4 phút cho 89,89 triệu dòng trên DuckDB).", "Nhanh (khoảng 8 đến 15 giây cho 1 tệp tháng thay đổi; bỏ qua 24 tệp không đổi trong 0,07 giây).", "Tức thì ở tầng Staging, không để lại dữ liệu dở dang."],
            ["Độ an toàn khóa ngoại và đối soát", "Rất cao vì mọi khóa ngoại và tổng hợp OLAP được tính mới đồng bộ theo danh mục hiện hành.", "Cao nhờ khóa TripKey bất biến (file_row_number=true) và theo dõi đúng lần nạp gần nhất của từng tệp (xử lý được cả kịch bản quay lại A → B → A).", "Cao đối với sự cố giữa chừng, giữ nguyên cân bằng giữa valid và quarantine."],
            ["Chi phí tài nguyên đĩa", "Tạm thời cần 15 đến 20 GB vùng đệm tràn đĩa (tmp/duckdb_spill).", "Thấp vì chỉ xử lý lại đúng tệp bị thay đổi.", "Rất thấp nhờ cơ chế ghi nhật ký giao dịch nguyên tử của DuckDB."],
            ["Vai trò trong NYC-Taxi-BI", "Áp dụng cho tầng DDS và OLAP sau khi Staging ổn định.", "Cơ chế nạp chính của tầng Staging (load_stage_trips.py, hỗ trợ chế độ nạp lại cưỡng bức).", "Lớp bảo vệ bắt buộc tích hợp trong mọi bước nạp dữ liệu tầng stage."],
        ],
        [2.9, 4.3, 4.4, 4.3],
        "Bảng 2.3. So sánh 3 phương án khôi phục dữ liệu (Recovery) giữa Staging, Dimension và Fact",
        font_size=9.6,
    )

    # ==========================================================================
    # CHƯƠNG 3. TRIỂN KHAI PIPELINE ETL TỰ ĐỘNG, KIỂM TOÁN DQ VÀ KIỂM THỬ
    # ==========================================================================
    add_h(doc, "Chương 3. Triển khai Pipeline ETL Tự động, Kiểm toán Chất lượng Dữ liệu và Kiểm thử", 1, page_break_before=True)

    add_h(doc, "3.1. Điều phối Pipeline 9 Bước Tuần tự trên Mage.ai, Cơ chế Nạp Tăng dần và Lịch CRON", 2)
    add_body(
        doc,
        "Pipeline điều phối trung tâm nyc_taxi_dw_pipeline chạy trên nền tảng Mage.ai [6] (thư mục etl/mage_taxi/), "
        "gồm 9 khối thực thi tuần tự nghiêm ngặt (cấu hình concurrency_config.block_run_limit = 1 và "
        "run_pipeline_in_one_process = true trong metadata.yaml) nhằm tránh xung đột khóa ghi đơn của DuckDB. Đồ thị "
        "DAG thực tế trên giao diện Mage.ai được thể hiện tại Hình 3.1."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_01_mage_dag.png",
        "Hình 3.1. Đồ thị DAG 9 bước tuần tự của pipeline nyc_taxi_dw_pipeline trên giao diện Mage.ai UI",
        max_width_cm=12.4,
        max_height_cm=12.4,
    )
    add_body(
        doc,
        "Về phạm vi nạp tăng dần, hệ thống áp dụng cơ chế nạp tăng dần (Incremental Load) tại tầng Staging (Bước 3 và "
        "Bước 4) để không phải đọc lại hàng chục tệp Parquet cũ chưa thay đổi; sau đó tầng DDS (Bước 5 và Bước 6) cùng "
        "tầng OLAP (Bước 8) được dựng lại đầy đủ bằng dbt nhằm bảo đảm mọi khóa ngoại, cờ chất lượng và bảng tổng hợp "
        "luôn đồng nhất, đồng thời lưu mốc hoàn tất vào bảng etl.dds_checkpoint. Chi tiết 9 bước thực thi gồm:"
    )
    add_bullet(doc, "Bước 1 (init_duckdb - Custom): Khởi tạo tệp warehouse.duckdb, 4 schema (etl, stage, dds, olap), các bảng siêu dữ liệu (etl.metadata, etl.batch_run, etl.dds_checkpoint) và nạp sẵn 10 quy tắc chất lượng động vào bảng etl.dq_rules.")
    add_bullet(doc, "Bước 2 (get_lset_cet - Data Loader): Đọc mốc thời gian chiết xuất LSET/CET từ etl.metadata, quét danh mục tệp nguồn, tính mã băm SHA-256 và đối chiếu với lần nạp thành công gần nhất cùng chữ ký cấu hình nạp load_config. Nếu có tệp tháng nằm ngoài phạm vi SCOPE_START_DATE/SCOPE_END_DATE, pipeline dừng ngay kèm danh sách tệp thay vì âm thầm cách ly toàn bộ.")
    add_bullet(doc, f"Bước 3 (load_stage_trips - Data Loader): Nạp từng tệp qua DuckDB SQL read_parquet(..., file_row_number=true) trong giao dịch nguyên tử; tự động bỏ qua tệp chưa đổi (khi chạy lại lượt 2, bước này bỏ qua 24/24 tệp chỉ trong {fmt_dec(step3a_sec, 2)} giây) và ghi nhật ký kiểm toán vào etl.dq_audit_log.")
    add_bullet(doc, "Bước 4 (load_stage_zones_and_boundary - Data Loader): Nạp tuần tự 265 vùng tra cứu CSV và 263 đa giác đã chuyển tọa độ từ EPSG:2263 sang EPSG:4326 bằng pyshp, pyproj và shapely vào tầng Staging.")
    add_bullet(doc, "Bước 5 (run_dbt_dds_dims - Transformer): Dựng lại 7 bảng Dimension và chạy lệnh dbt snapshot để cập nhật bảng lịch sử SCD Type 2 dds.snap_dim_location.")
    add_bullet(doc, "Bước 6 (run_dbt_dds_fact - Transformer): Dựng lại bảng dds.Fact_Taxi_Trip, kiểm tra điều kiện bảo toàn động fact_rows == stage_valid_rows (không gán cứng con số cố định).")
    add_bullet(doc, "Bước 7 (run_quality_reconcile_gate - Transformer): Cổng chặn lỗi sớm (Fail-fast Gate) thực thi 63 bài kiểm thử dbt tầng DDS và 26 kiểm tra toàn vẹn (verify_dds_integrity.sql), ghi mốc etl.dds_checkpoint khi đạt rồi mới cho phép dựng tầng OLAP.")
    add_bullet(doc, f"Bước 8 (run_dbt_olap_cubes - Transformer): Dựng lại 7 bảng OLAP Cube/Agg, chạy 35 bài kiểm thử dbt tầng OLAP và xác nhận {reconcile_count}/{reconcile_count} luật đối soát tài chính từ R01 đến R16.")
    add_bullet(doc, f"Bước 9 (export_parquet_for_powerbi - Data Exporter): Xuất nguyên tử đủ {len(step8['exported_files'])} tệp (20 tệp Parquet ZSTD và 2 tệp bản đồ GIS), đồng bộ lớp AI (18/18 tóm tắt gemini_api) và đóng sạch kết nối DuckDB.")

    add_body(
        doc,
        "Để vận hành cập nhật dữ liệu định kỳ mà không cần can thiệp thủ công, hệ thống thiết lập hai cơ chế kích "
        "hoạt (Trigger) trực tiếp trên giao diện Mage.ai như minh họa tại Hình 3.2."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_02_mage_triggers.png",
        "Hình 3.2. Cấu hình 2 Trigger và kết quả thực thi thành công 9/9 khối trên giao diện Mage.ai UI (manual_full_load_once completed trong 06:19,21 và monthly_tlc_incremental_refresh CRON 0 2 5 * * Active)",
        max_width_cm=15.5,
        max_height_cm=6.2,
    )
    add_body(
        doc,
        "Hai trigger này được đồng bộ với tệp cấu hình triggers.yaml trong mã nguồn: trigger thủ công "
        "manual_full_load_once (@once) đã chạy thực tế trên Mage.ai UI đạt 9/9 khối hoàn tất (Done trong 00:06:19,21, "
        "cột Runs hiển thị 1 và trạng thái completed màu xanh), còn trigger định kỳ "
        "monthly_tlc_incremental_refresh (lịch CRON 0 2 5 * *, trạng thái Active) tự động chạy vào 02:00 sáng ngày "
        "mùng 5 hàng tháng bám sát lịch công bố tệp mới của NYC TLC. Song song với việc chạy trên Mage UI và lệnh "
        "mage run, tệp bằng chứng JSON kiểm định được sinh từ etl/python/run_phase3_etl.py gọi trực tiếp cùng 9 hàm "
        "block. Khi nạp dữ liệu từ năm 2026, cần tăng SCOPE_END_DATE (bảng Dim_Date tự kéo dài theo) và mở rộng bộ "
        "lọc năm ở tầng Power BI."
    )

    add_h(doc, "3.2. Hệ thống Quy tắc Động etl.dq_rules và Kiểm toán Theo Mức độ Nghiêm trọng từ 1 đến 5", 2)
    add_body(
        doc,
        "Thay vì viết cứng các ngưỡng kiểm tra rải rác trong mã nguồn, hệ thống tập trung toàn bộ 10 quy tắc chất lượng "
        "dữ liệu vào bảng tham số động etl.dq_rules chia làm 3 nhóm (R là cách ly cứng, A là ngoại lệ vận hành và F là "
        "tài chính/trường thiếu), gắn thang mức độ nghiêm trọng từ mức 1 đến mức 5. Khi nạp từng tệp tháng (24 tệp x 10 "
        "quy tắc = 240 bản ghi kiểm toán), kết quả được ghi tự động vào bảng etl.dq_audit_log tách thành hai nhánh: "
        "nhánh REJECT (mức 4 đến 5, cách ly không đưa vào kho) và nhánh SUSPECT (mức 1 đến 3, giữ nguyên trong Fact "
        "kèm cờ cảnh báo để không làm lệch tổng doanh thu thực), như tổng hợp tại Bảng 3.1."
    )

    dq_desc = {
        "R01_OUTSIDE_SCOPE": "Thời điểm đón ngoài phạm vi [2024-01-01, 2026-01-01) hoặc NULL",
        "R02_DROPOFF_BEFORE_PICKUP": "Thời điểm trả nhỏ hơn thời điểm đón (dropoff < pickup) hoặc NULL",
        "R03_EXACT_DUPLICATE": "Bản ghi dư trùng khớp 100% trên toàn bộ trường nguồn",
        "A01_SPEED_OVER_80_MPH": "Tốc độ suy dẫn vượt ngưỡng > 80 mph (nhiễu đồng hồ/GPS)",
        "A02_EXTREME_DISTANCE": "Quãng đường trip_distance > 100 dặm (ngoại lệ cực đoan)",
        "A03_NON_POSITIVE_DISTANCE": "Quãng đường trip_distance <= 0 dặm",
        "F01_NON_POSITIVE_TOTAL": "Tổng tiền total_amount <= 0 USD (hoàn tiền, hủy chuyến, tranh chấp)",
        "F02_ZERO_PASSENGER": "Ghi nhận số hành khách passenger_count = 0",
        "F03_MISSING_PASSENGER": "Khuyết số hành khách passenger_count IS NULL (chủ yếu Flex Fare)",
        "F04_EXTREME_TOTAL": "Tổng tiền total_amount > 10.000 USD (lỗi ghi nhận giá trị)",
    }
    dq_order = [
        "R01_OUTSIDE_SCOPE", "R02_DROPOFF_BEFORE_PICKUP", "R03_EXACT_DUPLICATE",
        "A01_SPEED_OVER_80_MPH", "A02_EXTREME_DISTANCE", "A03_NON_POSITIVE_DISTANCE",
        "F01_NON_POSITIVE_TOTAL", "F02_ZERO_PASSENGER", "F03_MISSING_PASSENGER", "F04_EXTREME_TOTAL",
    ]
    dq_by_code = {x["rule_code"]: x for x in an["dq_audit_summary"]}
    dq_table_rows = []
    reject_sum = 0
    suspect_sum = 0
    for code in dq_order[:3]:
        r = dq_by_code[code]
        reject_sum += r["total_affected_rows"]
        dq_table_rows.append([
            code, r["rule_group"], str(r["severity_level"]), r["action"],
            dq_desc[code], fmt_int(r["total_affected_rows"]), fmt_pct(r["affected_pct"], 4)
        ])
    dq_table_rows.append([
        "Tổng nhánh Cách ly cứng (stage.quarantine_tripdata)", "R", "4 đến 5", "REJECT",
        "Không nạp vào DDS; lưu nguyên bản phục vụ đối soát và kiểm toán",
        fmt_int(reject_sum), fmt_pct(100.0 * reject_sum / raw_total_rows, 4)
    ])
    for code in dq_order[3:]:
        r = dq_by_code[code]
        suspect_sum += r["total_affected_rows"]
        dq_table_rows.append([
            code, r["rule_group"], str(r["severity_level"]), r["action"],
            dq_desc[code], fmt_int(r["total_affected_rows"]), fmt_pct(r["affected_pct"], 4)
        ])
    dq_table_rows.append([
        "Tổng lượt gắn cờ nghi ngờ (7 quy tắc SUSPECT)", "A, F", "1 đến 3", "SUSPECT",
        "Giữ nguyên trong Fact để bảo toàn doanh thu Net, gắn cờ quality_flags",
        fmt_int(suspect_sum), "Đa cờ/dòng"
    ])
    add_table(
        doc,
        ["Mã quy tắc (rule_code)", "Nhóm", "Mức", "Hành động", "Điều kiện phát hiện", "Số dòng thực đo", "Tỷ lệ (%)"],
        dq_table_rows,
        [3.4, 1.4, 1.3, 1.8, 4.1, 2.2, 1.7],
        f"Bảng 3.1. Danh mục 10 quy tắc động (etl.dq_rules) và kết quả kiểm toán thực đo trên {fmt_int(raw_total_rows)} bản ghi",
        font_size=9.3,
        center_cols={1, 2, 3, 6},
        right_cols={5},
        bold_rows=None,
    )
    add_body(
        doc,
        f"Ghi chú: Một chuyến xe hợp lệ thuộc nhánh SUSPECT có thể mang đồng thời nhiều cờ chất lượng trong chuỗi "
        f"quality_flags (ngăn cách bởi dấu '|'), nên con số {fmt_int(suspect_sum)} lượt là tổng lượt cảnh báo theo từng "
        f"quy tắc, không cộng dồn lên số chuyến duy nhất của bảng Fact (89.888.448 chuyến). Bảng etl.dq_rules quyết định "
        f"việc bật tắt, ngưỡng và nhánh xử lý (REJECT hoặc SUSPECT) của từng quy tắc; các cờ is_speed_eligible và "
        f"is_valid_for_kpi ở tầng DDS dùng lại đúng cờ đã gắn tại Staging nên luôn đồng bộ với ngưỡng cấu hình.",
        italic=True,
    )

    ext = an["dq_extreme_total_trips"]
    add_body(
        doc,
        f"Quy tắc F04_EXTREME_TOTAL xử lý các giao dịch có giá trị phi thực tế. Phân bố đơn giá cho thấy nhóm chuyến từ "
        f"$500 đến $2.000 vẫn có trung vị khoảng $6,4 đến $6,8 mỗi dặm như chuyến đường dài thông thường, trong khi "
        f"{len(ext)} chuyến trên $10.000 có trung vị khoảng $43.800 mỗi dặm; lớn nhất là một chuyến "
        f"{fmt_usd(ext[0]['total_amount_usd'])} cho {fmt_dec(ext[0]['distance_miles'], 1)} dặm ngày 20/01/2025. "
        f"{len(ext)} chuyến này có tổng giá trị {fmt_usd(sum(x['total_amount_usd'] for x in ext))} (khoảng 0,1% doanh thu), "
        f"được giữ trong doanh thu Net để đối soát khớp với nguồn, nhưng bị loại khỏi cờ is_valid_for_kpi và khỏi dữ liệu "
        f"huấn luyện mô hình dự báo."
    )

    add_h(doc, "3.3. Tính Xác định của Khóa TripKey, Kịch bản Quay lại A → B → A và SCD Type 2", 2)
    add_body(
        doc,
        "Khi bật cấu hình preserve_insertion_order = false trên DuckDB để tiết kiệm RAM cho gần 90 triệu dòng, hàm "
        "đánh số thứ tự row_number() OVER () có thể trả về thứ tự khác nhau giữa các lần chạy đa luồng, dẫn đến lệch "
        "mã băm khóa chính. Để khắc phục, hệ thống đọc trực tiếp chỉ số dòng vật lý file_row_number của DuckDB "
        "(read_parquet(path, file_row_number=true)) để tính source_row_number = file_row_number + 1 trước khi băm "
        "SHA-256. Kết quả kiểm thử ở chế độ nạp lại cưỡng bức xác nhận 5.000/5.000 mã TripKey khớp hoàn toàn."
    )
    add_body(
        doc,
        "Bên cạnh đó, nhóm đã phát hiện và xử lý một tình huống dễ gây sai sót trong cơ chế nạp tăng dần tầng Staging: "
        "nếu chỉ so mã băm SHA-256 với toàn bộ lịch sử etl.batch_run, một tệp bị sửa từ phiên bản A sang B rồi hoàn "
        "tác quay lại phiên bản A (A → B → A) sẽ bị bỏ qua nhầm vì bản A từng xuất hiện trước đó trong khi kho đang "
        "chứa bản B. Hệ thống vì vậy chỉ so với lần nạp thành công gần nhất của từng tệp, bổ sung cột load_config (chữ ký "
        "cấu hình nạp) và tính cờ is_current khi xuất dữ liệu cho Trang 6, đồng thời tách không gian tên tệp chạy mẫu (sample_namespace) để các lượt chạy thử nghiệm "
        "không ảnh hưởng tới kho chính. Chín bài kiểm thử hồi quy tự động tại tests/phase3_regression.py xác nhận lần "
        "lượt: kịch bản thay đổi và quay lại A → B → A kèm trạng thái lỗi/thử lại và trùng lặp liên tệp; kiểm tra "
        "phiên bản và từ chối tệp thiếu cho danh mục vùng và bản đồ; cô lập sample_namespace và thay đổi tham số "
        "động etl.dq_rules ở Staging; chặn xuất AI khi thiếu dữ liệu hoặc lỗi giữa chừng; kiểm chứng "
        "cube_pickup_dropoff_time cùng cặp đối soát R15/R16 trên cả cổng SQL lẫn dbt test; mã nguồn 9 khối chạy được "
        "theo đúng cách Mage.ai nạp khối; dừng khi có tệp ngoài phạm vi; quy tắc F04 và nhánh REJECT/SUSPECT hoạt động "
        "theo bảng cấu hình; và cổng toàn vẹn phát hiện được khóa ngoại hoặc cờ KPI bị gán sai. Riêng cơ chế SCD Type 2 "
        "trên vùng LocationID = 132 (tự động đóng mốc dbt_valid_to của dòng cũ và mở dòng mới với dbt_valid_to = NULL) "
        "được kiểm chứng độc lập qua kịch bản scripts/demo_scd2_snapshot.py."
    )

    add_h(doc, f"3.4. Kết quả Kiểm thử Toàn diện (98 dbt test, 26 Toàn vẹn, {reconcile_count} Đối soát, 9 Hồi quy) và Data Catalog", 2)
    add_body(
        doc,
        f"Toàn bộ đường ống ETL, mô hình Star Schema, tầng OLAP và gói Power BI được kiểm định qua 7 lớp kiểm tra độc "
        f"lập (Bảng 3.2). Chi tiết {reconcile_count} luật đối soát giữa Staging, DDS và OLAP (gồm R15 đối soát riêng "
        f"lượt đón và R16 đối soát riêng lượt trả) được trình bày tại Bảng 3.3, còn đồ thị dòng dữ liệu Lineage Graph "
        f"trích xuất từ dbt docs serve minh họa tại Hình 3.3."
    )
    add_table(
        doc,
        ["Hạng mục kiểm chứng", "Phạm vi và Công cụ thực thi", "Kết quả thực đo", "Trạng thái"],
        [
            ["dbt Schema & Singular Tests", "etl/dbt_taxi/models/schema.yml (96 YAML test) + 2 singular test (assert_dds_integrity, assert_staging_dds_olap_reconcile)", "98 / 98 kiểm thử đạt (63 DDS và 35 OLAP, 0 lỗi)", "PASS"],
            ["Toàn vẹn DDS (T01 đến T06)", "tests/data-quality/verify_dds_integrity.sql (PK TripKey, 10 FK, 7 Sentinel -1, 3 cờ KPI kiểm hai chiều, 263 vùng đa giác, phân phối 10 FK khớp Staging)", "26 / 26 hạng mục đạt (0 dòng vi phạm)", "PASS"],
            [f"Đối soát 3 tầng (R01 đến R{reconcile_count})", "tests/reconciliation/reconcile_staging_to_dds.sql (số dòng, 5 cột tiền tệ, R15 lượt đón và R16 lượt trả)", f"{reconcile_count} / {reconcile_count} luật khớp; lệch tiền lớn nhất ${fmt_dec(max_rev_delta, 4)} (<= $0,01), R15 và R16 lệch 0", "PASS"],
            ["Kiểm thử hồi quy tự động", "tests/phase3_regression.py (kịch bản A → B → A cho chuyến/vùng/bản đồ, cô lập sample_namespace & dq_rules động Staging, chặn xuất AI thiếu ngày, R15/R16 trên SQL & dbt, khối Mage, tệp ngoài phạm vi, F04, cổng toàn vẹn)", "9 / 9 bài kiểm thử đạt (trên kho tạm độc lập)", "PASS"],
            ["Nạp tăng dần & Bất biến khóa", "Chạy liên tiếp 2 lượt run_phase3_etl.py và kiểm tra SHA-256 TripKey khi nạp lại cưỡng bức", f"Lượt 2 bỏ qua 24/24 tệp trong {fmt_dec(step3a_sec, 2)} giây; 100% TripKey bất biến", "PASS"],
            ["SCD Type 2 & Data Catalog", "scripts/demo_scd2_snapshot.py và dbt docs generate (sinh target/catalog.json và manifest.json)", "SCD2 đóng/mở phiên bản chính xác; Catalog đủ 15 models, 1 snapshot, 98 tests, 4 sources", "PASS"],
            ["Kiểm định Power BI PBIP/PBIX", "Quét tự động schema 16/16 bảng Parquet ↔ TMDL, 21 quan hệ, 96 chỉ số DAX và 81 biểu đồ trên 7 trang", "Khớp cột 100%; 0 trường lỗi, 0 tràn khung, làm mới thực tế thành công trên Power BI Desktop", "PASS"],
        ],
        [3.3, 5.4, 5.4, 1.8],
        "Bảng 3.2. Tổng hợp kết quả 7 lớp kiểm thử chất lượng, đối soát tài chính, hồi quy và kiểm định Power BI",
        font_size=9.6,
        center_cols={3},
    )

    rec_table_rows = []
    for r in reconcile_rows:
        m_low = r["metric"].lower()
        is_money = ("amount" in m_low) or ("fee" in m_low) or ("usd" in m_low)
        lv = fmt_usd(r["left_value"]) if is_money else fmt_int(r["left_value"])
        rv = fmt_usd(r["right_value"]) if is_money else fmt_int(r["right_value"])
        dv = fmt_usd(r["abs_delta"], 4) if is_money else fmt_int(r["abs_delta"])
        tv = "0" if r["tolerance"] == 0 else f"<= ${fmt_dec(r['tolerance'], 2)}"
        rec_table_rows.append([r["check_id"], r["metric"], lv, rv, dv, tv, r["status"]])
    add_table(
        doc,
        ["Mã", "Chỉ tiêu đối soát (Stage ↔ DDS ↔ OLAP)", "Giá trị nguồn (Left)", "Giá trị đích (Right)", "Độ lệch |Δ|", "Ngưỡng", "KQ"],
        rec_table_rows,
        [1.1, 5.1, 2.7, 2.7, 1.8, 1.4, 1.1],
        f"Bảng 3.3. Chi tiết kết quả thực thi {reconcile_count} luật đối soát tự động từ R01 đến R{reconcile_count} trên 89.888.448 chuyến",
        font_size=9.0,
        center_cols={0, 5, 6},
        right_cols={2, 3, 4},
    )

    add_body(
        doc,
        "Song song với bộ kiểm thử định lượng, hệ thống sinh danh mục dữ liệu (Data Catalog) và đồ thị dòng chảy "
        "phụ thuộc (Lineage Graph) trực tiếp từ công cụ dbt docs serve như minh họa tại Hình 3.3."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_03_dbt_lineage.png",
        "Hình 3.3. Đồ thị dòng dữ liệu Lineage Graph từ 4 bảng Staging qua 7 Dimensions, Fact_Taxi_Trip đến 7 bảng OLAP và kiểm thử đối soát trên dbt docs",
        max_width_cm=15.5,
        max_height_cm=10.0,
    )
    add_body(
        doc,
        "Đồ thị Lineage Graph tại Hình 3.3 thể hiện rõ chuỗi phụ thuộc có hướng từ 4 nguồn tầng Staging (tripdata, "
        "zone_lookup, zone_boundary, batch_run) đi qua 7 bảng Dimension cùng bảng trung tâm Fact_Taxi_Trip, tiếp tục "
        "phân nhánh ra 7 bảng OLAP và hội tụ về 2 bài kiểm thử đối soát cuối dòng. Nhờ đồ thị này, nhóm có thể truy "
        "vết ngay tác động khi thay đổi bất kỳ cột nguồn hay quy tắc nghiệp vụ nào."
    )

    # ==========================================================================
    # CHƯƠNG 4. KẾT QUẢ THỰC THI 5 PHÉP TOÁN OLAP VÀ PHÂN TÍCH 13 YÊU CẦU
    # ==========================================================================
    add_h(doc, "Chương 4. Kết quả Thực thi 5 Phép toán OLAP và Phân tích 13 Yêu cầu Nghiệp vụ", 1, page_break_before=True)

    add_h(doc, "4.1. Hiệu năng Thực thi 9 Truy vấn 5 Phép toán OLAP trên Các Bảng Tổng hợp Sẵn", 2)
    add_body(
        doc,
        f"Chín truy vấn đại diện cho 5 phép toán OLAP kinh điển (Roll-up, Drill-down, Slice, Dice và Pivot) cùng truy "
        f"vấn theo giờ BR-02 được thực thi trực tiếp trên 7 bảng OLAP đã tổng hợp sẵn (schema olap.*, được dựng từ "
        f"{fmt_int(total_trips)} chuyến của Fact_Taxi_Trip). Nhờ tầng tiền tổng hợp kết hợp động cơ vector hóa của "
        f"DuckDB, thời gian phản hồi của cả 9 truy vấn chỉ nằm trong khoảng {fmt_dec(min_ms)} đến {fmt_dec(max_ms)} "
        f"ms (Bảng 4.1), minh họa rõ hiệu quả tăng tốc của lớp OLAP so với việc quét thô trực tiếp gần 90 triệu dòng."
    )
    olap_meta = [
        ("1a", "ROLL-UP", "Cuộn tổng doanh thu và số chuyến từ cấp Tháng lên cấp Quý (năm 2024 đến 2025)"),
        ("1b", "ROLL-UP", "Cuộn tổng từ cấp Quý lên cấp Năm (năm 2024 so với năm 2025)"),
        ("2a", "DRILL-DOWN", "Khoan sâu từ Tháng 05/2025 xuống từng Ngày cụ thể (31 ngày)"),
        ("2b", "DRILL-DOWN", "Khoan sâu Thứ trong tuần x 5 Khung giờ cho cả Đón và Trả (BR-04)"),
        ("3", "SLICE", "Cắt lát cố định Quận = Manhattan trong suốt 24 tháng"),
        ("4a", "DICE", "Cắt khối đồng thời 4 chiều (2025, Manhattan/Queens, CMT/VTS, Credit/Cash)"),
        ("4b", "DICE (BR-02)", "Doanh thu theo Khu vực x Nhà cung cấp tại khung 08:00 sáng năm 2025"),
        ("5a", "PIVOT (DuckDB)", "Xoay bảng doanh thu Quận x 12 Tháng năm 2025 bằng cú pháp PIVOT ON"),
        ("5b", "PIVOT (ANSI SQL)", "Xoay bảng doanh thu Quận x 4 Quý năm 2025 bằng CASE WHEN chuẩn SQL"),
    ]
    olap_rows = []
    for (stt, op, desc), q in zip(olap_meta, olap_ops):
        olap_rows.append([stt, op, desc, fmt_int(q["row_count"]), fmt_dec(q["elapsed_ms"], 2)])
    add_table(
        doc,
        ["STT", "Phép toán OLAP", "Mô tả truy vấn thực thi trên tầng olap.*", "Số dòng", "Thời gian (ms)"],
        olap_rows,
        [1.2, 3.0, 7.7, 1.8, 2.2],
        "Bảng 4.1. Hiệu năng thực thi 9 truy vấn 5 phép toán OLAP trên các bảng tổng hợp sẵn (olap.*)",
        font_size=10.0,
        center_cols={0},
        right_cols={3, 4},
    )

    add_h(doc, "4.2. Phân tích Các Yêu cầu Cơ bản (BR-01 đến BR-08)", 2)
    add_body(
        doc,
        f"Về tổng quan sản lượng và doanh thu (BR-01 và BR-08), trong hai năm 2024 và 2025 hệ thống ghi nhận "
        f"{fmt_int(total_trips)} chuyến hợp lệ với tổng doanh thu thực {fmt_usd(total_net_rev)} (bình quân "
        f"{fmt_usd(overall_rpt)}/chuyến và {fmt_int(total_passengers)} hành khách được ghi nhận). Cụ thể, năm 2024 "
        f"đạt {fmt_int(br01_2024['trip_count'])} chuyến ({fmt_int(br01_2024['recorded_passengers'])} hành khách, tỷ lệ "
        f"khuyết số khách {fmt_dec(br01_2024['missing_passenger_pct'])}%, doanh thu thực "
        f"{fmt_usd(br01_2024['net_revenue_usd'])}, RPT {fmt_usd(br01_2024['avg_rev_per_trip'])}); sang năm 2025, sản "
        f"lượng tăng lên {fmt_int(br01_2025['trip_count'])} chuyến ({fmt_pct(yoy_trips, 2, signed=True)} YoY) và doanh "
        f"thu thực đạt {fmt_usd(br01_2025['net_revenue_usd'])} ({fmt_pct(yoy_rev, 2, signed=True)} YoY). Điểm đáng chú "
        f"ý là dù số chuyến tăng mạnh nhưng tổng hành khách ghi nhận giảm nhẹ còn {fmt_int(br01_2025['recorded_passengers'])} "
        f"vì tỷ lệ khuyết số khách tăng lên {fmt_dec(br01_2025['missing_passenger_pct'])}% và đơn giá bình quân RPT "
        f"điều chỉnh về {fmt_usd(br01_2025['avg_rev_per_trip'])}."
    )
    add_body(
        doc,
        "Về phân bố theo khu vực và 4 nhà cung cấp thiết bị TPEP (BR-02 và BR-06), Manhattan chiếm tỷ trọng lớn nhất "
        "về khối lượng (87,0% tổng số chuyến hai năm), trong khi Queens mang lại biên doanh thu cao nhờ hai sân bay "
        "JFK và LaGuardia ($68,21/chuyến năm 2024 và $60,33/chuyến năm 2025, gấp khoảng 2,6 đến 2,9 lần Manhattan). "
        "Brooklyn tăng gần gấp 3 lần số chuyến (từ 599.869 lên 1.766.959 chuyến, +194,6%) theo tốc độ mở rộng của "
        "Flex Fare (Bảng 4.2). Xét 4 nhà cung cấp (Bảng 4.3), VTS / Curb dẫn đầu thị phần (từ 76,40% lên 79,18%), CMT "
        "đứng thứ hai (23,60% xuống 19,68%), còn Helix mở rộng nhanh trong năm 2025 lên 535.901 chuyến (1,10%)."
    )

    b24 = {x["pickup_borough"]: x for x in an["br02_by_borough_year"] if x["year"] == 2024}
    b25 = {x["pickup_borough"]: x for x in an["br02_by_borough_year"] if x["year"] == 2025}
    borough_order = ["Manhattan", "Queens", "Brooklyn", "Bronx", "Unknown", "N/A", "EWR", "Staten Island"]
    borough_label = {
        "Manhattan": "Manhattan", "Queens": "Queens", "Brooklyn": "Brooklyn", "Bronx": "Bronx",
        "Unknown": "Unknown (mã 264)", "N/A": "Outside NYC (mã 265)", "EWR": "EWR (Sân bay Newark)", "Staten Island": "Staten Island"
    }
    t42_rows = []
    for b in borough_order:
        x4, x5 = b24[b], b25[b]
        t42_rows.append([
            borough_label[b],
            fmt_int(x4["trip_count"]), fmt_usd(x4["net_revenue_usd"]), fmt_usd(x4["avg_rev_per_trip"]),
            fmt_int(x5["trip_count"]), fmt_usd(x5["net_revenue_usd"]), fmt_usd(x5["avg_rev_per_trip"]),
        ])
    t42_rows.append([
        "Tổng cộng",
        fmt_int(br01_2024["trip_count"]), fmt_usd(br01_2024["net_revenue_usd"]), fmt_usd(br01_2024["avg_rev_per_trip"]),
        fmt_int(br01_2025["trip_count"]), fmt_usd(br01_2025["net_revenue_usd"]), fmt_usd(br01_2025["avg_rev_per_trip"]),
    ])
    add_table(
        doc,
        ["Quận đón (Borough)", "Chuyến 2024", "Doanh thu Net 2024", "RPT 2024", "Chuyến 2025", "Doanh thu Net 2025", "RPT 2025"],
        t42_rows,
        [3.1, 2.0, 2.8, 1.5, 2.0, 2.9, 1.6],
        "Bảng 4.2. So sánh sản lượng chuyến, doanh thu Net và RPT theo Quận đón năm 2024 và năm 2025 (BR-02, BR-06)",
        font_size=9.4,
        right_cols={1, 2, 3, 4, 5, 6},
        bold_rows={8},
    )

    v24 = {x["vendor_abbr"]: x for x in an["br02_by_vendor_year"] if x["year"] == 2024}
    v25 = {x["vendor_abbr"]: x for x in an["br02_by_vendor_year"] if x["year"] == 2025}
    t43_rows = []
    for v in ["VTS / Curb", "CMT", "Helix", "Myle"]:
        x4, x5 = v24[v], v25[v]
        t43_rows.append([
            v,
            fmt_int(x4["trip_count"]), fmt_pct(x4["trip_share_pct"]), fmt_usd(x4["net_revenue_usd"]),
            fmt_int(x5["trip_count"]), fmt_pct(x5["trip_share_pct"]), fmt_usd(x5["net_revenue_usd"]),
        ])
    add_table(
        doc,
        ["Nhà cung cấp (TPEP)", "Chuyến 2024", "Thị phần 2024", "Doanh thu Net 2024", "Chuyến 2025", "Thị phần 2025", "Doanh thu Net 2025"],
        t43_rows,
        [2.7, 2.1, 1.8, 2.9, 2.1, 1.7, 2.6],
        "Bảng 4.3. Thị phần sản lượng chuyến và doanh thu Net của 4 nhà cung cấp TPEP năm 2024 và năm 2025 (BR-02)",
        font_size=9.5,
        right_cols={1, 2, 3, 4, 5, 6},
    )

    add_body(
        doc,
        "Về hành vi thanh toán (BR-03), tỷ trọng Thẻ tín dụng giảm từ 73,97% (30,45 triệu chuyến năm 2024) xuống "
        "63,74% (31,05 triệu chuyến năm 2025) và Tiền mặt giảm từ 13,46% xuống 9,55%, trong khi cước linh hoạt Flex "
        "Fare (payment_type = 0) tăng gần gấp 3 lần từ 9,94% (4,09 triệu chuyến) lên 23,83% (11,61 triệu chuyến); nhóm "
        "tranh chấp tăng nhẹ từ 1,93% lên 2,25%. Đối với nhịp độ đón và trả khách (BR-04), ba khung giờ tập trung tới "
        "79,2% lưu lượng là buổi trưa từ 10h đến 16h (31,28% đón, 30,49% trả), cao điểm chiều từ 16h đến 20h (26,37% "
        "đón, 26,74% trả) và buổi tối từ 20h đến 24h (21,51% đón, 22,09% trả); khung rạng sáng từ 0h đến 6h có tỷ trọng "
        "trả khách (9,39%) cao hơn đón khách (8,61%) do nhiều chuyến xuất phát cuối đêm kết thúc sau nửa đêm."
    )
    add_body(
        doc,
        "Xét theo nhóm hành khách và cự ly (BR-05), khách đi lẻ 1 người chiếm 64,57% (58,04 triệu chuyến, RPT $27,51), "
        "tiếp đến là nhóm khuyết thông tin (17,47%, RPT $22,97) và nhóm 2 đến 4 khách (16,32%, RPT cao nhất $31,37). "
        "Theo độ dài hành trình, 67,70% chuyến xe ngắn dưới 3 dặm (từ 1 đến 3 dặm chiếm 46,86%; dưới 1 dặm chiếm "
        "20,84%), nhưng nhóm chặng dài trên 10 dặm dù chỉ chiếm 7,84% số chuyến lại đóng góp 22,79% tổng doanh thu "
        "($560,03 triệu, RPT $79,45). Với xếp hạng tuyến đường (BR-07, Bảng 4.4), 8 trong 10 tuyến đông đúc nhất nằm "
        "tại lõi Upper East Side và Midtown của Manhattan, đứng đầu là tuyến Upper East Side South (#237) → Upper East "
        "Side North (#236) với 582.155 chuyến ($8,99 triệu); tuyến nội khu JFK Airport (#132) → JFK Airport (#132) "
        "đứng hạng 9 về sản lượng nhưng có đơn giá bình quân cao nhất nhóm Top 10 ($36,12/chuyến)."
    )

    t44_rows = []
    for r in an["br06_top15_routes"][:10]:
        t44_rows.append([
            str(r["route_rank"]),
            r["route_label"].replace(" -> ", " → "),
            fmt_int(r["total_trips"]),
            fmt_usd(r["total_revenue_usd"]),
            fmt_usd(r["avg_rev_per_trip"]),
        ])
    add_table(
        doc,
        ["Hạng", "Tuyến đường có hướng (Điểm đón → Điểm trả, kèm #LocationID)", "Số chuyến", "Tổng Doanh thu Net", "RPT"],
        t44_rows,
        [1.1, 8.2, 2.1, 2.8, 1.7],
        "Bảng 4.4. Xếp hạng Top 10 tuyến đường có lưu lượng cao nhất năm 2024 đến 2025 (BR-07)",
        font_size=9.6,
        center_cols={0},
        right_cols={2, 3, 4},
    )

    add_h(doc, "4.3. Phân tích Chuyên sâu Tỷ lệ Tip và Tốc độ theo Biểu giá Cước (AR-01)", 2)
    add_body(
        doc,
        "Khi kiểm định công thức AR-01, nhóm nhận thấy cách tính trung bình cộng không trọng số (1/n) x SUM(tip_i / "
        "fare_i) rất dễ bị kéo lệch bởi ngoại lệ: chỉ một số ít cuốc Negotiated fare có cước đồng hồ từ $0,01 đến "
        "$1,00 nhưng tiền tip vài chục USD đã đẩy tỷ lệ tip trung bình lên tới 136,44%. Do đó hệ thống chuyển sang "
        "công thức Tip % gia quyền (4.1) và Tốc độ gia quyền theo thời gian (4.2) trong cube_passenger_rate.sql, đồng "
        "thời đối chiếu song song với Trung vị (PERCENTILE_CONT(0.5)) trên cả 8 biểu giá cước (Bảng 4.5)."
    )
    add_formula(doc, "Weighted Tip % = 100 x SUM(tip_amount_usd) / SUM(fare_amount_usd) (trên tập is_tip_eligible) (4.1)")
    add_formula(doc, "Weighted Speed (mph) = SUM(trip_distance_miles) / (SUM(duration_seconds) / 3600) (trên tập is_speed_eligible) (4.2)")

    t45_rows = []
    for r in an["ar01_tip_speed_by_ratecode"]:
        t45_rows.append([
            r["rate_code_name"],
            fmt_int(r["trip_count"]),
            fmt_int(r["tip_eligible_trips"]),
            fmt_pct(r["weighted_tip_pct"], 2, missing="-"),
            fmt_pct(r["median_tip_pct"], 2, missing="-"),
            fmt_pct(r["unweighted_mean_tip_pct"], 2, missing="-"),
            fmt_dec(r["weighted_speed_mph"], 2),
            fmt_dec(r["avg_distance_miles"], 2),
            fmt_usd(r["avg_rev_per_trip"], 2),
        ])
    add_table(
        doc,
        ["Biểu giá cước", "Tổng chuyến", "Mẫu Tip", "Tip % Gia quyền", "Trung vị Tip %", "Tip % TB cộng", "Tốc độ (mph)", "Cự ly (mi)", "RPT"],
        t45_rows,
        [3.1, 1.9, 1.9, 1.6, 1.5, 1.6, 1.4, 1.4, 1.5],
        "Bảng 4.5. Đối chiếu Tip % gia quyền, Trung vị, TB cộng và Tốc độ gia quyền trên 8 biểu giá cước (AR-01)",
        font_size=9.1,
        right_cols={1, 2, 3, 4, 5, 6, 7, 8},
    )
    add_body(
        doc,
        "Số liệu cho thấy các tuyến cao tốc ngoại ô và sân bay có vận tốc gia quyền gấp 2,0 đến 2,7 lần nội đô "
        "(Nassau/Westchester đạt 27,91 mph, Newark đạt 23,45 mph và JFK đạt 20,18 mph so với Standard rate 10,39 mph). "
        "Trên Standard rate, tỷ lệ tip gia quyền đạt 23,70% (trung vị 26,61% vì nút gợi ý tip trên máy quẹt thẻ tính "
        "trên tổng hóa đơn gồm cả phụ phí), còn các tuyến đường dài đơn giá cao như Negotiated fare ($78,38) và "
        "Nassau/Westchester ($123,05) có tỷ lệ tip gia quyền thấp hơn (14,94% đến 15,02%). Riêng Group ride chỉ có 7 "
        "giao dịch thẻ hợp lệ trong hai năm nên trên biểu đồ Trang 3 nhóm ẩn mẫu n = 7 để giữ tỷ lệ trục từ 0 đến 30%, "
        "còn bảng đối chiếu bên cạnh vẫn hiển thị đầy đủ cả 8 biểu giá kèm cỡ mẫu."
    )

    add_h(doc, "4.4. Phân rã Nguyên nhân Biến động Doanh thu Tháng 5 so với Tháng 6 (AR-02)", 2)
    add_body(
        doc,
        "Áp dụng công thức phân rã biến động doanh thu thành 3 thành phần gồm Hiệu ứng Sản lượng, Hiệu ứng Đơn giá "
        "(RPT) và Hiệu ứng Tương tác, Bảng 4.6 giải thích rõ vì sao doanh thu Tháng 6 đều giảm so với Tháng 5 trong cả "
        "năm 2024 lẫn năm 2025."
    )
    t46_rows = []
    for r in an["ar02_may_vs_june"]:
        t46_rows.append([
            str(r["year"]),
            fmt_int(r["may_trips"]),
            fmt_int(r["june_trips"]),
            fmt_pct(r["delta_trips_pct"], 2, signed=True),
            fmt_usd(r["delta_revenue_usd"], 2, signed=True) + f"\n({fmt_pct(r['delta_revenue_pct'], 2, signed=True)})",
            fmt_usd(r["volume_effect_usd"], 2, signed=True),
            fmt_usd(r["price_effect_usd"], 2, signed=True),
            fmt_usd(r["interaction_effect_usd"], 2, signed=True),
            fmt_pct(r["rev_per_day_pct_change"], 2, signed=True),
        ])
    add_table(
        doc,
        ["Năm", "Chuyến T5", "Chuyến T6", "Δ Chuyến", "Δ Doanh thu T5→T6", "Hiệu ứng Sản lượng", "Hiệu ứng Giá (RPT)", "Tương tác", "Δ DT/ngày"],
        t46_rows,
        [0.90, 1.65, 1.65, 1.35, 2.35, 2.25, 2.25, 1.95, 1.55],
        "Bảng 4.6. Phân rã nguyên nhân biến động doanh thu Tháng 5 sang Tháng 6 năm 2024 và năm 2025 (AR-02)",
        font_size=8.5,
        center_cols={0},
        right_cols={1, 2, 3, 4, 5, 6, 7, 8},
    )
    day = {(x["year"], x["month"], x["is_weekend"]): x for x in an["ar02_day_mix"]}
    seg = {(x["year"], x["month"], x["segment"]): x for x in an["ar02_payment_segment"]}
    ar02 = {x["year"]: x for x in an["ar02_may_vs_june"]}

    def calendar_share(year):
        """Share of the May -> June trip drop explained by the number of weekdays/weekend days alone."""
        expected = sum(day[year, 6, w]["days"] * day[year, 5, w]["trips_per_day"] for w in (False, True))
        return 100.0 * (expected - ar02[year]["may_trips"]) / ar02[year]["delta_trips"]

    def price_effect_without_extremes(year):
        rpt = {}
        for month, trips in ((5, ar02[year]["may_trips"]), (6, ar02[year]["june_trips"])):
            rows = [seg[year, month, name] for name in ("Flex Fare", "Non-Flex")]
            rpt[month] = sum(x["net_revenue_usd"] - x["extreme_total_usd"] for x in rows) / trips
        return ar02[year]["may_trips"] * (rpt[6] - rpt[5])

    def musd(value):
        return f"{'+' if value > 0 else '-'}${fmt_dec(abs(value) / 1e6)} triệu"

    add_body(
        doc,
        f"Nguyên nhân thứ nhất là lịch. Tháng 6 ít hơn Tháng 5 một ngày và cơ cấu ngày cũng khác: năm 2024, số ngày "
        f"thường giảm từ {day[2024, 5, False]['days']} xuống {day[2024, 6, False]['days']}, còn năm 2025 giảm từ "
        f"{day[2025, 5, False]['days']} xuống {day[2025, 6, False]['days']}. Nếu giữ nguyên số chuyến mỗi ngày của Tháng 5, "
        f"riêng yếu tố lịch đã giải thích {fmt_dec(calendar_share(2024), 0)}% mức giảm số chuyến năm 2024 và "
        f"{fmt_dec(calendar_share(2025), 0)}% năm 2025. Phần còn lại là nhu cầu thực giảm nhẹ: năm 2024 mỗi ngày thường gần "
        f"như không đổi ({fmt_int(day[2024, 5, False]['trips_per_day'])} so với {fmt_int(day[2024, 6, False]['trips_per_day'])} "
        f"chuyến), năm 2025 giảm từ {fmt_int(day[2025, 5, False]['trips_per_day'])} xuống "
        f"{fmt_int(day[2025, 6, False]['trips_per_day'])} chuyến. Khi chuẩn hóa theo ngày, doanh thu năm 2024 giảm 3,32% còn "
        f"năm 2025 chỉ giảm 0,89%."
    )
    add_body(
        doc,
        f"Nguyên nhân thứ hai là đơn giá, và đây là điểm khác biệt giữa hai năm. Năm 2025, hiệu ứng giá dương "
        f"{musd(ar02[2025]['price_effect_usd'])} đến từ nhóm cước linh hoạt Flex Fare: RPT của nhóm này tăng từ "
        f"{fmt_usd(seg[2025, 5, 'Flex Fare']['rpt'])} lên {fmt_usd(seg[2025, 6, 'Flex Fare']['rpt'])}, trong khi các chuyến "
        f"còn lại gần như đi ngang ({fmt_usd(seg[2025, 5, 'Non-Flex']['rpt'])} so với "
        f"{fmt_usd(seg[2025, 6, 'Non-Flex']['rpt'])}). Năm 2024, RPT giảm ở cả hai nhóm (Flex Fare từ "
        f"{fmt_usd(seg[2024, 5, 'Flex Fare']['rpt'])} xuống {fmt_usd(seg[2024, 6, 'Flex Fare']['rpt'])}, nhóm còn lại từ "
        f"{fmt_usd(seg[2024, 5, 'Non-Flex']['rpt'])} xuống {fmt_usd(seg[2024, 6, 'Non-Flex']['rpt'])}). Các giao dịch bị cờ "
        f"F04 có ảnh hưởng đáng kể đến hiệu ứng này: khi loại chúng, hiệu ứng giá năm 2024 là "
        f"{musd(price_effect_without_extremes(2024))} thay vì {musd(ar02[2024]['price_effect_usd'])}, năm 2025 là "
        f"{musd(price_effect_without_extremes(2025))} thay vì {musd(ar02[2025]['price_effect_usd'])}; chiều tác động không "
        f"đổi. Dữ liệu TLC không ghi nhận lý do Flex Fare thay đổi đơn giá, nên báo cáo dừng ở mức xác định nguồn biến động."
    )

    add_h(doc, "4.5. Động lực Doanh thu mỗi Chuyến 2024 so với 2025, Phí CBD và Bước nhảy Cuối năm (AR-03)", 2)
    c24 = next(x for x in an["ar03_rpt_components_yearly"] if x["year"] == 2024)
    c25 = next(x for x in an["ar03_rpt_components_yearly"] if x["year"] == 2025)
    sg = {(x["year"], x["segment"]): x for x in an["ar03_component_by_segment"]}
    share = {y: sg[y, "Flex Fare"]["trip_count"] / (sg[y, "Flex Fare"]["trip_count"] + sg[y, "Non-Flex"]["trip_count"]) for y in (2024, 2025)}
    gap = {y: sg[y, "Flex Fare"]["rpt"] - sg[y, "Non-Flex"]["rpt"] for y in (2024, 2025)}
    mix_effect = (share[2025] - share[2024]) * gap[2024]
    flex_effect = share[2025] * (sg[2025, "Flex Fare"]["rpt"] - sg[2024, "Flex Fare"]["rpt"])
    other_effect = (1 - share[2025]) * (sg[2025, "Non-Flex"]["rpt"] - sg[2024, "Non-Flex"]["rpt"])
    rpt_change = c25["rpt_total"] - c24["rpt_total"]
    assert abs(mix_effect + flex_effect + other_effect - rpt_change) < 0.001
    add_body(
        doc,
        f"Tính theo năm, RPT toàn thành phố giảm từ {fmt_usd(c24['rpt_total'])} xuống {fmt_usd(c25['rpt_total'])} "
        f"({fmt_usd(rpt_change, 4, signed=True)}, tương đương {fmt_pct(100 * rpt_change / c24['rpt_total'], 2, signed=True)}). "
        f"Mức thay đổi này tách được thành ba phần: tỷ trọng Flex Fare tăng từ {fmt_pct(100 * share[2024])} lên "
        f"{fmt_pct(100 * share[2025])} số chuyến, là nhóm có đơn giá thấp hơn ({fmt_usd(mix_effect, 2, signed=True)}); đơn "
        f"giá của chính Flex Fare giảm từ {fmt_usd(sg[2024, 'Flex Fare']['rpt'])} xuống "
        f"{fmt_usd(sg[2025, 'Flex Fare']['rpt'])} ({fmt_usd(flex_effect, 2, signed=True)}); và các chuyến còn lại tăng nhẹ từ "
        f"{fmt_usd(sg[2024, 'Non-Flex']['rpt'])} lên {fmt_usd(sg[2025, 'Non-Flex']['rpt'])} "
        f"({fmt_usd(other_effect, 2, signed=True)}). Phí tắc nghẽn trung tâm mới cbd_congestion_fee đóng góp bình quân "
        f"+$0,5295/chuyến (tổng {fmt_usd(cbd_total_usd)} trong năm 2025) và là khoản giữ cho RPT của nhóm này không giảm."
    )
    add_body(
        doc,
        f"Ngoài bức tranh theo năm, chuỗi theo tháng ghi nhận bước nhảy mạnh từ Tháng 11 sang Tháng 12/2025: số chuyến "
        f"chỉ tăng {fmt_pct(m_2025_12['trips_mom_pct'], 2, signed=True)} (từ {fmt_int(m_2025_11['trip_count'])} lên "
        f"{fmt_int(m_2025_12['trip_count'])} chuyến), nhưng tổng doanh thu thực tăng tới "
        f"{fmt_pct(m_2025_12['rev_mom_pct'], 2, signed=True)} (từ {fmt_usd(m_2025_11['net_revenue_usd'])} lên "
        f"{fmt_usd(m_2025_12['net_revenue_usd'])}, tăng $25,86 triệu) khi RPT bật thêm "
        f"{fmt_usd(nov_dec_rpt_diff, 2, signed=True)}/chuyến (từ {fmt_usd(m_2025_11['rpt'])} lên "
        f"{fmt_usd(m_2025_12['rpt'])}). Khi phân tách trực tiếp trên bảng Fact_Taxi_Trip, toàn bộ mức tăng này đến từ "
        f"nhóm cước linh hoạt Flex Fare: đơn giá bình quân của Flex Fare nhảy vọt từ $15,03/chuyến (Tháng 11, doanh "
        f"thu $15,24 triệu) lên $34,16/chuyến (Tháng 12, doanh thu $40,84 triệu, đóng góp +$25,60 triệu). Trong khi "
        f"đó, các chuyến còn lại có RPT gần như ổn định ($29,01 lên $29,61/chuyến) và tỷ trọng chuyến đi/đến sân bay "
        f"thậm chí giảm nhẹ từ 8,23% xuống 8,13%. Vì dữ liệu công bố của TLC không nêu nguyên nhân thay đổi mức giá "
        f"hoặc cách hạch toán Flex Fare trong Tháng 12/2025, hệ thống ghi nhận khách quan đúng nguồn biến động này "
        f"thay vì suy đoán theo yếu tố mùa lễ hay sân bay."
    )
    comp_defs = [
        ("Tổng Doanh thu/Chuyến (RPT)", "rpt_total", True),
        ("Tiền cước đồng hồ gốc (fare_amount)", "rpt_fare", True),
        ("Tiền tip (tip_amount)", "rpt_tip", True),
        ("Phí tắc nghẽn trung tâm mới (cbd_congestion_fee)", "rpt_cbd_fee", True),
        ("Phụ phí tắc nghẽn bang NY (congestion_surcharge)", "rpt_congestion", True),
        ("Phụ phí giờ cao điểm/đêm (extra)", "rpt_extra", True),
        ("Phí cầu đường (tolls_amount)", "rpt_tolls", True),
        ("Phí sân bay (airport_fee)", "rpt_airport_fee", True),
        ("Phụ phí cải thiện (improvement_surcharge)", "rpt_improvement", True),
        ("Thuế MTA (mta_tax)", "rpt_mta_tax", True),
        ("Phần dư đối chiếu / điều chỉnh (Residual)", "rpt_residual", True),
        ("Cự ly bình quân sạch (is_speed_eligible, dặm)", "avg_distance_miles", False),
        ("Thời lượng bình quân sạch (is_speed_eligible, phút)", "avg_duration_min", False),
    ]
    t47_rows = []
    for label, key, is_money in comp_defs:
        v4, v5 = c24[key], c25[key]
        diff = v5 - v4
        if is_money:
            t47_rows.append([label, fmt_usd(v4, 4), fmt_usd(v5, 4), fmt_usd(diff, 4, signed=True)])
        else:
            t47_rows.append([label, fmt_dec(v4, 3), fmt_dec(v5, 3), f"{'+' if diff > 0 else ''}{fmt_dec(diff, 3)}"])
    add_table(
        doc,
        ["Cấu phần tài chính / Vận hành (bình quân mỗi chuyến)", "Năm 2024", "Năm 2025", "Chênh lệch (2025 - 2024)"],
        t47_rows,
        [7.8, 2.6, 2.6, 2.9],
        "Bảng 4.7. Phân rã cấu phần RPT (USD/chuyến) và chỉ số cự ly, thời lượng sạch năm 2024 so với 2025 (AR-03)",
        font_size=9.8,
        right_cols={1, 2, 3},
        bold_rows=None,
    )
    add_body(
        doc,
        f"Nguồn TLC để trống congestion_surcharge và airport_fee ở 100% chuyến Flex Fare, dù total_amount của nhóm này vẫn "
        f"cao hơn tổng các khoản được ghi (phần dư {fmt_usd(sg[2024, 'Flex Fare']['avg_residual'])} năm 2024 và "
        f"{fmt_usd(sg[2025, 'Flex Fare']['avg_residual'])} năm 2025 mỗi chuyến). Vì vậy mức giảm "
        f"{fmt_usd(c25['rpt_congestion'] - c24['rpt_congestion'], 4, signed=True)} của phụ phí tắc nghẽn bang NY chủ yếu do tỷ "
        f"trọng Flex Fare tăng; trên các chuyến có ghi nhận, khoản này gần như không đổi "
        f"({fmt_usd(sg[2024, 'Non-Flex']['avg_congestion_when_recorded'])} so với "
        f"{fmt_usd(sg[2025, 'Non-Flex']['avg_congestion_when_recorded'])}). Phần dư tăng "
        f"{fmt_usd(c25['rpt_residual'] - c24['rpt_residual'], 4, signed=True)} cũng bắt nguồn từ đây; việc con số này xấp xỉ "
        f"phí CBD là trùng hợp, vì phí CBD đã được cộng riêng ở một dòng khác của Bảng 4.7.",
        bold_prefix="Lưu ý khi đọc phần dư:",
    )
    add_body(
        doc,
        "Nếu tính trung bình cự ly thô chưa lọc cờ is_speed_eligible, cự ly bình quân bị đẩy ảo từ 4,98 lên 6,84 dặm "
        "(+37,52%) do các bản ghi lỗi GPS hàng trăm nghìn dặm. Sau khi áp dụng cờ is_speed_eligible (tốc độ <= 80 mph), "
        "cự ly thực tế chỉ tăng nhẹ +2,51% (từ 3,427 lên 3,513 dặm) và thời lượng chuyến gần như giữ nguyên (17,60 so "
        "với 17,64 phút).",
        bold_prefix="Lưu ý về nhiễu GPS:",
    )

    add_h(doc, "4.6. Biến động Tăng trưởng 24 Tháng MoM và YoY (AR-04)", 2)
    add_body(
        doc,
        "Chuỗi 24 tháng đầy đủ tại Bảng 4.8 thể hiện rõ quy luật hai đỉnh mùa vụ (mùa Xuân tháng 5 và mùa lễ cuối năm "
        "từ tháng 10 đến tháng 12) xen kẽ hai giai đoạn thấp điểm (tháng 1 đến tháng 2 và tháng 7 đến tháng 8). Toàn bộ "
        "12 tháng năm 2025 đều đạt tăng trưởng dương hai chữ số về số chuyến so với cùng kỳ năm 2024 (từ +12,98% đến "
        "+26,72% YoY), lập đỉnh sản lượng vào Tháng 05/2025 (4.591.743 chuyến) và đỉnh doanh thu vào Tháng 12/2025 "
        "($132.923.956,58, +27,95% YoY)."
    )
    t48_rows = []
    for r in an["ar04_mom_yoy"]:
        ym = f"{r['year']}-{r['month']:02d}"
        t48_rows.append([
            ym,
            fmt_int(r["trip_count"]),
            fmt_pct(r["trips_mom_pct"], 2, signed=True, missing="-"),
            fmt_pct(r["trips_yoy_pct"], 2, signed=True, missing="-"),
            fmt_usd(r["net_revenue_usd"]),
            fmt_pct(r["rev_mom_pct"], 2, signed=True, missing="-"),
            fmt_pct(r["rev_yoy_pct"], 2, signed=True, missing="-"),
            fmt_usd(r["rpt"]),
        ])
    add_table(
        doc,
        ["Tháng-Năm", "Số chuyến", "Chuyến MoM", "Chuyến YoY", "Doanh thu Net (USD)", "DT MoM", "DT YoY", "RPT"],
        t48_rows,
        [1.8, 2.0, 1.8, 1.8, 3.1, 1.8, 1.9, 1.7],
        "Bảng 4.8. Chuỗi đối chiếu tăng trưởng MoM và YoY đầy đủ 24 tháng năm 2024 đến 2025 (AR-04)",
        font_size=9.1,
        center_cols={0},
        right_cols={1, 2, 3, 4, 5, 6, 7},
        bold_rows=None,
    )
    add_body(
        doc,
        "Ghi chú: Dấu '-' biểu thị chưa có kỳ gốc liền trước để tính tỷ lệ tăng trưởng (Tháng 01/2024 không có dữ liệu "
        "Tháng 12/2023 cho MoM; 12 tháng năm 2024 không có dữ liệu năm 2023 cho YoY).",
        italic=True,
    )

    add_h(doc, "4.7. Phân tích Không gian GIS 263 Vùng và Bảo toàn Đối soát Mã 264 và 265 (AR-05)", 2)
    sp_true = next(x for x in an["ar05a_spatial_coverage"] if x["HasPolygonGeometry"])
    sp_false = next(x for x in an["ar05a_spatial_coverage"] if not x["HasPolygonGeometry"])
    add_body(
        doc,
        f"Sau khi chuyển đổi hệ tọa độ từ EPSG:2263 sang WGS84 (EPSG:4326) bằng pyproj và tính tâm hình học bằng "
        f"Shapely, bản đồ GIS phủ {sp_true['unique_zones']}/263 vùng có đa giác với {fmt_int(sp_true['total_pickups'])} "
        f"lượt đón (chiếm {fmt_dec(100.0 * sp_true['total_pickups'] / total_trips, 2)}%, doanh thu "
        f"{fmt_usd(sp_true['total_pickup_revenue_usd'])}). Phần còn lại gồm {fmt_int(sp_false['total_pickups'])} lượt "
        f"đón ({fmt_dec(100.0 * sp_false['total_pickups'] / total_trips, 2)}%, doanh thu "
        f"{fmt_usd(sp_false['total_pickup_revenue_usd'])}) và {fmt_int(sp_false['total_dropoffs'])} lượt trả thuộc hai "
        f"mã vùng không có đa giác (264 là Unknown và 265 là Outside of NYC, phản ánh các chuyến ra ngoài ranh giới "
        f"sang New Jersey hoặc Long Island) được hiển thị riêng qua thẻ KPI tự đổi theo vai trò Đón/Trả trên Trang 2, "
        f"giúp tổng đối soát khớp 100% ({fmt_int(sp_true['total_pickups'])} + {fmt_int(sp_false['total_pickups'])} = "
        f"{fmt_int(total_trips)})."
    )

    # ==========================================================================
    # CHƯƠNG 5. POWER BI DASHBOARD 7 TRANG VÀ LỚP TRÍ TUỆ NHÂN TẠO (AI)
    # ==========================================================================
    add_h(doc, "Chương 5. Thiết kế Power BI Dashboard 7 Trang và Lớp Trí tuệ Nhân tạo (AI)", 1, page_break_before=True)

    add_h(doc, "5.1. Kiến trúc Semantic Model (20 Bảng, 21 Quan hệ, dim_date Mark as Date Table)", 2)
    add_body(
        doc,
        "Dự án Power BI (dashboards/powerbi/NYC_Taxi_BI_Nhom08.pbip cùng tệp đóng gói NYC_Taxi_BI_Nhom08.pbix) được "
        "tạo tự động theo định dạng mã nguồn mới của Microsoft (TMDL v4.2 cho Semantic Model và PBIR v4.0 cho giao diện "
        "báo cáo) [5]. Sơ đồ tổng thể mô hình ngữ nghĩa gồm 20 bảng và 21 quan hệ được minh họa tại Hình 5.1."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_04_pbi_model_view.png",
        "Hình 5.1. Sơ đồ Model View trên Power BI Desktop gồm 20 bảng và 21 quan hệ đơn hướng (0 LocalDateTable_*, cô lập nhánh Audit DQ và AI)",
        max_width_cm=15.5,
        max_height_cm=6.0,
    )
    add_body(
        doc,
        "Từ sơ đồ Model View tại Hình 5.1, mô hình dữ liệu Power BI được tổ chức theo bốn nguyên tắc thiết kế chính:"
    )
    add_bullet(doc, "Tắt tính năng Auto Date/Time (__PBI_TimeIntelligenceEnabled = 0 trong model.tmdl) để loại bỏ hoàn toàn các bảng LocalDateTable_* tự sinh gây phình mô hình; bảng dim_date lọc dải liên tục 731 ngày (từ 2024-01-01 đến 2025-12-31, loại dòng mặc định 1900-01-01), bật chuẩn Mark as Date Table trên cột Ngày để chạy trực tiếp các hàm Time Intelligence như TOTALYTD và SAMEPERIODLASTYEAR tại Trang 5.")
    add_bullet(doc, "Sáu bảng Dimension dùng chung (dim_year_month, dim_date, dim_borough, dim_vendor, dim_location, dim_role) liên kết một chiều (1 → *) tới 7 bảng OLAP Cube/Agg qua 19 quan hệ nghiệp vụ. Với các biểu đồ có mức tổng hợp rộng hơn, phạm vi lọc được ghi rõ ngay trên tiêu đề phụ của từng biểu đồ để người xem không hiểu nhầm khi tương tác.")
    add_bullet(doc, "Nhánh Giám sát Audit DQ gồm 3 bảng (etl_batch_run, etl_dq_rules, etl_dq_audit_log) liên kết nội bộ qua 2 quan hệ 1 → * nhưng tách rời hoàn toàn (0 quan hệ) khỏi Star Schema nghiệp vụ. Hai bảng AI (ai_executive_summary và ai_daily_forecast_anomaly) cũng được cô lập độc lập và tra cứu bằng LOOKUPVALUE có phương án dự phòng DAX động.")
    add_bullet(doc, "Toàn bộ 96 chỉ số DAX tiếng Việt được gom trong bảng _Measures (đồng bộ 1-1 với tệp dashboards/dax/nyc_taxi_measures.dax) phục vụ KPI, biểu đồ và 7 khung tóm tắt động ở đáy từng trang; giao diện sử dụng chủ đề NYC_Taxi_Executive_Theme.json phối màu Xanh đại dương (#1B4F72), Xanh ngọc (#0EA5A4), Xanh dương (#2563EB) và Vàng hổ phách (#F59E0B) trên nền sáng (#F3F6FA).")

    add_h(doc, "5.2. Chi tiết 7 Trang Power BI Executive Dashboard (81 Trực quan hóa)", 2)
    add_body(
        doc,
        "Bộ dashboard gồm 7 trang (81 trực quan hóa) trải theo mạch phân tích từ tổng quan đến chuyên sâu: mô tả vận "
        "hành (Trang 1, 2, 3 và 5), chẩn đoán nguyên nhân biến động (Trang 4), giám sát ETL và kiểm toán chất lượng "
        "(Trang 6), cuối cùng là dự báo ML và tóm tắt AI (Trang 7). Mỗi trang đều đặt một khung tóm tắt động ở đáy "
        "trang để người đọc nắm nhanh kết luận theo lát cắt đang chọn. Chi tiết thiết kế và ý nghĩa phân tích của từng "
        "trang được trình bày lần lượt dưới đây kèm ảnh chụp thực tế."
    )

    # 5.2.1 Page 1
    add_h(doc, "5.2.1. Trang 1: Tổng quan vận hành", 3)
    add_body(
        doc,
        "Trang 1 đóng vai trò màn hình điều hành trung tâm, trả lời nhóm yêu cầu cơ bản BR-01, BR-02, BR-06, BR-07 và "
        "BR-08 (Hình 5.2). Phần đầu trang bố trí 5 bộ lọc toàn cục (Năm, Tháng, Quận đón, Nhà cung cấp, Hình thức thanh "
        "toán) cùng 5 thẻ KPI cốt lõi: 90M chuyến hợp lệ (89.888.448), $2,46 tỷ doanh thu thực, 98M hành khách ghi nhận, "
        "$27,33 doanh thu bình quân mỗi chuyến và 17,47% tỷ lệ khuyết thông tin hành khách."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_05_pbi_page1_overview.png",
        "Hình 5.2. Giao diện Trang 1 (1. Tổng quan vận hành) với 5 thẻ KPI, 4 biểu đồ chính và khung tóm tắt Gemini AI ở đáy trang",
        max_width_cm=15.5,
        max_height_cm=10.5,
    )
    add_body(
        doc,
        "Bốn biểu đồ giữa trang cung cấp góc nhìn toàn cảnh: biểu đồ kết hợp cột và đường (Combo) theo 24 tháng hỗ "
        "trợ khoan sâu Năm → Quý → Tháng; biểu đồ Donut thể hiện cơ cấu doanh thu của 4 nhà cung cấp (VTS / Curb chiếm "
        "77,84%, CMT chiếm 21,56%, Helix 0,57%); bảng xếp hạng Top 15 tuyến đường kèm #LocationID (ghi rõ phạm vi không "
        "lọc theo hãng hoặc hình thức thanh toán); và biểu đồ thanh ngang doanh thu theo quận (Manhattan dẫn đầu $1,82 "
        "tỷ, Queens $0,55 tỷ) làm điểm xuất phát cho thao tác chuột phải Drill-through sang Trang 4 và Trang 5. Đáy "
        "trang là khung tóm tắt điều hành sinh từ Gemini 3.5 Flash-Lite (tự động chuyển sang DAX động khi lọc đa chiều) "
        "kèm nút 'Hỏi đáp sâu với Gemini AI' nằm gọn góc phải mở thẳng ứng dụng Streamlit Copilot."
    )

    # 5.2.2 Page 2
    add_h(doc, "5.2.2. Trang 2: Bản đồ GIS và Thời gian", 3)
    add_body(
        doc,
        "Trang 2 trả lời yêu cầu BR-04, BR-06 và AR-05 về phân bố không gian và nhịp độ vận hành theo giờ (Hình 5.3). "
        "Thanh trên cùng gồm 4 bộ lọc (Năm, Tháng, Quận, Đón/Trả khách) kết hợp thẻ KPI kiểm soát 'Vùng ngoài bản đồ "
        "(Mã 264 & 265)' hiển thị 249K lượt đón (và tự động chuyển sang 694K khi người dùng chọn vai trò Trả khách), "
        "giúp tổng đối soát không gian luôn khớp 100% với toàn thành phố."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_06_pbi_page2_gis.jpg",
        "Hình 5.3. Giao diện Trang 2 (2. Bản đồ GIS & Thời gian) với bản đồ 263 khu vực, thẻ đối soát mã 264/265 và nhịp độ 24 giờ",
        max_width_cm=15.5,
        max_height_cm=10.5,
    )
    add_body(
        doc,
        "Bản đồ phía trên bên trái thể hiện mật độ hoạt động tại 263 khu vực có đa giác theo tâm hình học Shapely "
        "WGS84; ma trận bên phải đối chiếu doanh thu thực theo từng quận qua 12 tháng. Hai trực quan hóa phía dưới đọc "
        "từ cube_pickup_dropoff_time (ghi rõ phạm vi Toàn NYC, không lọc quận) gồm biểu đồ đường so sánh 24 giờ giữa "
        "Ngày thường và Cuối tuần (cao điểm buổi chiều rơi vào 18h) và ma trận phân bố lượt đón/trả theo Thứ trong tuần "
        "và 5 khung giờ, chốt lại bằng khung tóm tắt động ở đáy trang."
    )

    # 5.2.3 Page 3
    add_h(doc, "5.2.3. Trang 3: Thanh toán và Dịch vụ", 3)
    add_body(
        doc,
        "Trang 3 giải quyết yêu cầu BR-03, BR-05 và AR-01 về hành vi thanh toán, cơ cấu hành khách và chất lượng dịch "
        "vụ theo biểu giá cước (Hình 5.4). Bốn bộ lọc phía trên (Năm, Tháng, Quận đón, Biểu giá cước) cho phép đối "
        "chiếu nhanh sự chuyển dịch phương thức thanh toán song hành với phân bố hành khách và chỉ số dịch vụ."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_07_pbi_page3_payment.png",
        "Hình 5.4. Giao diện Trang 3 (3. Thanh toán & Dịch vụ) trực quan hóa chuyển dịch Flex Fare, nhóm khách và chỉ số AR-01",
        max_width_cm=15.5,
        max_height_cm=10.5,
    )
    add_body(
        doc,
        "Ở nửa trên, biểu đồ cột chồng 100% qua 24 tháng (không lọc theo biểu giá) làm rõ dải màu xanh ngọc của Cước "
        "linh hoạt (Flex Fare) mở rộng mạnh trong năm 2025, còn ma trận bên phải phân rã 89,89 triệu chuyến theo 6 "
        "nhóm hành khách và 6 mức cự ly (nhóm đi lẻ 1 khách và chặng 1 đến 3 dặm chiếm ưu thế). Ở nửa dưới phục vụ "
        "AR-01, biểu đồ kết hợp bên trái so sánh Tip % gia quyền trên thẻ tín dụng (cột xanh đậm) và Tốc độ gia quyền "
        "(đường xanh ngọc), chủ động ẩn nhóm Đi ghép nhóm (cỡ mẫu n = 7 quá nhỏ) và Khuyết mã biểu giá để trục dọc giữ "
        "tỷ lệ rõ từ 0 đến 30%; bảng chi tiết bên phải hiển thị đầy đủ cả 8 biểu giá kèm quy mô mẫu Tip (61.501.251 "
        "chuyến đạt 21,90%), tốc độ sạch (11,82 mph) và cự ly sạch (3,47 dặm)."
    )

    # 5.2.4 Page 4
    add_h(doc, "5.2.4. Trang 4: Phân tích chuyên sâu", 3)
    add_body(
        doc,
        "Trang 4 phục vụ phân tích chẩn đoán nguyên nhân cho AR-02, AR-03 và AR-04, đồng thời là trang đích nhận ngữ "
        "cảnh Drill-through theo Quận đón và Tháng-Năm từ Trang 1 (Hình 5.5). Hai bộ lọc Năm và Quận đón giúp cô lập "
        "tác động sản lượng, đơn giá và chính sách phí CBD trên từng khu vực cụ thể."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_08_pbi_page4_deepdive.png",
        "Hình 5.5. Giao diện Trang 4 (4. Phân tích chuyên sâu) gồm Waterfall Tháng 5 sang Tháng 6, cấu phần RPT và bảng MoM/YoY",
        max_width_cm=15.5,
        max_height_cm=10.5,
    )
    add_body(
        doc,
        "Biểu đồ thác nước (Waterfall) phía trên bên trái phân rã biến động doanh thu từ Tháng 5 sang Tháng 6 thành "
        "ba thành phần cộng gộp khớp chính xác: Hiệu ứng Lượng chuyến (-$7,23M năm 2025), Hiệu ứng Giá bình quân "
        "(+$2,33M) và Hiệu ứng Tương tác (-$0,14M), tự động neo theo năm đang chọn để không cộng gộp sai hai năm. Biểu "
        "đồ cột chồng bên phải so sánh cấu thành đơn giá RPT giữa năm 2024 ($27,83) và năm 2025 ($26,91), làm nổi bật "
        "lát cắt màu vàng hổ phách của Phí CBD mới (+$0,53/chuyến). Bảng 7 cột phía dưới đối chiếu tăng trưởng MoM và "
        "YoY qua 24 tháng, kết hợp khung diễn giải định lượng DAX động ở đáy trang tự động cập nhật theo quận đang lọc."
    )

    # 5.2.5 Page 5
    add_h(doc, "5.2.5. Trang 5: Doanh thu Ngày và Giờ", 3)
    add_body(
        doc,
        "Trang 5 khai thác trực tiếp bảng lịch chuẩn dim_date (Mark as Date Table) và đáp ứng yêu cầu BR-01, BR-02 "
        "theo độ chi tiết ngày và giờ, đồng thời là đích Drill-through theo Quận và Nhà cung cấp từ Trang 1 (Hình 5.6)."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_09_pbi_page5_daily_hourly.png",
        "Hình 5.6. Giao diện Trang 5 (5. Doanh thu Ngày & Giờ) khai thác bảng lịch dim_date, phân bổ 24 giờ theo hãng và bảng tra cứu",
        max_width_cm=15.5,
        max_height_cm=10.5,
    )
    add_body(
        doc,
        "Biểu đồ kết hợp phía trên bên trái hiển thị đồng thời Số chuyến, Hành khách và Doanh thu cho từng ngày lịch "
        "(không lọc theo giờ), hỗ trợ cuộn lên Ngày → Tháng → Quý → Năm kèm Tooltip lũy kế đầu năm (TOTALYTD) so với "
        "cùng kỳ năm trước (SAMEPERIODLASTYEAR). Biểu đồ cột chồng bên phải phân tách doanh thu qua 24 giờ theo 4 nhà "
        "cung cấp (đồng bộ tông xanh với Trang 1), cho thấy doanh thu tăng đều từ 07h và đạt đỉnh khung 15h đến 19h. "
        "Bảng tra cứu phía dưới liệt kê chi tiết theo Quận, Khu vực đón, Nhà cung cấp và Giờ cụ thể (dẫn đầu là cụm "
        "sân bay JFK tại Queens khung 16h với $21,51 triệu và $81,64/chuyến), kèm khung tóm tắt động ở đáy trang."
    )

    # 5.2.6 Page 6
    add_h(doc, "5.2.6. Trang 6: Giám sát ETL và Kiểm toán Chất lượng Dữ liệu", 3)
    add_body(
        doc,
        "Trang 6 được tách cô lập hoàn toàn khỏi Star Schema nghiệp vụ để đội ngũ kỹ thuật theo dõi sức khỏe đường "
        "ống ETL và kiểm toán chất lượng từng tệp nguồn (Hình 5.7). Ba bộ lọc phía trên (Năm nguồn, Nhánh "
        "Reject/Suspect, Nhóm quy tắc R/A/F) lọc đồng bộ 5 thẻ KPI: 24 tệp hiện hành (tính trên cờ is_current = TRUE), "
        "90M dòng đọc thô, 99,9957% tỷ lệ hợp lệ vào DDS, 3.874 bản ghi cách ly cứng và 20M lượt gắn cờ nghi ngờ."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_10_pbi_page6_audit_dq.png",
        "Hình 5.7. Giao diện Trang 6 (6. Giám sát ETL & Audit DQ) theo dõi 24 tệp hiện hành, nhánh Reject/Suspect và lịch sử nạp",
        max_width_cm=15.5,
        max_height_cm=10.5,
    )
    add_body(
        doc,
        "Biểu đồ thanh ngang bên trái cho thấy quy tắc F03_MISSING_PASSENGER (15,7M lượt) chiếm tỷ trọng lớn nhất "
        "trong nhóm cảnh báo; biểu đồ cột bên phải theo dõi biến động cảnh báo qua 24 tệp tháng (tăng rõ rệt trong năm "
        "2025 theo đà mở rộng của Flex Fare). Nửa dưới trang hiển thị danh mục 10 quy tắc động từ etl.dq_rules và bảng "
        "lịch sử nạp theo từng tệp từ etl.batch_run (tắt dòng tổng cộng cuối bảng để không cộng trùng khi có các lượt "
        "nạp lại), chốt lại bằng khung tóm tắt vận hành ở đáy trang."
    )

    # 5.2.7 Page 7
    add_h(doc, "5.2.7. Trang 7: Dự báo AI và Phát hiện Bất thường", 3)
    add_body(
        doc,
        "Trang 7 đưa kết quả học máy và AI tạo sinh trực tiếp vào môi trường Power BI mà vẫn tách độc lập khỏi các "
        "bảng nghiệp vụ (Hình 5.8). Hai bộ lọc Phạm vi địa lý (Toàn NYC và 5 quận) và Giai đoạn dữ liệu điều khiển "
        f"4 thẻ KPI: dự báo doanh thu 30 ngày đầu tháng 01/2026 đạt ${fmt_dec(ai_all['forecast_30d_revenue_usd'] / 1e6)}M, "
        f"dự báo sản lượng 4M chuyến ({fmt_int(ai_all['forecast_30d_trips'])} chuyến), sai số kiểm định Q4/2025 wMAPE "
        f"{fmt_dec(ai_all['revenue_q4_wmape_pct'])}% và {ai_all['anomaly_days_detected']} ngày biến động bất thường trong "
        f"hai năm 2024 và 2025."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_11_pbi_page7_ai_forecast.png",
        "Hình 5.8. Giao diện Trang 7 (7. Dự báo AI & Bất thường) hiển thị đường dự báo 30 ngày đầu 2026, 22 ngày bất thường và kho 18 tóm tắt AI",
        max_width_cm=15.5,
        max_height_cm=10.5,
    )
    add_body(
        doc,
        "Biểu đồ đường trung tâm nối liền chuỗi doanh thu thực tế 731 ngày (màu xanh đại dương) với đường dự báo ML "
        "30 ngày đầu năm 2026 (màu xanh ngọc, kèm dải sai số xấp xỉ 90% trong Tooltip). Phía dưới gồm bảng chi tiết các ngày "
        "biến động bất thường kèm điểm Z-score và nhãn ngày lễ khi trùng lịch, đặt cạnh "
        "kho lưu trữ đủ 18 bản tóm tắt điều hành sinh từ gemini_api (cố định không lọc slicer để tiện tra cứu chéo), "
        "cùng khung tóm tắt đáy trang tích hợp nút mở ứng dụng Streamlit Gemini AI."
    )

    # 5.2.8 Drill-through & Slicer-Scope Matrix
    add_h(doc, "5.2.8. Thao tác Drill-through Đa trang và Ma trận Phạm vi Bộ lọc Slicer", 3)
    add_body(
        doc,
        "Để kết nối mạch phân tích giữa màn hình tổng quan và các trang chi tiết, hệ thống hỗ trợ thao tác chuột phải "
        "Drill-through trực tiếp từ các biểu đồ trên Trang 1 như minh họa tại Hình 5.9."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_12_pbi_drillthrough.png",
        "Hình 5.9. Minh chứng thao tác chuột phải Drill-through trực tiếp từ biểu đồ Doanh thu theo Quận trên Trang 1 sang Trang 4 và Trang 5",
        max_width_cm=13.5,
        max_height_cm=10.2,
    )
    add_body(
        doc,
        "Khi nhấp chuột phải vào một Quận đón hoặc Nhà cung cấp trên Trang 1 và chọn Drill through, Power BI tự động "
        "chuyển ngữ cảnh lọc sang Trang 4 (hiển thị Waterfall và cấu phần RPT riêng cho quận đó) hoặc Trang 5 (hiển "
        "thị doanh thu theo ngày và 24 giờ tương ứng). Song song đó, để bảo đảm tính minh bạch khi tương tác, Bảng "
        "5.1 tổng hợp các biểu đồ có phạm vi lọc riêng khác với slicer toàn trang (phạm vi này đều được ghi rõ trên "
        "tiêu đề phụ của từng biểu đồ)."
    )
    add_table(
        doc,
        ["Trang", "Biểu đồ có phạm vi lọc riêng", "Bảng nguồn dữ liệu", "Phạm vi tác động của bộ lọc (hiển thị trên tiêu đề phụ)"],
        [
            ["Trang 1", "Top 15 tuyến đường phổ biến", "agg_routes_monthly", "Lọc theo Năm, Tháng và Quận đón; không lọc theo Nhà cung cấp hoặc Hình thức thanh toán."],
            ["Trang 2", "Đón/trả 24 giờ và Ma trận Thứ x Khung giờ", "cube_pickup_dropoff_time", "Lọc theo Năm, Tháng và vai trò Đón/Trả; giữ phạm vi Toàn NYC, không lọc theo Quận."],
            ["Trang 3", "Tỷ trọng thanh toán 24 tháng", "cube_trip_revenue", "Lọc theo Năm, Tháng và Quận đón; không lọc theo Biểu giá cước."],
            ["Trang 5", "Chuyến, khách và doanh thu theo ngày", "agg_revenue_daily_borough_vendor", "Lọc theo Năm, Tháng, Quận đón và Nhà cung cấp; không lọc theo Giờ trong ngày (0 đến 23h)."],
            ["Trang 6", "Toàn bộ 14 biểu đồ Giám sát ETL & Audit DQ", "etl_batch_run, etl_dq_rules, etl_dq_audit_log", "Cô lập hoàn toàn khỏi Star Schema nghiệp vụ; bảng lịch sử hiện cả lượt nạp lại, còn KPI chỉ đếm 24 tệp hiện hành (is_current = TRUE)."],
            ["Trang 7", "Kho Tóm tắt Điều hành AI (18 lát cắt)", "ai_executive_summary", "Cô lập khỏi Star Schema; giữ cố định đủ 18 lát cắt (Toàn NYC và 5 Quận x 3 kỳ) không lọc slicer để tiện đối chiếu."],
        ],
        [1.6, 4.0, 4.3, 6.0],
        "Bảng 5.1. Ma trận minh bạch phạm vi tác động của bộ lọc Slicer trên các biểu đồ đặc thù",
        font_size=9.4,
        center_cols={0},
    )

    # 5.3 Grounded AI
    add_h(doc, "5.3. Lớp Grounded AI Copilot, Dự báo ML 30 ngày 2026 và Phát hiện Ngày Bất thường", 2)
    add_body(
        doc,
        "Để tránh tình trạng mô hình ngôn ngữ tự suy diễn hoặc bịa số liệu (hallucination), toàn bộ 3 mô-đun AI trong "
        "thư mục ai/ được thiết kế theo kiến trúc Grounded AI: đọc số liệu tổng hợp sẵn từ tệp Parquet ZSTD qua DuckDB "
        ":memory: (không khóa warehouse.duckdb và không cho mô hình tự viết câu lệnh SQL), sau đó chỉ truyền gói JSON "
        "đã đối soát cho Gemini diễn giải. Giao diện hoạt động thực tế của ứng dụng Streamlit AI Copilot được minh họa "
        "tại Hình 5.10."
    )
    add_figure(
        doc,
        FIG_P3_DIR / "fig_13_streamlit_copilot.jpg",
        "Hình 5.10. Giao diện ứng dụng Streamlit AI Copilot (gemini-3.5-flash-lite) ở bộ lọc mặc định Toàn giai đoạn 2024 đến 2025 (89.888.448 chuyến, $2,46 tỷ và $25,80M phí CBD) kèm JSON Audit Trail",
        max_width_cm=15.5,
        max_height_cm=10.5,
    )
    add_body(
        doc,
        "Cấu trúc kỹ thuật của ba mô-đun AI trong hệ thống gồm:"
    )
    add_bullet(doc, "Kho Tóm tắt Điều hành AI (ai/generate_executive_summaries.py): Sinh trực tiếp 18/18 bản tóm tắt tiếng Việt cho đủ ma trận Năm (Toàn bộ, 2024, 2025) x Quận (Toàn NYC và 5 Quận) bằng mô hình gemini-3.5-flash-lite (18/18 thành công qua API, 0 fallback), lưu vào ai_executive_summary.parquet cho Trang 1 và Trang 7.")
    add_bullet(doc, "Ứng dụng Streamlit AI Copilot 4 Tab (ai/app.py, Hình 5.10): Cho phép người dùng đặt câu hỏi tiếng Việt về KPI, chẩn đoán AR-01/02/03, kiểm toán chất lượng dữ liệu và dự báo ML; áp dụng kiểm soát Prompt Injection (bọc thẻ <user_question>, danh sách tham số hợp lệ, giới hạn 600 ký tự, không lộ khóa API) kèm khung JSON Anti-Hallucination Audit Trail công khai số liệu lát cắt đang chọn trên thanh lọc bên trái (ở Hình 5.10 đang để bộ lọc mặc định cả hai năm 2024 đến 2025 nên phí CBD bình quân tính trên toàn bộ 89,89 triệu chuyến là $0,287/chuyến; khi chọn lọc riêng năm 2025 chỉ số này tương ứng $0,53/chuyến).")
    add_bullet(doc, f"Mô hình ML Dự báo 30 ngày đầu 2026 và Phát hiện Bất thường (ai/forecast_and_anomaly.py): Kết hợp hồi quy Ridge (thành phần mùa vụ, lịch lễ Mỹ và độ trễ tự hồi quy lag 1/7/14/28, rolling 7/28) với IsolationForest và Z-score phần dư (|Z| >= 2,2) trên chuỗi 731 ngày. Hệ thống sử dụng sai số có trọng số wMAPE (tránh méo mẫu số nhỏ của MAPE chuẩn trên quận ít chuyến như Staten Island: wMAPE {fmt_dec(ai_si['revenue_q4_wmape_pct'])}% thay vì MAPE {fmt_dec(ai_si['revenue_q4_mape_pct'])}%) và báo cáo cả kiểm định đệ quy 30 ngày thực (Tháng 12/2025) song song Backtest Q4/2025 1-step (Bảng 5.2). Dải sai số của dự báo 30 ngày được tính bằng ±1,645 x RMSE của kiểm định đệ quy 30 ngày, thay vì phần dư 1 bước vốn nhỏ hơn nhiều; doanh thu bị cờ F04 được loại trước khi huấn luyện.")

    t52_rows = []
    for scope in ["Toàn NYC", "Manhattan", "Queens", "Brooklyn", "Bronx", "Staten Island"]:
        bm = ai_m["borough_metrics"][scope]
        label = "Staten Island (~13 chuyến/ngày)" if scope == "Staten Island" else scope
        t52_rows.append([
            label,
            fmt_pct(bm["revenue_q4_wmape_pct"]),
            fmt_pct(bm["revenue_q4_mape_pct"]),
            fmt_pct(bm["revenue_dec_30d_recursive_wmape_pct"]),
            fmt_usd(bm["forecast_30d_revenue_usd"]),
            fmt_int(bm["forecast_30d_trips"]),
            str(bm["anomaly_days_detected"]),
        ])
    add_table(
        doc,
        ["Phạm vi địa lý", "Q4 wMAPE (1-step)", "Q4 MAPE (1-step)", "T12 wMAPE (Đệ quy 30d)", "Dự báo DT 01/2026 (30d)", "Dự báo Chuyến 01/2026", "Ngày bất thường"],
        t52_rows,
        [3.1, 1.9, 1.9, 2.2, 2.8, 2.2, 1.8],
        "Bảng 5.2. Kết quả kiểm định Backtest Q4/2025 (wMAPE và MAPE), kiểm chứng đệ quy 30 ngày và dự báo tháng 01/2026",
        font_size=9.1,
        right_cols={1, 2, 3, 4, 5},
        center_cols={6},
        bold_rows=None,
    )
    add_body(
        doc,
        f"Mô hình dự báo 30 ngày đầu tháng 01/2026 toàn NYC đạt {fmt_usd(ai_all['forecast_30d_revenue_usd'])} "
        f"(khoảng ${fmt_dec(ai_all['forecast_30d_revenue_usd'] / 1e6)} triệu) và {fmt_int(ai_all['forecast_30d_trips'])} "
        f"chuyến (Q4/2025 1-step wMAPE {fmt_dec(ai_all['revenue_q4_wmape_pct'])}%, Trips wMAPE "
        f"{fmt_dec(ai_all['trips_q4_wmape_pct'])}%; kiểm chứng đệ quy 30 ngày tháng 12/2025 có wMAPE "
        f"{fmt_dec(ai_all['revenue_dec_30d_recursive_wmape_pct'])}%, một phần do Tháng 12/2025 có bước nhảy đơn giá Flex Fare "
        f"nêu tại mục 4.5). Thuật toán phát hiện {ai_all['anomaly_days_detected']} ngày biến động bất thường. Các ngày trùng "
        f"dịp lễ gồm {anom('2024-11-28')} và {anom('2025-11-27')} (Lễ Tạ ơn), {anom('2024-12-24')} và {anom('2025-12-24')} "
        f"(trước Giáng sinh). Những ngày biến động mạnh khác như {anom('2024-02-13')}, {anom('2024-02-14')} và "
        f"{anom('2024-11-05')} chỉ được ghi nhận là chưa xác định nguyên nhân, vì bộ dữ liệu không có biến thời tiết hay sự "
        f"kiện để kiểm chứng. Ngày 20/01/2025 cho thấy "
        f"vai trò của bước lọc F04: doanh thu ghi nhận tăng vọt hoàn toàn do một giao dịch "
        f"{fmt_usd(ext[0]['total_amount_usd'])}, còn số chuyến trong ngày ở mức bình thường, nên ngày này không bị xem là bất "
        f"thường."
    )

    add_h(doc, "5.4. Đối soát Chỉ số Giữa DuckDB và Power BI cùng Khuyến nghị Quản trị", 2)
    add_body(
        doc,
        f"Toàn bộ thẻ KPI toàn cục trên Power BI khớp 100% với kết quả truy vấn trực tiếp từ warehouse.duckdb: "
        f"{fmt_int(total_trips)} chuyến hợp lệ (hiển thị 90M), {fmt_usd(total_net_rev)} doanh thu thực ($2,46 tỷ), "
        f"{fmt_int(total_passengers)} hành khách ghi nhận (98M), {fmt_usd(overall_rpt)} bình quân mỗi chuyến, "
        f"{fmt_dec(total_missing_pct)}% tỷ lệ khuyết hành khách, {fmt_int(sp_false['total_pickups'])} lượt đón thuộc "
        f"hai mã vùng 264 và 265 (249K) và 99,9957% tỷ lệ bản ghi hợp lệ nạp vào DDS. Từ kết quả phân tích dữ liệu "
        f"hai năm 2024 và 2025, nhóm rút ra bốn khuyến nghị quản trị thực tiễn:"
    )
    add_bullet(doc, "Chuẩn hóa dữ liệu đầu vào kênh Flex Fare: Yêu cầu các nền tảng đặt xe theo cước linh hoạt (payment_type = 0) truyền đầy đủ passenger_count, RatecodeID và tách bạch tiền tip nhằm khắc phục tình trạng thiếu dữ liệu đang chiếm 23,83% lưu lượng năm 2025.")
    add_bullet(doc, "Phân bổ lại đội xe theo tốc độ tăng trưởng và biên doanh thu: Tăng cường xe tại Brooklyn (tăng +194,6% số chuyến) trong khung giờ cao điểm từ 10h đến 24h, đồng thời duy trì mật độ phục vụ ổn định tại hai sân bay JFK và LaGuardia (Queens) nơi RPT cao gấp gần 3 lần Manhattan.")
    add_bullet(doc, "Chuẩn hóa công thức KPI gia quyền và lọc nhiễu GPS: Áp dụng thống nhất công thức Tip % gia quyền, Tốc độ gia quyền và cờ is_speed_eligible trong mọi báo cáo vận hành định kỳ để tránh kết luận sai từ ngoại lệ cước nhỏ và lỗi GPS.")
    add_bullet(doc, "Vận hành giám sát chất lượng dữ liệu hàng tháng: Theo dõi định kỳ Trang 6 Audit DQ gắn với lịch CRON 0 2 5 * * để phát hiện sớm biến động bất thường ở nhóm quy tắc A01 đến A03 và F01 đến F04 theo từng nhà cung cấp thiết bị ngay khi NYC TLC công bố tệp mới.")

    # ==========================================================================
    # CHƯƠNG 6. KẾT LUẬN, HẠN CHẾ VÀ HƯỚNG PHÁT TRIỂN
    # ==========================================================================
    add_h(doc, "Chương 6. Kết luận, Hạn chế và Hướng phát triển", 1, page_break_before=True)

    add_h(doc, "6.1. Kết luận", 2)
    add_body(
        doc,
        f"Đồ án đã hoàn thành toàn bộ mục tiêu thiết kế, triển khai và kiểm chứng hệ thống Kho dữ liệu và Trí tuệ "
        f"Kinh doanh cho tập dữ liệu NYC Yellow Taxi năm 2024 đến 2025. Về hạ tầng dữ liệu, hệ thống 4 tầng (DuckDB "
        f"2.0.1, dbt-duckdb, Mage.ai và Power BI PBIP v4.2/v4.0) xử lý ổn định {fmt_int(raw_total_rows)} bản ghi với "
        f"khóa TripKey xác định 100%, cơ chế nạp tăng dần tầng Staging theo (SHA-256, load_config) bỏ qua 24/24 "
        f"tệp không đổi trong {fmt_dec(step3a_sec, 2)} giây và độ lệch đối soát tài chính lớn nhất chỉ "
        f"{fmt_usd(max_rev_delta, 4)} (dưới ngưỡng <= $0,01)."
    )
    add_body(
        doc,
        f"Về kiểm định và phân tích, hệ thống đáp ứng đầy đủ 13/13 yêu cầu nghiệp vụ (BR-01 đến BR-08 và AR-01 đến "
        f"AR-05) với 98/98 bài kiểm thử dbt, 26/26 kiểm tra toàn vẹn DDS, {reconcile_count}/{reconcile_count} luật "
        f"đối soát giữa Staging, DDS và OLAP (gồm R15 lượt đón và R16 lượt trả lệch 0) và 9/9 kiểm thử hồi quy đạt; "
        f"9 truy vấn 5 phép toán OLAP trên các bảng tổng hợp sẵn chạy trong {fmt_dec(min_ms)} đến {fmt_dec(max_ms)} "
        f"ms. Toàn bộ kết quả được trực quan hóa trên 7 trang Power BI Executive Dashboard (20 bảng, 21 quan hệ, 96 "
        f"chỉ số DAX, 81 biểu đồ, dim_date Mark as Date Table, Drill-through và khung tóm tắt động từng trang) cùng "
        f"lớp Grounded AI (18/18 tóm tắt từ gemini-3.5-flash-lite, Streamlit AI Copilot và dự báo ML 30 ngày đầu 2026)."
    )

    add_h(doc, "6.2. Hạn chế và Hướng phát triển", 2)
    add_body(
        doc,
        "Do đặc trưng khóa ghi đơn (Single-Writer Lock) của DuckDB, các khối ghi trong pipeline Mage.ai cần thực thi "
        "tuần tự (block_run_limit = 1) và tầng DDS/OLAP hiện dựng lại toàn phần thay vì cập nhật tăng dần từng ngày. "
        "Về phạm vi dữ liệu, hệ thống mới tập trung vào Yellow Taxi năm 2024 đến 2025 nên chưa phản ánh tương quan "
        "cạnh tranh với xe công nghệ (HVFHV: Uber/Lyft) và Green Taxi; ngoài ra độ chính xác dự báo đệ quy 30 ngày "
        "vào mùa lễ lớn còn chịu sai số khi thiếu biến thời tiết và lịch sự kiện đặc biệt. Bảng lịch sử SCD Type 2 "
        "snap_dim_location mới dùng để lưu vết, chưa được bảng Fact tham chiếu theo thời điểm; trên Power BI, doanh thu "
        "theo ngày mới chi tiết tới cấp quận và cơ cấu thanh toán chưa xem được theo từng khu vực.",
        bold_prefix="Hạn chế hiện tại:",
    )
    add_body(
        doc,
        "Trong giai đoạn mở rộng tiếp theo, hệ thống có thể tích hợp thêm dữ liệu HVFHV cùng dữ liệu thời tiết NOAA "
        "theo giờ để đánh giá sâu hơn tác động chính sách phí CBD 2025; tự động hóa xuất bản báo cáo lên Power BI "
        "Service hoặc Microsoft Fabric kèm cảnh báo Audit DQ qua Webhook; đồng thời nâng cấp mô hình dự báo chuỗi "
        "thời gian xuống mức Khu vực x Giờ kết hợp biến thời tiết để hỗ trợ điều phối đội xe sát thực tế hơn.",
        bold_prefix="Hướng phát triển tiếp theo:",
    )

    # ==========================================================================
    # TÀI LIỆU THAM KHẢO (100% VERIFIED HTTP 200 OK CLICKABLE HYPERLINKS)
    # ==========================================================================
    add_h(doc, "Tài liệu Tham khảo", 1)
    add_reference(doc, "[1] R. Kimball and M. Ross, The Data Warehouse Toolkit: The Definitive Guide to Dimensional Modeling, 3rd ed. Indianapolis, IN, USA: Wiley, 2013.")
    add_reference(
        doc,
        '[2] NYC Taxi and Limousine Commission (TLC), "TLC Trip Record Data & Yellow Trips Data Dictionary,"',
        url="https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page",
        suffix="(truy cập ngày 09/12/2026).",
    )
    add_reference(doc, '[3] M. Raasveldt and H. Mühleisen, "DuckDB: An Embeddable Analytical Database," in Proc. ACM SIGMOD Int. Conf. Management of Data, Amsterdam, Netherlands, 2019, pp. 1981 đến 1984.')
    add_reference(
        doc,
        '[4] dbt Labs, "dbt Documentation: Models, Snapshots, Data Tests and dbt Docs,"',
        url="https://docs.getdbt.com/",
        suffix="(truy cập ngày 09/12/2026).",
    )
    add_reference(
        doc,
        '[5] Microsoft Learn, "Power BI Desktop Projects (.pbip), TMDL and PBIR Format Documentation,"',
        url="https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview",
        suffix="(truy cập ngày 09/12/2026).",
    )
    add_reference(
        doc,
        '[6] Mage.ai, "Mage Data Pipeline Tool Documentation: Blocks, Triggers and Orchestration,"',
        url="https://docs.mage.ai/introduction/overview",
        suffix="(truy cập ngày 25/12/2026).",
    )
    add_reference(doc, "[7] V. Rainardi, Building a Data Warehouse: With Examples in SQL Server. Berkeley, CA, USA: Apress, 2008.")
    add_reference(doc, "[8] Khoa Công nghệ Thông tin, Trường Đại học Khoa học Tự nhiên - ĐHQG TP.HCM, Đề cương Đồ án và Tài liệu Seminar 1 đến 3 Học phần CSC12107: Information Systems for Business Intelligence, TP. Hồ Chí Minh, 2026.")

    # ==========================================================================
    # PHỤ LỤC A. HƯỚNG DẪN TÁI LẬP HỆ THỐNG VÀ DANH MỤC 22 TỆP XUẤT BI/AI
    # ==========================================================================
    add_h(doc, "Phụ lục A. Hướng dẫn Tái lập Hệ thống và Danh mục Tệp Xuất BI/AI", 1, page_break_before=True)

    add_h(doc, "A.1. Chuỗi lệnh Tái lập Toàn bộ Hệ thống (Windows PowerShell)", 2)
    add_body(
        doc,
        "Khi đặt dữ liệu thô đúng cấu trúc trong thư mục data/, toàn bộ kho dữ liệu warehouse.duckdb, bộ kiểm thử "
        "hồi quy, kết quả OLAP, mô hình AI và gói Power BI .pbip có thể tái lập bằng chuỗi lệnh PowerShell dưới đây:"
    )
    add_code_block(
        doc,
        [
            "# 1. Thiết lập môi trường Python 3.11 và khai báo khóa API cục bộ (.env không đưa lên Git)",
            "py -3.11 -m venv .venv",
            ".\\.venv\\Scripts\\Activate.ps1",
            "pip install -r requirements.txt",
            "Copy-Item config\\.env.example .env",
            "# 2. Chạy ETL 9 bước (89,89 triệu dòng), OLAP Analytics, kiểm chứng SCD Type 2 và 9 bài kiểm thử hồi quy",
            ".\\.venv\\Scripts\\python.exe etl\\python\\run_phase3_etl.py",
            ".\\.venv\\Scripts\\python.exe etl\\python\\run_phase3_olap_analytics.py",
            ".\\.venv\\Scripts\\python.exe scripts\\demo_scd2_snapshot.py",
            ".\\.venv\\Scripts\\python.exe tests\\phase3_regression.py",
            "# 3. Sinh dự báo ML 30 ngày 2026, 18 tóm tắt Gemini AI và khởi chạy ứng dụng Streamlit Copilot",
            ".\\.venv\\Scripts\\python.exe ai\\forecast_and_anomaly.py",
            ".\\.venv\\Scripts\\python.exe ai\\generate_executive_summaries.py",
            ".\\.venv\\Scripts\\streamlit.exe run ai\\app.py",
            "# 4. Khởi chạy Mage.ai UI (localhost:6789) và Data Catalog dbt docs (localhost:8085)",
            "powershell -ExecutionPolicy Bypass -File .\\scripts\\start_mage_local.ps1",
            ".\\.venv\\Scripts\\python.exe -m dbt.cli.main docs generate --project-dir etl\\dbt_taxi --profiles-dir etl\\dbt_taxi",
            ".\\.venv\\Scripts\\python.exe -m dbt.cli.main docs serve --project-dir etl\\dbt_taxi --profiles-dir etl\\dbt_taxi --port 8085",
            "# 5. Mở dashboards\\powerbi\\NYC_Taxi_BI_Nhom08.pbip bằng Power BI Desktop → chỉnh ExportFolderPath → Refresh → Save .pbix",
        ],
    )

    add_h(doc, "A.2. Danh mục 22 Tệp Xuất Cầu nối BI và AI (data/exports/parquet/)", 2)
    exp_rows = []
    for idx, f in enumerate(step8["exported_files"], start=1):
        kb = f["size_bytes"] / 1024.0
        size_str = f"{fmt_dec(kb / 1024.0, 2)} MB" if kb >= 1024.0 else f"{fmt_dec(kb, 1)} KB"
        exp_rows.append([str(idx), f["file"], f["table"], size_str])
    add_table(
        doc,
        ["STT", "Tên tệp xuất trong data/exports/parquet/", "Nguồn dữ liệu tương ứng", "Dung lượng"],
        exp_rows,
        [1.1, 6.4, 6.2, 2.2],
        "Bảng A.1. Danh mục đầy đủ 22 tệp xuất trung gian (20 Parquet ZSTD và 2 tệp GIS) phục vụ Power BI và AI Copilot",
        font_size=9.3,
        center_cols={0},
        right_cols={3},
    )

    # ==========================================================================
    # INJECT CLICKABLE LOT & LOF ENTRIES
    # ==========================================================================
    lot_cursor = lot_anchor_para._p
    for bm, cap in TABLE_ENTRIES:
        p_entry = add_clickable_entry_with_pageref(doc, bm, cap, size=11.5)
        lot_cursor.addnext(p_entry._p)
        lot_cursor = p_entry._p

    lof_cursor = lof_anchor_para._p
    for bm, cap in FIGURE_ENTRIES:
        p_entry = add_clickable_entry_with_pageref(doc, bm, cap, size=11.5)
        lof_cursor.addnext(p_entry._p)
        lof_cursor = p_entry._p

    for p in doc.paragraphs:
        if p.paragraph_format.alignment == WD_ALIGN_PARAGRAPH.JUSTIFY:
            p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        for r in p.runs:
            sz = r.font.size.pt if r.font.size else 13.0
            set_run_font(r, size=sz, bold=r.bold, italic=r.italic)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(TARGET)
    print(f"SUCCESS: Generated {TARGET}")
    print(f"  Tables: {len(TABLE_ENTRIES)} | Figures: {len(FIGURE_ENTRIES)}")


if __name__ == "__main__":
    build()
