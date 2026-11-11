"""Cache clickable TOC results using page positions from the latest QA PDF."""
import json,re,sys
from pathlib import Path
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt,Cm,RGBColor
from pypdf import PdfReader
ROOT=Path(__file__).resolve().parents[1]
pdf=Path(sys.argv[1])
target=ROOT/'docs/reports/phase-01-profiling/BaoCao_GiaiDoan1_Nhom08.docx'
heads=json.loads((ROOT/'tmp/phase1/headings.json').read_text(encoding='utf-8'))
norm=lambda s:re.sub(r'\s+',' ',s).strip()
pages=[norm(p.extract_text()) for p in PdfReader(pdf).pages]
d=Document(target)
start=next(p for p in d.paragraphs if p._p.get(qn('w:rsidR'))=='00ABC001')
end=next(p for p in d.paragraphs if p._p.get(qn('w:rsidR'))=='00ABC002')
node=start._p.getnext()
while node is not None and node is not end._p:
    nxt=node.getnext();node.getparent().remove(node);node=nxt
mapping=[]
last=2
for h in heads:
    matches=[i for i,t in enumerate(pages) if i>=last and norm(h['text']) in t]
    if not matches:raise ValueError(h['text'])
    page=matches[0];last=page
    p=end.insert_paragraph_before();p.paragraph_format.space_after=Pt(3);p.paragraph_format.line_spacing=1.05
    p.paragraph_format.left_indent=Cm(.5 if h['level']==2 else 0)
    tabs=OxmlElement('w:tabs');tab=OxmlElement('w:tab');tab.set(qn('w:val'),'right');tab.set(qn('w:leader'),'dot');tab.set(qn('w:pos'),'9000');tabs.append(tab);p._p.get_or_add_pPr().append(tabs)
    link=OxmlElement('w:hyperlink');link.set(qn('w:anchor'),h['bookmark'])
    for text in [h['text'],'\t',str(page)]:
        r=OxmlElement('w:r');pr=OxmlElement('w:rPr');rf=OxmlElement('w:rFonts');rf.set(qn('w:ascii'),'Times New Roman');rf.set(qn('w:hAnsi'),'Times New Roman');pr.append(rf)
        sz=OxmlElement('w:sz');sz.set(qn('w:val'),'26');pr.append(sz);co=OxmlElement('w:color');co.set(qn('w:val'),'000000');pr.append(co)
        if h['level']==1:pr.append(OxmlElement('w:b'))
        r.append(pr)
        if text=='\t':r.append(OxmlElement('w:tab'))
        else:t=OxmlElement('w:t');t.text=text;r.append(t)
        link.append(r)
    p._p.append(link);mapping.append({**h,'printed_page':page,'pdf_page':page+1})
d.save(target)
(ROOT/'tmp/phase1/toc_mapping.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2),encoding='utf-8')
print('Cached',len(mapping),'TOC entries')
