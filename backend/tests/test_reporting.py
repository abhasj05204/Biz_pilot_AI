"""F09 real render and canonical data checks using entirely synthetic businesses."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import os
from pathlib import Path
from time import perf_counter
import pytest
from uuid import uuid4
from fastapi.testclient import TestClient
from pypdf import PdfReader
from app.main import app
from app.plans import PlanInput, compose_plan
from app.report_model import ReportOptions, compose_report, TITLES, value
from app.reports import render_report, safe_link
from test_plans import payload

CASES=[
    ('Indore tiffin subscription','subscription','INR',1500,'150','90','60000',12),
    ('SaaS startup','subscription','USD',500,'49','9','12000',24),
    ('Clothing e-commerce','retail','INR',300,'1200','650','60000',36),
    ('Local retail','retail','INR',100,'600','310','18000',12),
    ('Digital marketing agency','service','GBP',12,'800','320','1300',24),
    ('Manufacturing business','product','EUR',900,'80','45','10000',36),
    ('EdTech learning platform','subscription','INR',500,'700','110','180000',12),
    ('Marketplace startup','marketplace','USD',1000,'80','4','2000',24),
    ('Loss-making business','service','INR',30,'100','120','4000',36),
    ('International incomplete evidence','product','EUR',0,'0','0','100',12),
]
def case_payload(i):
    name,model,currency,units,price,cost,fixed,horizon=CASES[i]
    d=payload();d.update(title=name,currency=currency,horizon=horizon)
    d['request']={'idea':f'Synthetic {name}, testing assumptions with an early pilot.','geography':'India' if currency=='INR' else 'International (unverified geography)','constraints':'Synthetic test only'}
    d['grounded']['evidence']=[];d['grounded']['citations']=[]
    d['grounded']['analysis']['summary']=f'Synthetic analysis of {name}. Demand has not been verified.'
    base=dict(model=model,monthly_units=units,unit_price=price,unit_cost=cost,monthly_fixed_cost=fixed,initial_cash='10000',startup_cost='5000',monthly_growth_pct='0')
    d['financials']=dict(monthly_units=units,unit_price=price,unit_cost=cost,monthly_fixed_cost=fixed,initial_cash='10000',startup_cost='5000')
    if model=='marketplace':
        base['take_rate_pct']='15';d['financials']['unit_price']='12.00'
    if model=='subscription':base['monthly_churn_pct']='5'
    if i!=9:
        d['advanced_finance']=dict(confirmed=True,currency=currency,horizon=horizon,base=base,
            scenarios=[dict(name='Lower demand',assumptions={**base,'monthly_units':units//2})],
            sensitivity=[dict(name='Higher fixed costs',assumptions={**base,'monthly_fixed_cost':str(int(fixed)+100)})])
        d['market_estimates']=dict(confirmed=True,currency=currency,estimates=[dict(name='Synthetic market',method='bottom_up',geography=d['request']['geography'],buyers=1000,annual_spend='100',serviceable_pct='50',capture_pct='10')])
        d['profile']=dict(stage='early',buyer='Synthetic target buyer',industry=name,capacity='Pilot',channel='B2C',use_plan_financials=True)
    return d

def read_pdf(data):
    reader=PdfReader(BytesIO(data))
    return reader, '\n'.join(p.extract_text() for p in reader.pages)

@pytest.mark.parametrize('i',range(10),ids=[c[0] for c in CASES])
def test_sample_report(i):
    p=compose_plan(PlanInput.model_validate(case_payload(i)))
    doc=compose_report(p,snapshot_id='synthetic-'+str(i),snapshot_date='2026-12-30')
    start=perf_counter();pdf=render_report(doc);elapsed=perf_counter()-start
    reader,text=read_pdf(pdf)
    assert len(reader.pages)>=3 and len(reader.outline)>=3
    assert doc.report_id in text and p.title in text
    assert str(p.projection.closing_cash) in text
    assert str(p.projection.total_revenue) in text
    assert 'Sources, assumptions and methodology' in text
    assert all(page.extract_text().strip() for page in reader.pages)
    totals=doc.sections[0].blocks[1].rows
    assert totals[-1]==['Closing cash',str(p.projection.closing_cash)]
    monthly=next(b for sec in doc.sections for b in sec.blocks if b.title.startswith('Monthly projection'))
    assert monthly.rows==[[value(v) for v in (m.month,m.units,m.revenue,m.variable_cost,m.fixed_cost,m.operating_cash_flow,m.closing_cash)] for m in p.projection.months]
    for row in monthly.rows:
        for v in row[2:]: assert v in text
    # TOC destinations and PDF text reflect actual page numbers and links.
    assert any(a.get_object().get('/Subtype')=='/Link' for a in reader.pages[1]['/Annots'])

    if i==9: assert 'Market sizing not available' in text and 'Additional finance metrics not available' in text
    else: assert '5000.00' in text and 'Synthetic market' in text
    if os.getenv('F09_SAMPLE_DIR'):
        directory=Path(os.environ['F09_SAMPLE_DIR']);directory.mkdir(parents=True,exist_ok=True)
        (directory/f'{i:02}.pdf').write_bytes(pdf)
        print(f'F09_SAMPLE {i} pages={len(reader.pages)} bytes={len(pdf)} render_seconds={elapsed:.3f}')

@pytest.mark.parametrize('kind',TITLES)
def test_report_type_and_options(kind):
    p=compose_plan(PlanInput.model_validate(case_payload(0)))
    doc=compose_report(p,ReportOptions(report_type=kind,charts=False,detailed_tables=False))
    assert doc.title==TITLES[kind]
    assert doc.sections[-1].key=='sources'
    if 'finance' not in [s.key for s in doc.sections]:
        assert any(b.title.startswith('Projection inputs') for b in doc.sections[-1].blocks)
    assert not any(b.chart for s in doc.sections for b in s.blocks)
    assert not any(b.headers and b.headers[0]=='Month' for s in doc.sections for b in s.blocks)
    _,text=read_pdf(render_report(doc))
    assert doc.report_id in text and 'Sources, assumptions and methodology' in text

def test_custom_report_and_large_negative_values():
    d=case_payload(9);d['financials'].update(monthly_units=100000000,unit_price='999999999999.99',unit_cost='0',monthly_growth='1')
    d['horizon']=36;d['title']='Long business & <markup> '+('x'*150)
    d['grounded']['analysis']['summary']='Long narrative. '*600
    d['grounded']['evidence']=[dict(evidence_id='E1',source_id='s1',title='Untrusted markup',url='javascript:alert(1)',word_offset=0,excerpt='<script>hello</script>')]
    p=compose_plan(PlanInput.model_validate(d))
    doc=compose_report(p,ReportOptions(title='Custom ₹ report',sections=['finance','projections'],charts=True))
    assert [s.key for s in doc.sections]==['summary','finance','projections','sources']
    _,text=read_pdf(render_report(doc))
    assert 'Custom' in text and 'Source URL unavailable or unsafe' in text
    assert doc.sections[0].blocks[1].rows[-1][-1]==str(p.projection.closing_cash)
    assert safe_link('https://example.org') and not safe_link('file:///etc/passwd')
    assert not safe_link('https://user:password@example.org')

def test_large_input_rejected():
    d=payload();d['grounded']['analysis']['summary']='x'*501000
    p=compose_plan(PlanInput.model_validate(d))
    with pytest.raises(ValueError,match='500 KB'):compose_report(p)

def test_parallel_render():
    p=compose_plan(PlanInput.model_validate(case_payload(8)))
    docs=[compose_report(p,ReportOptions(report_type=k)) for k in ('financial','risk','executive')]
    with ThreadPoolExecutor(3) as e: results=list(e.map(render_report,docs))
    for d,pdf in zip(docs,results):assert d.report_id in read_pdf(pdf)[1]

@pytest.mark.skipif(not os.getenv('BIZPILOT_DATABASE_URL'),reason='Integration database required')
def test_saved_report_parity():
    c=TestClient(app);d=case_payload(0);d['title']+=' '+str(uuid4())
    saved=c.post('/api/v1/saved-plans',json=d);assert saved.status_code==201,saved.text
    row=saved.json();path='/api/v1/saved-plans/'+row['id']
    try:
        opts={'report_type':'financial','charts':True}
        a=c.post(path+'/report',json=opts);assert a.status_code==200,a.text
        report=a.json();assert report['snapshot_id']==row['id']
        assert report['sections'][0]['blocks'][1]['rows'][-1][-1]==row['plan']['projection']['closing_cash']
        result=c.post(path+'/report/pdf',json=opts);assert result.status_code==200,result.text
        assert result.headers['X-BizPilot-Report-Id']==report['report_id']
        assert report['report_id'] in read_pdf(result.content)[1]
        d['advanced_finance']=None;d['financials']['monthly_units']=1
        assert c.post('/api/v1/plans',json=d).json()['projection']['closing_cash']!=row['plan']['projection']['closing_cash']
        assert c.post(path+'/report',json=opts).json()==report
        assert c.post(path+'/report',json={'report_type':'bogus'}).status_code==422
    finally:c.delete(path)

def test_evidence_provenance_and_safe_pdf_link():
    d=case_payload(9)
    url='https://example.org/synthetic-source'
    d['grounded']['evidence']=[dict(evidence_id='synthetic-E1',source_id='synthetic-S1',title='Synthetic evidence fixture',url=url,word_offset=12,excerpt='No factual market statistic is asserted.')]
    d['grounded']['citations']=['synthetic-E1']
    p=compose_plan(PlanInput.model_validate(d))
    doc=compose_report(p)
    b=next(b for b in doc.sections[-1].blocks if 'synthetic-E1' in b.title)
    assert b.url==url and 'synthetic-S1' in b.paragraphs[0] and 'word offset 12' in b.paragraphs[0]
    reader,text=read_pdf(render_report(doc))
    assert 'synthetic-E1' in text and 'synthetic-S1' in text
    assert any(a.get_object().get('/A',{}).get('/URI')==url for page in reader.pages for a in page.get('/Annots',[]))
