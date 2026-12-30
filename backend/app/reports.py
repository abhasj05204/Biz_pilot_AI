"""F09 print renderer: one canonical document for preview and PDF."""
from io import BytesIO
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr
from urllib.parse import urlsplit
from threading import Lock
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Flowable
from reportlab.platypus.tableofcontents import TableOfContents
from .plans import BusinessPlan
from .report_model import ReportDocument, ReportChart, compose_report

INK=colors.HexColor('#071228'); COBALT=colors.HexColor('#335BFF'); GLACIER=colors.HexColor('#A8E7FF')
PLATINUM=colors.HexColor('#C5D5E8'); CRYSTAL=colors.HexColor('#F5FAFF')
MUTED=colors.HexColor('#52647A')
FONT_LOCK=Lock()
def fonts():
    with FONT_LOCK:
        if 'BizSans' not in pdfmetrics.getRegisteredFontNames():
            directory=Path('/usr/share/fonts/truetype/dejavu')
            if (directory/'DejaVuSans.ttf').exists():
                pdfmetrics.registerFont(TTFont('BizSans',str(directory/'DejaVuSans.ttf')))
                pdfmetrics.registerFont(TTFont('BizBold',str(directory/'DejaVuSans-Bold.ttf')))
            else:
                return 'Helvetica','Helvetica-Bold'
        return 'BizSans','BizBold'

def clean(s, font):
    s=''.join(c if c.isprintable() or c in '\n\t' else ' ' for c in str(s))
    if font=='Helvetica': s=s.replace('₹','INR ')
    return escape(s).replace('\n','<br/>')

def safe_link(url):
    if not url or any(ord(c)<32 for c in url): return None
    try:
        p=urlsplit(url)
        return url if p.scheme in ('http','https') and p.hostname and not p.username and not p.password else None
    except ValueError: return None

class ChartFlow(Flowable):
    """Vector chart with linear zero-inclusive scale, canonical string values."""
    def __init__(self, data: ReportChart, normal, bold, width=479):
        super().__init__()
        self.data=data; self.width=width; self.height=192; self.normal=normal; self.bold=bold
    def draw(self):
        c=self.canv; d=self.data
        values=[[Decimal(v) for v in vs] for vs in d.series.values()]
        lo=min([Decimal(0)]+[v for vs in values for v in vs]);hi=max([Decimal(0)]+[v for vs in values for v in vs])
        if lo==hi: hi=lo+1
        left=72; right=self.width-12; bottom=37; top=144
        def y(v): return bottom+float((v-lo)/(hi-lo))*(top-bottom)
        n=len(d.labels); step=(right-left)/max(n-1,1)
        c.setFillColor(INK);c.setFont(self.bold,10);c.drawString(0,178,d.title[:84])
        c.setFont(self.normal,8);c.setFillColor(MUTED);c.drawString(0,165,d.unit+' | linear scale; rounded axis labels')
        for i in range(5):
            v=lo+(hi-lo)*Decimal(i)/4; yy=y(v)
            c.setStrokeColor(PLATINUM);c.setLineWidth(.45);c.line(left,yy,right,yy)
            c.setFillColor(MUTED);c.drawRightString(left-5,yy-3,format(v,'.3g'))
        c.setStrokeColor(MUTED);c.line(left,y(Decimal(0)),right,y(Decimal(0)))
        palette=[COBALT,colors.HexColor('#168478'),colors.HexColor('#B45B3D')]
        for i,vs in enumerate(values):
            col=palette[i%len(palette)]; c.setStrokeColor(col);c.setFillColor(col);c.setLineWidth(1.7)
            if d.kind=='bar':
                bw=min(25,(right-left)/max(n,1)/max(len(values),1)*.62)
                for idx,v in enumerate(vs):
                    x=left+(idx+.5)*(right-left)/n+(i-(len(values)-1)/2)*bw
                    if v: c.rect(x-bw/2,min(y(v),y(Decimal(0))),bw,abs(y(v)-y(Decimal(0))),fill=1,stroke=0)
            else:
                for j,v in enumerate(vs):
                    if j: c.line(left+(j-1)*step,y(vs[j-1]),left+j*step,y(v))
                    c.circle(left+j*step,y(v),1.7,stroke=0,fill=1)
            x=left+i*130; c.rect(x,5,9,7,fill=1,stroke=0);c.setFillColor(INK);c.drawString(x+13,5,list(d.series)[i][:25])
        c.setFillColor(MUTED)
        for j,l in enumerate(d.labels):
            if d.kind=='line' and n>6 and j not in (0,n-1) and (j+1)%6: continue
            x=left+(j+.5)*(right-left)/n if d.kind=='bar' else left+j*step
            c.drawCentredString(x,23,l[:max(6,min(16,75//max(n,1)))])

class ReportTemplate(SimpleDocTemplate):
    def afterFlowable(self, flowable):
        if getattr(flowable,'toc_key',None):
            key=flowable.toc_key
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(flowable.getPlainText(),key,0,False)
            self.notify('TOCEntry',(0,flowable.getPlainText(),self.page,key))

def render_report(report: ReportDocument) -> bytes:
    normal,bold=fonts()
    # ReportLab's font and multiBuild internals share state; each document is otherwise isolated.
    styles={
        'body':ParagraphStyle('Body',fontName=normal,fontSize=9.5,leading=14,textColor=INK,spaceAfter=6,splitLongWords=True),
        'section':ParagraphStyle('Section',fontName=bold,fontSize=17,leading=22,textColor=COBALT,spaceBefore=12,spaceAfter=9,keepWithNext=True),
        'sub':ParagraphStyle('Sub',fontName=bold,fontSize=10.5,leading=14,textColor=INK,spaceBefore=7,spaceAfter=5,keepWithNext=True),
        'cell':ParagraphStyle('Cell',fontName=normal,fontSize=8,leading=11,textColor=INK,splitLongWords=True),
        'header':ParagraphStyle('Header',fontName=bold,fontSize=8,leading=11,textColor=colors.white,splitLongWords=True),
        'cover':ParagraphStyle('Cover',fontName=bold,fontSize=29,leading=35,textColor=colors.white,splitLongWords=True,spaceAfter=16),
        'cover_sub':ParagraphStyle('CoverSub',fontName=normal,fontSize=15,leading=21,textColor=GLACIER,spaceAfter=9),
        'cover_meta':ParagraphStyle('CoverMeta',fontName=normal,fontSize=10,leading=15,textColor=colors.white,spaceAfter=4)
    }
    story=[]; width=A4[0]-108-12
    def p(s,style='body'): return Paragraph(clean(s,normal),styles[style])
    story.extend([Spacer(1,100),p('BIZPILOT AI / BUSINESS INTELLIGENCE','cover_sub'),
                  p(report.title,'cover'),p(report.business_name,'cover_sub'),
                  p(report.geography+' | '+report.currency,'cover_meta'),
                  p('Generated: '+report.generated_date,'cover_meta'),
                  p('Report: '+report.report_id+' | schema '+report.schema_version+' | renderer '+report.renderer_version,'cover_meta'),
                  p('Snapshot: '+(report.snapshot_id or 'Unsaved draft')+' | '+(report.snapshot_date or 'Not saved'),'cover_meta'),
                  Spacer(1,24),p('PRIVATE WORKING DOCUMENT • ASSUMPTION-BASED ADVISORY','cover_meta'),PageBreak()])
    story.append(p('Contents','section'))
    toc=TableOfContents();toc.levelStyles=[ParagraphStyle('TOC',fontName=normal,fontSize=11,leading=19,textColor=INK,leftIndent=0,spaceBefore=3)]
    story.extend([toc,PageBreak()])
    for s in report.sections:
        heading=p(s.title,'section');heading.toc_key='section-'+s.key;story.append(heading)
        for b in s.blocks:
            if b.title: story.append(p(b.title,'sub'))
            for v in b.paragraphs: story.append(p(v))
            if b.url:
                url=safe_link(b.url)
                story.append(Paragraph('<link href='+quoteattr(url)+' color="#335BFF">'+clean(url,normal)+'</link>' if url else 'Source URL unavailable or unsafe.',styles['body']))
            if b.rows:
                data=[[p(h,'header') for h in b.headers]]+[[p(v,'cell') for v in row] for row in b.rows]
                weights=[.37,.63] if len(b.headers)==2 else [1]*len(b.headers)
                t=Table(data,colWidths=[width*w/sum(weights) for w in weights],repeatRows=1,splitByRow=1,splitInRow=1)
                t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),INK),('ROWBACKGROUNDS',(0,1),(-1,-1),[CRYSTAL,colors.white]),
                    ('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),5),
                    ('LINEBELOW',(0,0),(-1,0),1,COBALT),('LINEBELOW',(0,-1),(-1,-1),.5,PLATINUM)]))
                story.extend([t,Spacer(1,9)])
            if b.chart: story.extend([ChartFlow(b.chart,normal,bold,width),Spacer(1,8)])
    def page(canvas,doc):
        w,h=A4
        if doc.page==1:
            canvas.setFillColor(INK);canvas.rect(0,0,w,h,fill=1,stroke=0)
            canvas.setFillColor(COBALT);canvas.rect(0,0,13,h,fill=1,stroke=0)
            canvas.setStrokeColor(GLACIER);canvas.setLineWidth(2);canvas.line(54,h-77,w-54,h-77)
            canvas.setFillColor(GLACIER);canvas.rect(54,76,90,4,fill=1,stroke=0)
        else:
            canvas.setFillColor(INK);canvas.setFont(bold,9);canvas.drawString(54,h-31,'BIZPILOT AI')
            canvas.setStrokeColor(PLATINUM);canvas.line(54,h-39,w-54,h-39);canvas.line(54,44,w-54,44)
            canvas.setFont(normal,8);canvas.setFillColor(MUTED);canvas.drawString(54,29,'Private working document | '+report.report_id)
            canvas.drawRightString(w-54,29,str(doc.page))
    output=BytesIO()
    ReportTemplate(output,pagesize=A4,leftMargin=54,rightMargin=54,topMargin=54,bottomMargin=54,
                   title=report.title,author='BizPilot AI').multiBuild(story,onFirstPage=page,onLaterPages=page)
    return output.getvalue()

def render_plan(plan: BusinessPlan) -> bytes:
    return render_report(compose_report(plan))
