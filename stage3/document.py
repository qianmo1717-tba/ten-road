"""Render report.md as an editable document. Convert to PDF with LibreOffice separately."""
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
import re

P=Path(__file__).parent
d=Document()
d.core_properties.author='十车道研究'
d.core_properties.title='第三阶段 SVO 调研与驾驶员异质性建模'
d.core_properties.comments=''
s=d.sections[0]
s.page_width=Inches(8.5);s.page_height=Inches(11)
s.top_margin=s.bottom_margin=s.left_margin=s.right_margin=Inches(1)
s.header_distance=Inches(.48);s.footer_distance=Inches(.48)

def font(x,size,face='宋体',bold=False,color='151E25'):
    x.font.name='Times New Roman'
    x.font.size=Pt(size);x.font.bold=bold;x.font.color.rgb=RGBColor.from_string(color)
    attrs=x._element.get_or_add_rPr().rFonts
    for k in list(attrs.attrib):
        if 'theme' in k.lower():del attrs.attrib[k]
    attrs.set(qn('w:eastAsia'),face)
for name,sz in [('Normal',12),('Title',18),('Heading 1',17),('Heading 2',14)]:
    st=d.styles[name]
    font(st,sz,'宋体' if name=='Normal' else '微软雅黑',name!='Normal','000000')
    st.paragraph_format.space_before=Pt(0 if name!='Heading 2' else 6)
    st.paragraph_format.space_after=Pt(7)
    st.paragraph_format.line_spacing=1.12
    if name=='Title':
        ppr=st._element.get_or_add_pPr()
        for node in ppr.findall(qn('w:pBdr')):ppr.remove(node)
font(s.header.paragraphs[0].add_run('十车道高速公路合流研究     /     第三阶段                                     2026.12.17     ·     1.0'),9,'微软雅黑',False,'315E67')
foot=s.footer.paragraphs[0];foot.alignment=Align.CENTER
f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),'PAGE');foot._p.append(f)

def table(rows):
    w={3:[1.36,2.75,2.39],4:[2.17,1.84,1.50,.99],5:[1.84,1.01,1.02,1.38,1.25]}[len(rows[0])]
    if rows[0][0]=='核对步骤':w=[1.83,1.54,3.13]
    if rows[0][0]=='题号':w=[.78,1.14,1.65,1.58,1.35]
    if rows[0][0]=='改动':w=[2.22,.94,.94,2.40]
    if rows[0][0]=='指标':w=[1.77,.92,.83,1.58,1.40]
    if rows[0][0]=='真值 θ / λ':w=[1.16,1.57,1.01,1.16,1.60]
    tb=d.add_table(rows=0,cols=len(w));tb.autofit=False
    for col,width in zip(tb.columns,w):col.width=Inches(width)
    for j,values in enumerate(rows):
        row=tb.add_row()
        if j==0:row._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for k,(cell,value) in enumerate(zip(row.cells,values)):
            cell.width=Inches(w[k]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            color='194E5D' if j==0 else 'EAF2F3' if j%2 else 'F5F8F9'
            z=OxmlElement('w:shd');z.set(qn('w:fill'),color);cell._tc.get_or_add_tcPr().append(z)
            p=cell.paragraphs[0];p.paragraph_format.space_before=Pt(3.3);p.paragraph_format.space_after=Pt(3.3)
            p.paragraph_format.line_spacing=1.06
            if k and (rows[0][0] in ('指标','真值 θ / λ','参数') or (rows[0][0]=='改动' and k<3)):p.alignment=Align.RIGHT
            font(p.add_run(value),10.25,'微软雅黑' if j==0 else '宋体',j==0,'FFFFFF' if j==0 else '142932')

pages=(P/'report.md').read_text(encoding='utf8').strip().split('\n# ')
for i,raw in enumerate(pages):
    lines=raw.splitlines()
    h=d.add_paragraph(lines[0].removeprefix('# '),'Heading 1' if i else 'Title')
    if i:h.paragraph_format.page_break_before=True
    for block in '\n'.join(lines[1:]).strip().split('\n\n'):
        if block.startswith('|'):
            table([[v.strip() for v in row.strip('|').split('|')] for row in block.splitlines()])
        elif block.startswith('## '):d.add_paragraph(block[3:],'Heading 2')
        else:
            p=d.add_paragraph()
            p.paragraph_format.space_before=Pt(3)
            if block.startswith('J_i'):
                p.alignment=Align.CENTER
                for token in re.split('(_[iE])',block):
                    r=p.add_run(token.lstrip('_'))
                    font(r,14,'微软雅黑')
                    if token.startswith('_'):r.font.subscript=True
            else:p.add_run(block)
d.save(P/'Stage3.docx')
