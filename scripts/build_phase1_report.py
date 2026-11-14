"""Build the phase 1 report and metadata from measured evidence.

Retains the supplied cover document, edits a new copy, and leaves sources intact.
"""
from __future__ import annotations
import csv, hashlib, json, sys, math, re
from pathlib import Path
from collections import defaultdict
from copy import deepcopy
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
if (ROOT/'tmp/phase1/deps').exists(): sys.path.insert(0,str(ROOT/'tmp/phase1/deps'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Cm,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION_START
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT

BASE=ROOT/'docs/reports/phase-01-profiling'
E=BASE/'evidence'
FIG=BASE/'figures'
FIG.mkdir(exist_ok=True)
TMP=ROOT/'tmp/phase1'
REF=BASE/'report.docx'
FINAL=BASE/'BaoCao_GiaiDoan1_Nhom08.docx'
S=json.loads((E/'run_summary.json').read_text(encoding='utf-8'))
def read(name): return list(csv.DictReader((E/(name+'.csv')).open(encoding='utf-8-sig')))
monthly=read('monthly_summary'); inv=read('file_inventory'); schemas=read('schema_by_file')
nulls=read('null_profile'); categories=read('category_profile'); qr=read('quality_rules')
NUM={f:read('year_numeric_'+f) for f in ['trip_distance','minutes','fare_amount','total_amount','tip_amount']}
YEARS=['2024','2025']
N={y:sum(int(x['rows']) for x in monthly if x['file_month'].startswith(y)) for y in YEARS}
R=defaultdict(lambda:dict.fromkeys(YEARS,0))
for x in qr:R[x['rule']][x['file_month'][:4]]+=int(x['count'])
NULL=defaultdict(lambda:dict.fromkeys(YEARS,0))
for x in nulls:NULL[x['column'].lower()][x['file_month'][:4]]+=int(x['null_count'])
C=defaultdict(lambda:dict.fromkeys(YEARS,0))
for x in categories:C[(x['column'],x['value'])][x['file_month'][:4]]+=int(x['count'])
def integer(x): return f'{int(x):,}'.replace(',','.')
def dec(x,d=2): return f'{float(x):,.{d}f}'.replace(',','X').replace('.',',').replace('X','.')
def pct(x,n):
    value=100*float(x)/float(n)
    digits=3 if value==0 or value>=.001 else (5 if value<.0001 else 4)
    return dec(value,digits)+'%'
def rowrule(rule): return [integer(R[rule][y])+' ('+pct(R[rule][y],N[y])+')' for y in YEARS]
def savecsv(path,heads,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(heads);w.writerows(rows)

# Project dictionary describes observed fields and keeps original physical names.
descs={
'VendorID':('Mã nhà cung cấp TPEP','Mã định danh; đối chiếu danh mục TLC, không phải mã xe hoặc tài xế.'),
'tpep_pickup_datetime':('Thời điểm bắt đầu tính cước','TIMESTAMP không kèm múi giờ; kiểm tra phạm vi tháng/năm.'),
'tpep_dropoff_datetime':('Thời điểm kết thúc tính cước','Kiểm tra thứ tự so với thời điểm đón.'),
'passenger_count':('Số hành khách được ghi nhận','NULL khác 0; không tự điền 1.'),
'trip_distance':('Quãng đường chuyến xe','Đơn vị mile; kiểm tra 0 và giá trị lớn.'),
'RatecodeID':('Mã loại giá cước','Giữ mã 99 là chưa rõ; NULL là giá trị thiếu.'),
'store_and_fwd_flag':('Cờ lưu rồi truyền dữ liệu','Y hoặc N khi có giá trị.'),
'PULocationID':('Mã vùng đón khách','Ghép với LocationID của lookup.'),
'DOLocationID':('Mã vùng trả khách','Ghép lookup độc lập với vùng đón.'),
'payment_type':('Mã hình thức thanh toán','Mã 0 có trong danh mục TLC hiện hành.'),
'fare_amount':('Tiền cước đồng hồ','USD; khoản âm cần xem xét theo ngữ cảnh.'),
'extra':('Khoản phụ thu','USD; cần kiểm tra ý nghĩa cộng dồn theo vendor.'),
'mta_tax':('Thuế MTA','USD; không nhầm với phụ phí ùn tắc.'),
'tip_amount':('Tiền tip được ghi nhận','USD; không đại diện đầy đủ tip tiền mặt.'),
'tolls_amount':('Phí cầu đường','USD.'),
'improvement_surcharge':('Phụ phí cải thiện dịch vụ','USD.'),
'total_amount':('Tổng tiền được ghi nhận','USD; chưa đồng nhất với doanh thu ròng.'),
'congestion_surcharge':('Phụ phí ùn tắc NYS','USD; có NULL ở nhóm payment_type 0.'),
'Airport_fee':('Phụ phí sân bay','USD; giữ đúng tên cột vật lý trong file.'),
'cbd_congestion_fee':('Phí vùng CBD','USD; chỉ tồn tại trong file 2025 của dự án.')}
dictionary=[]
for name,(meaning,note) in descs.items():
    types={y:sorted({x['type'] for x in schemas if x['file_month'].startswith(y) and x['column'].lower()==name.lower()}) for y in YEARS}
    dictionary.append([name,' / '.join(types['2024']) or 'Không tồn tại',' / '.join(types['2025']) or 'Không tồn tại',meaning,note])
savecsv(ROOT/'metadata/data-dictionary/yellow_taxi_dictionary.csv',['column','type_2024','type_2025','meaning_vi','profiling_note_vi'],dictionary)
savecsv(ROOT/'metadata/data-dictionary/zone_lookup_dictionary.csv',['column','meaning_vi','observed_note_vi'],[
['LocationID','Mã vùng taxi','265 giá trị duy nhất; khóa nối vùng đón/trả'],['Borough','Khu vực hành chính','Gồm cả EWR và giá trị đặc biệt Unknown/N/A'],['Zone','Tên vùng','Dùng để hiển thị; không dùng làm khóa nối'],['service_zone','Nhóm dịch vụ','Nhãn phân loại nguồn; N/A là chuỗi ký tự, không phải NULL']])
savecsv(ROOT/'metadata/data-dictionary/zone_boundary_dictionary.csv',['column','dbf_type','width','decimals','meaning_vi'],[
[f[0],f[1],f[2],f[3],{'OBJECTID':'Mã đối tượng bản đồ','Shape_Leng':'Độ dài hình học trong thuộc tính nguồn','Shape_Area':'Diện tích hình học trong thuộc tính nguồn','zone':'Tên vùng','LocationID':'Khóa nối vùng taxi','borough':'Khu vực hành chính'}[f[0]]] for f in S['boundary']['dbf_fields']])

# Grayscale charts; numerical evidence remains available as CSV.
plt.rcParams.update({'font.family':'Times New Roman','font.size':13,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'black','text.color':'black','xtick.color':'black','ytick.color':'black','savefig.facecolor':'white','axes.facecolor':'white'})
def finish(name):
    plt.tight_layout(pad=1.0);plt.savefig(FIG/name,dpi=220,bbox_inches='tight');plt.close()
fig,ax=plt.subplots(figsize=(7,3.5))
for y,style,marker in [('2024','-','o'),('2025','--','s')]:
    ax.plot(range(1,13),[int(x['rows'])/1e6 for x in monthly if x['file_month'].startswith(y)],color='black',linestyle=style,marker=marker,markersize=4,label=y)
ax.set(xlabel='Tháng của tệp dữ liệu',ylabel='Triệu bản ghi',xticks=range(1,13));ax.legend(frameon=False);ax.grid(axis='y',color='0.85',linewidth=.6);finish('01_monthly_volume.png')
fig,ax=plt.subplots(figsize=(7,3.4))
for y,style,marker in [('2024','-','o'),('2025','--','s')]:
    xs=[x for x in nulls if x['file_month'].startswith(y) and x['column']=='passenger_count']
    ax.plot(range(1,13),[float(x['null_pct']) for x in xs],color='black',linestyle=style,marker=marker,markersize=4,label=y)
ax.set(xlabel='Tháng của tệp dữ liệu',ylabel='Tỷ lệ thiếu số hành khách (%)',xticks=range(1,13));ax.legend(frameon=False);ax.grid(axis='y',color='0.85',linewidth=.6);finish('02_missing_passengers.png')
fig,ax=plt.subplots(figsize=(7,3.3))
labels=['0 Flex Fare','1 Thẻ','2 Tiền mặt','3 Không thu','4 Tranh chấp','5 Không rõ']
for i,y in enumerate(YEARS):
    ax.bar([x+i*.36 for x in range(6)],[100*C[('payment_type',str(x))][y]/N[y] for x in range(6)],width=.34,color='white' if i==0 else '0.65',edgecolor='black',label=y)
ax.set(xticks=[x+.18 for x in range(6)],xticklabels=labels,ylabel='Tỷ lệ bản ghi (%)');ax.tick_params(axis='x',labelsize=11);ax.legend(frameon=False);finish('03_payment_mix.png')
fig,axs=plt.subplots(1,2,figsize=(7,3.4))
for ax,field,label in zip(axs,['trip_distance','minutes'],['Khoảng cách (mile)','Thời lượng (phút)']):
    for i,row in enumerate(NUM[field]):
        ax.plot([float(row['q1']),float(row['q3'])],[i,i],color='black',linewidth=7,solid_capstyle='butt')
        ax.plot(float(row['median']),i,'o',color='white',markeredgecolor='black',markersize=7)
        ax.plot(float(row['p99']),i,'|',color='black',markersize=15)
    ax.set(yticks=[0,1],yticklabels=YEARS,xlabel=label,ylim=(-.6,1.6));ax.grid(axis='x',color='0.85',linewidth=.6)
fig.text(.5,-.03,'Đoạn đậm: Q1–Q3   Chấm tròn: trung vị   Vạch đứng: P99',ha='center',fontsize=11);finish('04_robust_distribution.png')

doc=Document(REF)
sourcehash=hashlib.sha256(REF.read_bytes()).hexdigest()
artifact=f'''# Hợp đồng dựng báo cáo

Reference: {REF.relative_to(ROOT).as_posix()}
SHA256: {sourcehash}
Reference render: tmp/phase1/reference-render/page-1.png (1 trang, đã kiểm tra)
Page system: A4 21,006 x 29,693 cm; bốn lề 2,54 cm; một section, không footer.
Source roles: hai đoạn tên trường/khoa; logo PNG trong bảng đầu; đoạn tiêu đề [TA1]; bảng thông tin môn học, giảng viên, sinh viên và nhóm.
Preserve: toàn bộ thông tin nhóm 08, bốn MSSV/họ tên, giảng viên, logo và dữ liệu nguồn. Logo giữ bytes; được thu nhỏ để vừa tiêu đề mới.
Editable: tiêu đề, lỗi chính tả tên môn, khoảng cách bìa; styles/document/settings/section/relationships để thêm phần nội dung, bảng, hình và footer.
User overrides: Times New Roman 13 cho thân bài; đen trên trắng; mục lục tự động, số trang; đổi tên bài phù hợp giai đoạn 1. Bảng phân công và đánh giá để trống theo chỉ dẫn người dùng.
Typography: thân 13pt, giãn dòng 1,3; Heading 1 15pt bold, Heading 2 13pt bold; caption 12pt; bảng 13pt, trắng, viền đen, không chiều cao cố định, lặp hàng đầu.
Flow: bìa; mục lục; tóm tắt; phạm vi/phương pháp; nguồn/schema/dictionary; kết quả profiling; chất lượng/đề xuất; kết luận; tài liệu tham khảo; phụ lục bằng chứng và bảng phân công.
Fields: TOC + PAGE. Cached TOC will be verified against PDF page positions; updateFields enabled for Word. Source is not overwritten.
Fidelity: image1.png retained byte-for-byte, thông tin nhóm giữ nguyên; khác biệt bìa chỉ ở tiêu đề, font, khoảng cách và kích thước logo được người dùng cho phép.
'''
(TMP/'artifact.md').write_text(artifact,encoding='utf-8')
def font(run,size=13,bold=None):
    run.font.name='Times New Roman';run.font.size=Pt(size);run.font.color.rgb=RGBColor(0,0,0)
    if bold is not None:run.bold=bold
    rp=run._element.get_or_add_rPr()
    rf=rp.find(qn('w:rFonts'))
    if rf is None:rf=OxmlElement('w:rFonts');rp.insert(0,rf)
    for k in ('ascii','hAnsi','eastAsia','cs'):rf.set(qn('w:'+k),'Times New Roman')
    for attr in list(rf.attrib):
        if 'Theme' in attr:del rf.attrib[attr]
    color=rp.find(qn('w:color'))
    if color is not None:
        for attr in list(color.attrib):
            if attr!=qn('w:val'):del color.attrib[attr]

for s in doc.styles:
    if s.type in (1,2):
        try:s.font.name='Times New Roman';s.font.size=Pt(13);s.font.color.rgb=RGBColor(0,0,0)
        except AttributeError:pass
normal=doc.styles['Normal'];normal.paragraph_format.line_spacing=1.3;normal.paragraph_format.space_after=Pt(6)
for name,size in [('Title',16),('Heading 1',15),('Heading 2',13),('Heading 3',13)]:
    st=doc.styles[name];st.font.size=Pt(size);st.font.bold=True;st.font.color.rgb=RGBColor(0,0,0);st.paragraph_format.keep_with_next=True
    st.paragraph_format.space_before=Pt(12);st.paragraph_format.space_after=Pt(6)
    if name=='Heading 1':st.paragraph_format.page_break_before=True
for p in doc.paragraphs:
    for run in p.runs:font(run)
    if '[TA1]' in p.text:
        p.clear();p.style='Title';p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        for i,text in enumerate(['BÁO CÁO GIAI ĐOẠN 1','MÔ TẢ NGUỒN DỮ LIỆU VÀ KHẢO SÁT CHẤT LƯỢNG DỮ LIỆU','NYC YELLOW TAXI 2024–2025']):
            if i:p.add_run().add_break()
            font(p.add_run(text),16,True)
        p.paragraph_format.space_before=Pt(16);p.paragraph_format.space_after=Pt(16);p.paragraph_format.line_spacing=1.15
for shape in doc.inline_shapes:
    ratio=shape.height/shape.width;shape.width=Cm(5.2);shape.height=int(shape.width*ratio)
# Source logo may be a drawing inside a table; python-docx handles its inline size.
for t in doc.tables:
    for row in t.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                if 'Hệ thông' in p.text:
                    p.text=p.text.replace('Hệ thông','Hệ thống')
                for run in p.runs:font(run)

bodysection=doc.add_section(WD_SECTION_START.NEW_PAGE)
bodysection.header.is_linked_to_previous=False;bodysection.footer.is_linked_to_previous=False
bodysection.page_width=Cm(21.0);bodysection.page_height=Cm(29.7)
for attr in ['top_margin','bottom_margin','left_margin','right_margin']:setattr(bodysection,attr,Cm(2.54))
bodysection.footer_distance=Cm(1.2)
pg=OxmlElement('w:pgNumType');pg.set(qn('w:start'),'1');bodysection._sectPr.append(pg)
p=bodysection.footer.paragraphs[0];p.alignment=WD_ALIGN_PARAGRAPH.CENTER
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');run=OxmlElement('w:r');txt=OxmlElement('w:t');txt.text='1';run.append(txt);field.append(run);p._p.append(field)
update=OxmlElement('w:updateFields');update.set(qn('w:val'),'true');doc.settings.element.append(update)

HEADINGS=[]
def title(text):
    p=doc.add_paragraph(text);p.style='Title';p.paragraph_format.space_before=Pt(0);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    return p
def h(text,level=1):
    p=doc.add_heading(text,level=level)
    # Stable bookmarks allow a cached, clickable TOC while retaining the TOC field.
    index=len(HEADINGS)+1;name='sec_'+str(index)
    b=OxmlElement('w:bookmarkStart');b.set(qn('w:id'),str(index));b.set(qn('w:name'),name)
    e=OxmlElement('w:bookmarkEnd');e.set(qn('w:id'),str(index));p._p.insert(0,b);p._p.append(e)
    HEADINGS.append({'text':text,'level':level,'bookmark':name})
    return p
def para(text,bold=False):
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
    font(p.add_run(text),13,bold)
    p.paragraph_format.widow_control=True
    return p
def bullet(text):
    p=doc.add_paragraph('• '+text);p.paragraph_format.left_indent=Cm(.4);p.paragraph_format.first_line_indent=Cm(-.3)
    for r in p.runs:font(r)
    return p
TABLE=0
def table(headers,rows,widths,caption=None):
    global TABLE
    if caption:
        TABLE+=1;p=doc.add_paragraph(f'Bảng {TABLE}. {caption}');p.paragraph_format.keep_with_next=True;p.paragraph_format.space_before=Pt(8)
        mark=OxmlElement('w:bookmarkStart');mark.set(qn('w:id'),str(1000+TABLE));mark.set(qn('w:name'),f'table_{TABLE}');p._p.insert(0,mark)
        endmark=OxmlElement('w:bookmarkEnd');endmark.set(qn('w:id'),str(1000+TABLE));p._p.append(endmark)
        for run in p.runs:font(run,12,True)
    t=doc.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    for i,w in enumerate(widths):t.columns[i].width=Cm(w)
    for i,x in enumerate(headers):t.rows[0].cells[i].text=str(x)
    for data in rows:
        cells=t.add_row().cells
        for i,x in enumerate(data):cells[i].text=str(x)
    for row in t.rows:
        trPr=row._tr.get_or_add_trPr();no=OxmlElement('w:cantSplit');trPr.append(no)
        for i,cell in enumerate(row.cells):
            cell.width=Cm(widths[i]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            tcpr=cell._tc.get_or_add_tcPr();shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'FFFFFF');tcpr.append(shade)
            margins=OxmlElement('w:tcMar')
            for side,value in [('top','75'),('bottom','75'),('left','85'),('right','85')]:
                x=OxmlElement('w:'+side);x.set(qn('w:w'),value);x.set(qn('w:type'),'dxa');margins.append(x)
            tcpr.append(margins)
            for p in cell.paragraphs:
                p.paragraph_format.space_after=Pt(0);p.paragraph_format.space_before=Pt(0);p.paragraph_format.line_spacing=1.1
                p.alignment=WD_ALIGN_PARAGRAPH.LEFT if i==0 or len(str(p.text))>40 else WD_ALIGN_PARAGRAPH.CENTER
                for run in p.runs:font(run,13,row==t.rows[0])
    for cell in t.rows[0].cells:
        for p in cell.paragraphs:
            for run in p.runs:run.bold=True
    repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
    borders=OxmlElement('w:tblBorders')
    for side in ['top','left','bottom','right','insideH','insideV']:
        x=OxmlElement('w:'+side);x.set(qn('w:val'),'single');x.set(qn('w:sz'),'4');x.set(qn('w:color'),'000000');borders.append(x)
    t._tbl.tblPr.append(borders)
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
    return t
def figure(name,caption):
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.keep_with_next=True
    p.add_run().add_picture(str(FIG/name),width=Cm(15.5))
    p=doc.add_paragraph(caption);p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    figure_no=int(caption.split('.')[0].replace('Hình ',''))
    mark=OxmlElement('w:bookmarkStart');mark.set(qn('w:id'),str(2000+figure_no));mark.set(qn('w:name'),f'figure_{figure_no}');p._p.insert(0,mark)
    endmark=OxmlElement('w:bookmarkEnd');endmark.set(qn('w:id'),str(2000+figure_no));p._p.append(endmark)
    for r in p.runs:font(r,12)

title('MỤC LỤC')
tocp=doc.add_paragraph()
begin=OxmlElement('w:fldChar');begin.set(qn('w:fldCharType'),'begin');rr=OxmlElement('w:r');rr.append(begin);tocp._p.append(rr)
instr=OxmlElement('w:instrText');instr.set(qn('xml:space'),'preserve');instr.text=' TOC \\o "1-2" \\h \\z \\u '
rr=OxmlElement('w:r');rr.append(instr);tocp._p.append(rr)
sep=OxmlElement('w:fldChar');sep.set(qn('w:fldCharType'),'separate');rr=OxmlElement('w:r');rr.append(sep);tocp._p.append(rr)
toc_end=doc.add_paragraph();end=OxmlElement('w:fldChar');end.set(qn('w:fldCharType'),'end');rr=OxmlElement('w:r');rr.append(end);toc_end._p.append(rr)
tocp._p.set(qn('w:rsidR'),'00ABC001');toc_end._p.set(qn('w:rsidR'),'00ABC002')

h('Tóm tắt')
para(f'Nhóm 08 khảo sát ba nguồn dữ liệu NYC Yellow Taxi cho hai năm 2024 và 2025. Tập dữ liệu chuyến xe gồm {integer(S["rows"])} bản ghi trong 24 file Parquet, kết hợp bảng tra cứu 265 vùng và Shapefile 263 vùng. Toàn bộ thống kê chất lượng và phát hiện trùng được tính trên toàn bộ dữ liệu, không lấy mẫu.')
para('Dữ liệu đủ để tiếp tục phân tích sau khi thống nhất quy tắc chất lượng, nhưng chưa nên dùng trực tiếp để tính tổng hành khách, tốc độ hoặc các chỉ tiêu tiền tệ mà không kiểm soát giá trị thiếu và ngoại lệ. Năm 2025 có thêm cột phí CBD; cơ cấu dữ liệu thiếu và phân bố thanh toán cũng thay đổi đáng kể so với 2024.')
table(['Chỉ tiêu','2024','2025'],[
['Số bản ghi theo năm của tệp dữ liệu',integer(N['2024']),integer(N['2025'])],
['Số cột mỗi file','19','20'],
['Thiếu passenger_count',*[integer(NULL['passenger_count'][y])+' ('+pct(NULL['passenger_count'][y],N[y])+')' for y in YEARS]],
['Thời lượng bằng 0',*rowrule('zero_duration')],
['total_amount âm',*rowrule('negative_total')],
['Vùng đón/trả không khớp lookup','0 / 0','0 / 0'],
['Bản ghi dư do trùng hoàn toàn','4','1']], [7.3,4.31,4.31], 'Các kết quả chính trên dữ liệu thô')
para('Chỉ có 5 bản ghi dư do trùng hoàn toàn trên toàn bộ tập dữ liệu. Tuy nhiên, bộ thuộc tính vendor, thời điểm đón/trả và vùng đón/trả vẫn lặp trong nhiều bản ghi khác nhau; bộ này không đủ để khẳng định một mã định danh chuyến duy nhất. Hai mã vùng 264 và 265 là giá trị đặc biệt trong lookup và không có hình học, cần thể hiện riêng khi lập bản đồ.')
para('Báo cáo tập trung mô tả nguồn, cấu trúc, phân bố, thiếu dữ liệu, trùng lặp và bất thường. Kết quả là cơ sở cho thiết kế DDS và quy tắc ETL ở giai đoạn sau; chưa làm sạch, loại dòng hay nạp dữ liệu vào kho.')

h('1. Giới thiệu')
h('1.1. Mục tiêu và phạm vi',2)
para('Theo thông báo Moodle, giai đoạn 1 yêu cầu mô tả dữ liệu và khảo sát chất lượng dữ liệu trên hai năm bất kỳ. Nhóm chọn trọn năm 2024 và 2025, mỗi năm đủ 12 tệp tháng. Đề bài môn học yêu cầu khảo sát nguồn và phân tích bất thường dữ liệu [1]. Việc chọn hai năm liên tiếp hỗ trợ phát hiện thay đổi cấu trúc và so sánh mức độ đầy đủ giữa các giai đoạn.')
para('Đơn vị thống kê là bản ghi chuyến xe trong tệp nguồn. “Tháng của tệp dữ liệu” là tháng ghi trong tên tệp Parquet; “tháng đón khách” được rút từ tpep_pickup_datetime của từng chuyến. Các bảng và hình theo tháng trong báo cáo sử dụng tháng của tệp dữ liệu, trừ khi ghi rõ theo thời điểm đón khách. Một số chuyến có thời điểm đón nằm ngoài tháng của tệp; các dòng này vẫn được giữ để đánh giá chất lượng.')
h('2. Mô tả nguồn dữ liệu')
h('2.1. Dữ liệu chuyến xe Yellow Taxi',2)
para('Dữ liệu chuyến xe được TLC công bố từ báo cáo của nhà cung cấp công nghệ. Một dòng mô tả một chuyến với thời điểm, vùng đón/trả, quãng đường và các khoản tiền [2]. Dữ liệu không có mã chuyến duy nhất, mã xe hoặc mã tài xế trong schema đang khảo sát, nên không thể xác minh mọi dòng bằng một định danh thực thể độc lập.')
table(['Đặc điểm','Giá trị'],[
['Vị trí nguồn','data/Yellow Taxi Trip Record Data/2024/ và 2025/'],['Định dạng','Parquet, 24 file tháng'],['Tổng dòng',integer(S['rows'])],['Dung lượng Parquet',dec(S['parquet_bytes']/1e9,3)+' GB thập phân'],['2024',integer(N['2024'])+' dòng; 19 cột/file'],['2025',integer(N['2025'])+' dòng; 20 cột/file']], [4.4,11.52], 'Phạm vi dữ liệu chuyến xe cục bộ')
para('Tài liệu TLC cho biết schema từ 2025 bổ sung cbd_congestion_fee [2]. Kiểm tra trực tiếp xác nhận cột này có trong cả 12 file 2025 và không có trong 12 file 2024. Ngữ nghĩa phân tích tiền phải phân biệt cước, tip, thuế/phụ phí và tổng tiền, tránh coi tổng thanh toán thô là doanh thu ròng.')
h('2.2. Bảng tra cứu vùng taxi',2)
para('File data/Taxi Zones Lookup/taxi+_zone_lookup.csv gồm 265 dòng và 4 cột. LocationID có 265 giá trị duy nhất, không NULL và không trùng; các cột còn lại không có NULL hoặc chuỗi trống. Tên cột và mã vùng được giữ nguyên khi đọc.')
table(['Borough trong nguồn','Số dòng'],[[x['Borough'],integer(x['rows'])] for x in read('lookup_profile')],[10,5.92], 'Phân bố vùng trong bảng tra cứu')
para('LocationID 264 có Borough = Unknown, Zone = N/A. LocationID 265 có Borough = N/A, Zone = Outside of NYC. Đây là hai nhãn đặc biệt hợp lệ trong bảng tra cứu; không được tự gán vào một trong năm borough NYC. EWR cũng là nhóm riêng trong nguồn.')
h('2.3. Ranh giới vùng taxi',2)
para('Bộ Shapefile giữ nguyên 5 thành phần .shp, .shx, .dbf, .prj và .cpg. Kiểm tra đọc được 263 đối tượng polygon, 263 LocationID duy nhất, không hình học rỗng và không hình học không hợp lệ theo phép kiểm tra Shapely. Tên vùng và borough khớp hoàn toàn với lookup cho các mã có hình học.')
para('Tệp .prj xác định hệ tọa độ NAD83 / New York Long Island (ftUS), EPSG 2263, đơn vị US survey foot. Đây không phải kinh độ/vĩ độ WGS84. Nếu công cụ hiển thị yêu cầu EPSG 4326, bước chuyển hệ tọa độ phải được thực hiện có chủ đích ở giai đoạn triển khai; không diễn giải tọa độ hiện tại như độ địa lý.')
table(['Thành phần','Vai trò'],[['.shp','Hình học vùng'],['.shx','Chỉ mục hình học'],['.dbf','Thuộc tính của từng vùng'],['.prj','Định nghĩa hệ tọa độ'],['.cpg','Thông tin bảng mã ký tự']], [3,12.92], 'Thành phần bộ Shapefile hiện có')
h('2.4. Quan hệ giữa các nguồn',2)
para('PULocationID của chuyến nối với LocationID trong lookup để bổ sung tên vùng và borough đón; DOLocationID nối độc lập để bổ sung thông tin trả. Khi cần bản đồ, LocationID của lookup nối với LocationID trong Shapefile. Khóa lookup là duy nhất nên phép nối đúng không làm nhân số dòng chuyến.')
table(['Kiểm tra','Kết quả'],[['Khóa vùng đón không thuộc lookup','0 dòng trong cả hai năm'],['Khóa vùng trả không thuộc lookup','0 dòng trong cả hai năm'],['Mã có trong lookup nhưng thiếu hình học','264 và 265'],['Mã có hình học nhưng không có lookup','Không có'],['Tên vùng hoặc borough lệch giữa lookup và hình học','0 đối tượng']], [8,7.92], 'Tính nhất quán khi ghép nguồn')
geo=read('zone_mapping_coverage')
table(['Năm file','Đón không có hình học','Trả không có hình học'],[[x['file_year'],integer(x['pickup_without_geometry'])+' ('+pct(x['pickup_without_geometry'],x['rows'])+')',integer(x['dropoff_without_geometry'])+' ('+pct(x['dropoff_without_geometry'],x['rows'])+')'] for x in geo],[2.2,6.86,6.86], 'Các dòng không thể gán trực tiếp vào polygon')
para('Thiếu polygon không đồng nghĩa với khóa ngoại sai: toàn bộ các dòng trong bảng trên vẫn khớp lookup. Khi lập bản đồ cần giữ tổng số chuyến và trình bày một nhóm không xác định/ngoài NYC bên cạnh các vùng vẽ được, tránh làm mất dòng khỏi tổng thống kê.')

h('2.5. Cấu trúc và từ điển dữ liệu',2)
h('2.5.1. So sánh cấu trúc theo năm',2)
schema_types=[]
for name in ['VendorID','passenger_count','RatecodeID','payment_type','PULocationID','tpep_pickup_datetime','trip_distance','cbd_congestion_fee']:
    d=next(x for x in dictionary if x[0]==name);schema_types.append(d[:3])
table(['Trường','Kiểu 2024','Kiểu 2025'],schema_types,[6.3,4.81,4.81], 'Kiểu suy ra từ metadata Parquet theo năm')
para('Kiểu dữ liệu trong bảng là kiểu được bộ đọc DuckDB ánh xạ từ metadata Parquet, không phải kiểu SQL Server đã thiết kế. Bằng chứng schema_by_file.csv lưu tên, thứ tự và kiểu của từng cột trong từng file; khi chuyển sang kho dữ liệu cần xác định kiểu đích, độ chính xác tiền tệ và chính sách NULL riêng.')
h('2.5.2. Từ điển trường dữ liệu chuyến xe',2)
para('Bảng sau tóm lược ý nghĩa trường và lưu ý được rút ra khi khảo sát. Ngữ nghĩa gốc tham chiếu TLC [3]; kiểu và mức độ đầy đủ dựa trên file cục bộ. Bản CSV đi kèm lưu đầy đủ kiểu theo hai năm và ghi chú chi tiết.')
table(['Trường nguồn','Ý nghĩa','Lưu ý khảo sát'],[[d[0],d[3],d[4]] for d in dictionary],[5.1,4.2,6.62], 'Từ điển dữ liệu Yellow Taxi')
h('2.5.3. Danh mục mã và thuộc tính vùng',2)
para('Danh mục TLC ngày 18/03/2025 mô tả VendorID 1, 2, 6, 7; mã 2 được ghi là Curb Mobility. Trong phạm vi 2024–2025, không nên gán cứng chỉ hai vendor CMT và VTS theo ví dụ của đề mà bỏ qua mã nguồn quan sát được. Mã thanh toán 0 là Flex Fare, 1 là thẻ, 2 là tiền mặt, 3 là không thu tiền, 4 là tranh chấp, 5 là chưa rõ, 6 là hủy. RatecodeID nhận các mã 1–6 và 99; 99 biểu thị chưa rõ [3].')
table(['Nguồn','Các trường'],[['Lookup','LocationID, Borough, Zone, service_zone'],['Boundary','OBJECTID, Shape_Leng, Shape_Area, zone, LocationID, borough']], [3.2,12.72], 'Thuộc tính nguồn vùng')
para('LocationID là khóa ghép; tên vùng không thay thế khóa vì có thể thay đổi hoặc không phù hợp làm định danh. Shape_Leng và Shape_Area là thuộc tính hình học nguồn, cần lưu cùng mô tả hệ tọa độ khi sử dụng. Từ điển riêng cho lookup và boundary được lưu cùng metadata của dự án.')

h('3. Phương pháp khảo sát')
h('3.1. Quy trình khảo sát',2)
for x in ['Lập danh mục nguồn và SHA-256 trước khi đọc; xác nhận 24 file tháng và đủ thành phần Shapefile.','Kiểm tra schema từng file, đếm dòng thực đọc và đối chiếu số dòng trong metadata Parquet.','Đếm NULL, phân bố mã phân loại, thống kê số, phân vị chính xác và quy tắc chất lượng trên toàn bộ bản ghi.','So sánh trùng toàn dòng trong từng file và toàn bộ 24 file; khảo sát riêng bộ thuộc tính khóa ứng viên.','Kiểm tra khóa lookup, hình học và hệ tọa độ; đối chiếu mã, tên vùng và borough giữa ba nguồn.','Lưu bằng chứng tổng hợp và kiểm tra lại SHA-256 nguồn sau khi chạy.']:bullet(x)
para('DuckDB được dùng như bộ máy truy vấn trong tiến trình để đọc Parquet, không tạo database ứng dụng. Truy vấn phân tích chỉ đọc nguồn; vùng tạm hỗ trợ phép nhóm lớn. Python xử lý metadata và dựng báo cáo; pyshp, Shapely và pyproj kiểm tra Shapefile. Phiên bản thư viện và mã nguồn được lưu để có thể chạy lại.')
h('3.2. Định nghĩa phép đo',2)
para('Tỷ lệ thiếu của một trường bằng số NULL chia tổng dòng trong các file thực sự có trường đó. Cột cbd_congestion_fee không có ở 2024 được ghi là không tồn tại trong schema, không được tính thành 41 triệu giá trị thiếu. Chuỗi N/A trong lookup được giữ như một nhãn nguồn, không tự chuyển thành NULL.')
para('Thời lượng phút = (thời điểm trả − thời điểm đón) tính theo giây rồi chia 60. Tốc độ mph = khoảng cách mile / (thời lượng phút / 60), chỉ xét khi khoảng cách và thời lượng đều dương. Timestamp nguồn không có thông tin múi giờ; báo cáo không tự gán UTC hay chuyển múi giờ. Chưa hiệu chỉnh ảnh hưởng của giờ mùa hè.')
para('Q1, trung vị, Q3, P01 và P99 được tính bằng quantile_cont trên toàn bộ tập tương ứng. Cờ IQR ngoài [Q1 − 1,5 × IQR; Q3 + 1,5 × IQR] được tính riêng từng tháng và từng biến. Ngoại lệ thống kê chỉ là dấu hiệu cần xem xét; nó không chứng minh một chuyến là sai. Các ví dụ bất thường chỉ gồm tối đa 3 dòng mỗi quy tắc mỗi file và không dùng để suy rộng tỷ lệ.')
para('Bản ghi trùng hoàn toàn là bản ghi bằng nhau trên tất cả các cột nguồn sau khi ghép schema theo tên; NULL được nhóm cùng NULL. So sánh toàn tập không dùng riêng một giá trị hash làm bằng chứng bằng nhau. Các quy tắc chất lượng có thể giao nhau, vì vậy không cộng các số đếm riêng để suy ra tổng số dòng lỗi.')

h('4. Kết quả khảo sát dữ liệu chuyến xe')
h('4.1. Quy mô và độ phủ thời gian',2)
table(['Tháng','Số dòng 2024','Số dòng 2025'],[[str(m),integer(next(x['rows'] for x in monthly if x['file_month']==f'2024-{m:02}')),integer(next(x['rows'] for x in monthly if x['file_month']==f'2025-{m:02}'))] for m in range(1,13)],[2.3,6.81,6.81], 'Số bản ghi theo tháng của tệp dữ liệu; nguồn: monthly_summary.csv')
figure('01_monthly_volume.png','Hình 1. Số bản ghi theo tháng của tệp dữ liệu')
para('Nguồn: file_inventory.csv và monthly_summary.csv. Tháng được xác định theo tên tệp Parquet; mỗi điểm biểu thị số bản ghi thực đọc trong một tệp tháng.')
growth=100*(N['2025']/N['2024']-1)
para(f'Tổng số dòng trong các tệp năm 2025 cao hơn năm 2024 khoảng {dec(growth)}%. Đây là so sánh quy mô dữ liệu thô theo năm của tệp nguồn, chưa phải kết luận về tăng trưởng nhu cầu vận tải sau khi làm sạch. Tệp tháng 5/2025 có {integer(next(x["rows"] for x in monthly if x["file_month"]=="2025-05"))} dòng, lớn nhất trong 24 tệp khảo sát.')
para('Kiểm tra lịch đón khách có đủ 731 ngày trong khoảng 01/01/2024–31/12/2025, gồm 366 ngày năm nhuận 2024 và 365 ngày 2025. Ngoài ra vẫn có dòng mang thời điểm ngoài phạm vi; tên file không bảo đảm mọi giá trị thời gian trong file hợp lệ.')
table(['Kiểm tra thời gian','2024','2025'],[['Thời điểm đón ngoài tháng của tệp',*rowrule('pickup_outside_file_month')],['Thời điểm đón ngoài 2024–2025',*rowrule('pickup_outside_selected_years')],['Trả trước đón',*rowrule('dropoff_before_pickup')],['Thời lượng bằng 0',*rowrule('zero_duration')],['Thời lượng trên 180 phút',*rowrule('duration_over_180min_review')]],[7.3,4.31,4.31], 'Các dấu hiệu cần xem xét về thời gian')
min_pick=min(x['min_pickup'] for x in monthly);max_pick=max(x['max_pickup'] for x in monthly)
para(f'Thời điểm đón nhỏ nhất quan sát được là {min_pick}, lớn nhất là {max_pick}. Những mốc ngoài phạm vi cần được cách ly để xác minh, đồng thời phân biệt sai năm rõ ràng với chuyến sát ranh giới tháng. Không sửa ngày giờ bằng cách ép về tháng của tên file.')
h('4.2. Giá trị thiếu và tính đầy đủ',2)
missingrows=[]
for name in ['passenger_count','RatecodeID','store_and_fwd_flag','congestion_surcharge','Airport_fee']:
    missingrows.append([name,*[integer(NULL[name.lower()][y])+' ('+pct(NULL[name.lower()][y],N[y])+')' for y in YEARS]])
table(['Trường có NULL','2024','2025'],missingrows,[6.0,4.96,4.96], 'Giá trị thiếu trên các trường tồn tại trong cả hai năm')
para('Các trường còn lại có trong schema của từng năm không ghi nhận NULL; cbd_congestion_fee có đủ giá trị trên các file 2025. Năm trường ở bảng trên có cùng số NULL. Phân tích giao nhau xác nhận ba trường passenger_count, RatecodeID và store_and_fwd_flag cùng thiếu đúng trên nhóm payment_type = 0; tất cả các nhóm thanh toán khác có đủ ba trường này trong bộ dữ liệu khảo sát.')
figure('02_missing_passengers.png','Hình 2. Tỷ lệ thiếu số hành khách theo tháng của tệp dữ liệu')
para('Nguồn: null_profile.csv. Mỗi tỷ lệ bằng số bản ghi có passenger_count là NULL chia cho tổng bản ghi trong cùng tệp tháng. Tháng trên trục ngang lấy từ tên tệp; một số chuyến có thời điểm đón nằm ngoài tháng này.')
para(f'Tỷ lệ thiếu số hành khách tăng từ {pct(NULL["passenger_count"]["2024"],N["2024"])} lên {pct(NULL["passenger_count"]["2025"],N["2025"])}. Mối liên hệ với payment_type = 0 cho thấy dữ liệu thiếu có cấu trúc theo nhóm bản ghi, chưa đủ căn cứ xem là thiếu ngẫu nhiên. Đây là quan sát đồng biến, không chứng minh nguyên nhân phát sinh ở hệ thống nguồn.')
para('Không điền passenger_count bằng 0 hoặc 1 cho các dòng thiếu: 0 là một giá trị thực đã tồn tại và 1 là một giả định chưa được xác minh. Khi báo cáo hành khách cần công bố độ phủ, tổng quan sát được và số chuyến chưa rõ hành khách. RatecodeID thiếu và mã 99 cũng cần giữ thành hai trạng thái phân biệt.')
h('4.3. Phân bố các trường phân loại',2)
for col,vals,cap in [('VendorID',['1','2','6','7'],'Phân bố vendor thực tế'),('payment_type',['0','1','2','3','4','5','6'],'Phân bố mã thanh toán'),('passenger_count',['<NULL>','0','1','2','3','4','5','6','7','8','9'],'Phân bố số hành khách')]:
    table([col,'2024','2025'],[[v,*[integer(C[(col,v)][y])+' ('+pct(C[(col,v)][y],N[y])+')' for y in YEARS]] for v in vals],[4.6,5.66,5.66],cap)
figure('03_payment_mix.png','Hình 3. Cơ cấu mã thanh toán trên dữ liệu thô')
para('VendorID 2 chiếm tỷ trọng lớn nhất ở cả hai năm; mã 6 và 7 tuy nhỏ vẫn thực sự tồn tại. Các mã vendor, payment_type và RatecodeID không thiếu đều thuộc danh mục đang đối chiếu. Không có mã 6 ở payment_type trong dữ liệu này; số 0 trong bảng thể hiện không quan sát được, không phải dữ liệu bị thiếu.')
para('Số hành khách bằng 0 hoặc lớn hơn 6 là nhóm cần kiểm tra nghiệp vụ, không tự động xóa. Bản ghi hoàn/hủy, thông tin nhập từ nguồn và cấu trúc dịch vụ có thể ảnh hưởng việc diễn giải. Bằng chứng category_profile.csv lưu đủ các mã RatecodeID, cờ lưu rồi truyền và cả 265 mã vùng theo từng tháng.')
h('4.4. Phân bố biến số và ngoại lệ thống kê',2)
statsrows=[]
for field,label in [('trip_distance','Khoảng cách mile'),('minutes','Thời lượng phút'),('total_amount','Tổng tiền USD')]:
    for x in NUM[field]:statsrows.append([label,x['file_year'],dec(x['median']),dec(x['p99']),dec(x['max'])])
table(['Biến','Năm','Trung vị','P99','Lớn nhất'],statsrows,[4.3,1.7,2.7,2.7,4.52],'Trung vị phân vị cao và cực trị toàn năm')
figure('04_robust_distribution.png','Hình 4. Phân bố bền vững của khoảng cách và thời lượng')
para('Trung vị khoảng cách chỉ khoảng 1,76–1,85 mile, trong khi cực đại gần 400 nghìn mile. Các cực trị không đại diện cho chuyến thông thường và có thể làm lệch giá trị trung bình. Báo cáo vì vậy dùng trung vị và phân vị kèm cực trị, giữ dữ liệu thô để truy vết thay vì cắt ngọn ngay trong giai đoạn khảo sát.')
para('Không ghi nhận khoảng cách âm, nhưng có khoảng cách bằng 0, chuyến rất dài và tốc độ suy ra cao. Tốc độ chỉ tính trên dòng khoảng cách/thời lượng dương; kiểm tra này vẫn chịu ảnh hưởng của sai timestamp hoặc sai khoảng cách. Các ngưỡng 100 mile, 180 phút, 80 mph và 500 USD được chọn làm ngưỡng rà soát ban đầu của nhóm, không phải ngưỡng bắt buộc do giảng viên hay TLC quy định.')
table(['Dấu hiệu rà soát','2024','2025'],[['Khoảng cách bằng 0',*rowrule('zero_distance')],['Khoảng cách trên 100 mile',*rowrule('distance_over_100mi_review')],['Tốc độ trên 80 mph',*rowrule('speed_over_80mph_review')],['Tổng tiền trên 500 USD',*rowrule('total_over_500usd_review')],['Hành khách ngoài khoảng 0–6',*rowrule('passenger_outside_0_to_6_review')]],[7.3,4.31,4.31],'Các ngưỡng rà soát ngoại lệ do nhóm đề xuất')
para('numeric_profile.csv lưu min, max, mean, độ lệch chuẩn, P01, Q1, trung vị, Q3, P99 và số dòng bị cờ IQR theo tháng cho các trường số. Không cộng các số cờ IQR giữa các biến vì một dòng có thể bị cờ ở nhiều biến. Kiểm tra số không hữu hạn trên các biến số được khảo sát không phát hiện trường hợp nào.')
h('4.5. Trùng lặp và khóa ứng viên',2)
dups=[x for x in read('duplicates_by_file') if int(x['excess_rows'])]
table(['File tháng','Nhóm trùng','Dòng tham gia','Dòng dư'],[[x['file_month'],integer(x['groups']),integer(x['participating_rows']),integer(x['excess_rows'])] for x in dups],[4.1,3.5,4.2,4.12],'Trùng hoàn toàn trên tất cả cột nguồn')
para(f'Kiểm tra toàn bộ 24 file cho kết quả {integer(S["global_duplicates"]["groups"])} nhóm trùng hoàn toàn, {integer(S["global_duplicates"]["participating_rows"])} dòng tham gia và {integer(S["global_duplicates"]["excess_rows"])} dòng dư. Không có nhóm trùng hoàn toàn xuất hiện ở nhiều file. Dòng dư được hiểu là tổng (số dòng trong nhóm − 1), khác số dòng tham gia nhóm trùng.')
para(f'Bộ thuộc tính (VendorID, tpep_pickup_datetime, tpep_dropoff_datetime, PULocationID, DOLocationID) tạo {integer(S["candidate_key_duplicates"]["groups"])} nhóm lặp, với {integer(S["candidate_key_duplicates"]["excess_rows"])} dòng vượt quá một dòng mỗi nhóm. Tuy nhiên, các dòng có cùng bộ này có thể khác cước, thanh toán, khoảng cách hoặc trường khác. Không coi tất cả là chuyến trùng và không dùng bộ này như khóa duy nhất khi chưa xác minh.')
para('Ở giai đoạn sau cần phân biệt chống nạp lặp cùng file/batch với quyết định loại bản ghi nguồn giống nhau. Có thể dùng định danh kỹ thuật gắn với file và vị trí dòng để truy vết, nhưng thiết kế khóa fact và chính sách hợp nhất thuộc giai đoạn DDS/ETL, chưa được triển khai tại đây.')
h('4.6. Các khoản tiền và tính nhất quán',2)
table(['Dấu hiệu tiền tệ','2024','2025'],[['fare_amount âm',*rowrule('negative_fare')],['total_amount âm',*rowrule('negative_total')],['total_amount bằng 0',*rowrule('zero_total')],['tip_amount âm',*rowrule('negative_tip')]],[7.3,4.31,4.31],'Các khoản tiền cần kiểm tra theo ngữ cảnh')
para('Khoản tiền âm có thể liên quan bản ghi điều chỉnh, hoàn tiền hoặc bất thường nguồn; chỉ từ file hiện có chưa thể xác nhận nguyên nhân cho từng dòng. Tự động xóa toàn bộ khoản âm sẽ thay đổi tổng tiền và có nguy cơ loại bỏ thông tin điều chỉnh hợp lệ. Cần giữ nguyên, phân loại và thống nhất cách sử dụng cho từng chỉ tiêu.')
para('Nhóm thử kiểm tra phần dư: total_amount trừ tổng fare_amount, extra, mta_tax, tip_amount, tolls_amount, improvement_surcharge, congestion_surcharge, Airport_fee và cbd_congestion_fee khi cột này tồn tại. Chỉ kiểm tra dòng có đủ mọi thành phần trong schema của năm; ngưỡng sai khác là trên 0,01 USD với dung sai số thực nhỏ.')
table(['Năm','Dòng đủ thành phần','Phần dư vượt ngưỡng','Tỷ lệ trên dòng đủ'],[[y,integer(R['amount_residual_over_001_complete'][y]),integer(R['amount_residual_over_001'][y]),pct(R['amount_residual_over_001'][y],R['amount_residual_over_001_complete'][y])] for y in YEARS],[1.7,4.6,4.6,5.02],'Phép thử cộng các khoản tiền')
para('Phần dư không đủ để khẳng định total_amount sai. Chẩn đoán theo vendor cho thấy vendor 1 có phần dư thường gặp −2,50 USD trong 2024 (7.546.625 dòng), và −3,25 USD trong 2025 (5.143.455 dòng). Đây là dấu hiệu quy ước biểu diễn/phụ thu cần xác minh theo vendor; chưa thể giả định các cột luôn độc lập và cộng không chồng lặp. Không ghi đè total_amount bằng tổng thành phần.')
para('Theo TLC, tiền tip tiền mặt không được phản ánh đầy đủ trong tip_amount và tổng tiền không bao gồm tip tiền mặt [3]. Vì vậy, tip bằng 0 ở chuyến tiền mặt không chứng minh hành khách không tip. Phân tích tỷ lệ tip giai đoạn sau cần công bố nhóm thanh toán, mẫu số và điều kiện loại khoản tiền không dương.')

h('5. Đánh giá chất lượng và hướng xử lý')
h('5.1. Đánh giá theo khía cạnh chất lượng',2)
table(['Khía cạnh','Kết luận từ bằng chứng'],[
['Độ phủ file','Đủ 24 tháng lựa chọn; đủ 731 ngày có đón khách trong phạm vi.'],['Tính đầy đủ','Năm trường thiếu theo cùng nhóm; tỷ lệ thiếu lớn hơn ở 2025.'],['Tính duy nhất','Lookup/hình học có khóa duy nhất; chuyến có 5 dòng dư trùng hoàn toàn, khóa ứng viên chưa duy nhất.'],['Tính hợp lệ','Có thời gian đảo ngược, thời lượng 0 và cực trị khoảng cách/tiền cần rà soát.'],['Nhất quán tham chiếu','Mọi khóa vùng chuyến khớp lookup; mã 264–265 không có hình học.'],['Nhất quán schema','2025 có thêm phí CBD; cần phân biệt không có cột với NULL.'],['Tính chính xác thực tế','Chưa xác minh bằng biên lai, thiết bị hoặc nguồn đối chứng; profiling không chứng minh mọi chuyến là chính xác.']],[4.3,11.62],'Đánh giá chất lượng theo từng khía cạnh')
para('Không gộp các khía cạnh thành một điểm chất lượng duy nhất vì chưa có trọng số và tiêu chí nghiệp vụ được thống nhất. Nhóm critical_review_union trong evidence là phép OR không đếm lặp của một tập điều kiện rà soát ban đầu; nó không bao gồm toàn bộ vấn đề và không được diễn giải như tỷ lệ dữ liệu phải xóa.')
h('5.2. Chính sách đề xuất cho giai đoạn tiếp theo',2)
table(['Nhóm vấn đề','Đề xuất xử lý'],[
['Thiếu theo nhóm thanh toán','Giữ trạng thái chưa rõ; báo cáo độ phủ; chưa điền số hành khách hoặc rate code.'],['Ngoài năm và đảo thời gian','Giữ bản gốc, gắn cờ và tách vùng xem xét trước khi tính chỉ tiêu thời gian.'],['Thời lượng hoặc khoảng cách 0','Loại khỏi công thức tốc độ khi mẫu số không dương; vẫn giữ để phân loại và đối soát.'],['Khoản tiền âm và phần dư','Kiểm tra theo vendor/payment; không tự loại khoản âm hoặc tính lại tổng tiền.'],['Trùng hoàn toàn','Đưa danh sách/đếm vào kiểm tra; chính sách giữ/loại phải được thống nhất và có đối soát.'],['Mã vùng đặc biệt','Giữ nhóm Unknown/Outside of NYC; không ép vào borough có polygon.'],['Schema khác năm','Mapping theo tên và phiên bản; tiền tệ dùng kiểu đích có độ chính xác phù hợp sau khi thiết kế.']],[4.9,11.02],'Đề xuất chưa áp dụng lên dữ liệu nguồn')
para('Các đề xuất trên chưa được thực thi trong giai đoạn 1. Nguồn được giữ nguyên để có thể tái kiểm tra kết quả và so sánh trước/sau khi giai đoạn ETL bắt đầu.')
h('5.3. Kiểm chứng tính nhất quán của kết quả',2)
para('Mã profiling lưu trong etl/python/profile_sources.py và profile_supplement.py; phép chẩn đoán phần dư tiền nằm trong scripts/profile_amount_diagnostics.py. Bằng chứng CSV/JSON được lưu riêng dưới evidence/; hình minh họa nằm trong figures/. Metadata nguồn và SHA-256 ở metadata/data-dictionary/source_manifest.csv.')
para('Đối chiếu SHA-256 trước/sau xác nhận cả 30 file dữ liệu nguồn không đổi. Tổng dòng thực đọc khớp metadata từng file; tổng phân bố phân loại mỗi trường mỗi tháng khớp tổng dòng; kết quả trùng toàn tập khớp tổng trùng trong file vì không có nhóm trùng xuyên file. Các kiểm tra nhất quán đầu ra được lưu thành kết quả xác nhận riêng.')

h('6. Giới hạn nghiên cứu và khả năng tái lập')
para('Phạm vi khảo sát chỉ gồm 24 tệp Parquet của 2024–2025 cùng hai nguồn vùng hiện có. Kết quả không đại diện cho toàn bộ giai đoạn 2009–2026 trong đề bài. Dữ liệu chỉ phản ánh các bản ghi nguồn; chưa đối chiếu biên lai, thiết bị đo hoặc dữ liệu vận hành độc lập để xác nhận tính chính xác thực tế của từng chuyến.')
para('Có thể chạy lại các bước theo REPRODUCING.md từ gốc dự án. Mã truy vấn và quy tắc kiểm tra nằm trong etl/python/ và scripts/; kết quả CSV/JSON được lưu tại evidence/, hình tại figures/, từ điển và SHA-256 nguồn tại metadata/data-dictionary/. Khi chạy lại cần đối chiếu tổng số dòng, kết quả xác nhận và mã băm nguồn với lần khảo sát đã công bố.')
para('Các ngưỡng rà soát ngoại lệ là quy tắc khảo sát ban đầu, không phải tiêu chuẩn loại bỏ do TLC ban hành. Kết quả profiling cho thấy nhóm bản ghi cần tìm hiểu thêm, nhưng chưa xác định nguyên nhân của mọi giá trị bất thường và chưa ước lượng tác động sau làm sạch.')

h('Kết luận')
para(f'Giai đoạn 1 đã mô tả và khảo sát đầy đủ ba nguồn dữ liệu cho 2024–2025 với {integer(S["rows"])} bản ghi chuyến. Dữ liệu có độ phủ tháng đầy đủ và liên kết vùng nhất quán; đồng thời tồn tại thiếu dữ liệu có cấu trúc, khác biệt schema theo năm và các bất thường đáng kể về thời gian, khoảng cách và tiền tệ.')
para('Kết quả quan trọng là cần kiểm soát độ phủ số hành khách, giữ trạng thái mã vùng đặc biệt và thận trọng với các khoản tiền âm/phần dư. Chỉ 5 dòng dư trùng hoàn toàn không có nghĩa là dữ liệu đã sạch; các khía cạnh chất lượng khác ảnh hưởng trực tiếp khả năng tính chỉ tiêu đáng tin cậy.')
para('Bước tiếp theo là chuyển từng yêu cầu phân tích trong đề thành định nghĩa đo lường, thống nhất grain và quy tắc chất lượng trước khi thiết kế DDS. Việc làm sạch, triển khai kho, ETL và dashboard sẽ được thực hiện ở giai đoạn sau, dựa trên bằng chứng đã lưu.')

h('Tài liệu tham khảo')
for text in [
'[1] Khoa Công nghệ Thông tin, Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM. CSC12107 Practical Project, Assignment Code 2026_DATH. Tệp đề bài trong docs/requirements/.',
'[2] NYC Taxi and Limousine Commission. TLC Trip Record Data. https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page. Truy cập ngày 11/11/2026.',
'[3] NYC Taxi and Limousine Commission. Data Dictionary – Yellow Taxi Trip Records, ngày 18/03/2025. https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf. Truy cập ngày 11/11/2026.',
'[4] Bộ dữ liệu cục bộ của dự án. Yellow Taxi Trip Records 2024–2025, Taxi Zones Lookup và Taxi Zones Boundary. Danh mục file, dung lượng và SHA-256 trong metadata/data-dictionary/source_manifest.csv. Các thống kê trong báo cáo được tính trực tiếp từ bộ dữ liệu này.']:
    para(text)

h('Phụ lục A Bằng chứng và hướng dẫn đọc kết quả')
table(['Tệp bằng chứng','Nội dung'],[
['file_inventory.csv','Dung lượng, số dòng, cột và row groups của 24 file.'],['schema_by_file.csv','Tên cột, vị trí và kiểu theo từng tháng.'],['null_profile.csv','Đếm và tỷ lệ NULL trên từng trường thực có.'],['category_profile.csv','Phân bố đầy đủ các mã phân loại theo tháng.'],['numeric_profile.csv','Phân vị và cờ IQR theo tháng.'],['year_numeric_*.csv','Phân vị chính xác theo năm cho các biến chính.'],['quality_rules.csv','Biểu thức, số đếm, mẫu số và tỷ lệ từng quy tắc.'],['duplicates_by_file.csv / duplicates_global.csv','Nhóm trùng, dòng tham gia và dòng dư.'],['candidate_key_duplicates.csv','Khảo sát bộ thuộc tính khóa ứng viên.'],['missingness_by_payment.csv','Mức độ thiếu theo nhóm thanh toán.'],['boundary_profile.csv / zone_mapping_coverage.csv','Hình học và độ phủ bản đồ.'],['source_integrity_check.csv','SHA-256 trước/sau của dữ liệu nguồn.'],['run_summary.json','Phạm vi, phiên bản bộ máy đọc và tổng hợp kiểm tra.']],[6.2,9.72],'Danh mục bằng chứng chính trong evidence')
para('CSV được mã hóa UTF-8 có BOM để thuận tiện mở trong Excel; dấu thập phân trong bằng chứng là dấu chấm, trong báo cáo dùng dấu phẩy. Cột rows là mẫu số được chỉ rõ tại từng bảng. Các con số đếm trong báo cáo lấy từ bằng chứng, tỷ lệ được làm tròn khi trình bày.')
para('anomaly_examples.csv và duration_examples.csv chỉ chứa một số ví dụ để kiểm tra cách phát hiện, không phải toàn bộ danh sách các dòng bị cờ. Không dùng tần suất trong các ví dụ để ước lượng tỷ lệ lỗi. Tất cả các tỷ lệ đã công bố được tính từ phép đếm toàn bộ.')

h('Phụ lục B Phân công và đánh giá thành viên')
table(['MSSV và họ tên','Công việc','Mức đóng góp','Đánh giá'],[
['22127107\nNguyễn Thế Hiển','','',''],['23127182\nNguyễn Trường Duy','','',''],['23127192\nNguyễn Văn Hộp','','',''],['23127328\nNguyễn Quốc Bảo','','','']],[5.1,4.2,3.3,3.32],'Bảng phân công và đánh giá thành viên')
table(['Đánh giá chung của nhóm','Nội dung'],[['Kết quả thực hiện',''],['Phối hợp và tiến độ',''],['Điểm cần cải thiện','']],[6.0,9.92],'Đánh giá toàn nhóm')

# Lists of tables and figures are placed immediately after the contents page.
first_heading=next(p for p in doc.paragraphs if p.style.name=='Heading 1' and p.text=='Tóm tắt')
def list_entry(label,bookmark):
    p=first_heading.insert_paragraph_before()
    p.paragraph_format.left_indent=Cm(.5);p.paragraph_format.space_after=Pt(3)
    tabs=OxmlElement('w:tabs');tab=OxmlElement('w:tab')
    tab.set(qn('w:val'),'right');tab.set(qn('w:leader'),'dot');tab.set(qn('w:pos'),'9000')
    tabs.append(tab);p._p.get_or_add_pPr().append(tabs)
    font(p.add_run(label),12);font(p.add_run('\t'),12)
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),f'PAGEREF {bookmark} \\h')
    run=OxmlElement('w:r');txt=OxmlElement('w:t');txt.text='';run.append(txt);field.append(run);p._p.append(field)
for list_title, prefix in [('DANH MỤC BẢNG','Bảng '),('DANH MỤC HÌNH','Hình ')]:
    p=first_heading.insert_paragraph_before(list_title,style='Title');p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    if prefix=='Bảng ':p.paragraph_format.page_break_before=True
    for run in p.runs:font(run,15,True)
    items=[p.text for p in doc.paragraphs if re.match(r'^'+prefix+r'\d+\. ',p.text)]
    for item in items:
        number=int(item.split('.')[0].replace(prefix,''))
        list_entry(item,'table_'+str(number) if prefix=='Bảng ' else 'figure_'+str(number))

# All table text and cell fills are explicitly black/white, including the cover.
for t in doc.tables:
    for row in t.rows:
        for cell in row.cells:
            pr=cell._tc.get_or_add_tcPr()
            for shade in pr.findall(qn('w:shd')):pr.remove(shade)
            shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'FFFFFF');pr.append(shade)
            for p in cell.paragraphs:
                for run in p.runs:font(run,13)
for p in doc.paragraphs:
    for run in p.runs:
        size=run.font.size.pt if run.font.size else (15 if p.style.name=='Heading 1' else 13)
        font(run,size)
doc.core_properties.title='Mô tả dữ liệu và Data Profiling NYC Yellow Taxi 2024 và 2025'
doc.core_properties.author='Nhóm 08'
doc.core_properties.subject='CSC12107 Giai đoạn 1'
doc.save(FINAL)
with ZipFile(REF) as a,ZipFile(FINAL) as b:
    assert a.read('word/media/image1.png')==b.read('word/media/image1.png')
assert hashlib.sha256(REF.read_bytes()).hexdigest()==sourcehash
(TMP/'headings.json').write_text(json.dumps(HEADINGS,ensure_ascii=False,indent=2),encoding='utf-8')
print('Built',FINAL.name,'headings',len(HEADINGS),'tables',TABLE,flush=True)
