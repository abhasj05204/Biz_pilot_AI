from fastapi.testclient import TestClient
from app.main import app

def payload():
    return dict(title='Test <business>',currency='INR',
        request=dict(idea='A local meal subscription service',geography='India'),
        grounded=dict(analysis=dict(summary='Test summary',assumptions=['Demand unknown'],
            risks=[dict(category='market',description='Demand',likelihood='unknown',impact='unknown',mitigation='Pilot')],
            audiences=[dict(segment='Students',needs=['Meals'],validation_method='Interview')],
            monetization=[dict(revenue_model='Subscription',pricing_approach='Pilot',assumptions=['Price unknown'])],
            launch_steps=[dict(action='Pilot',channel='Campus',success_metric='Orders')],
            validation_questions=['Will customers pay?']),citations=['E1'],
            evidence=[dict(evidence_id='E1',source_id='s1',title='Notes',url='https://example.org',word_offset=0,excerpt='Test')]),
        strategy=dict(delivery='physical',recurring_need=True,has_inventory=True,serves_businesses=False,low_capital=True),
        financials=dict(monthly_units=100,unit_price='100',unit_cost='60',monthly_fixed_cost='2000',initial_cash='10000',startup_cost='5000'))

def test_plan_composition():
    r=TestClient(app).post('/api/v1/plans',json=payload())
    assert r.status_code==200
    result=r.json()
    assert len(result['strategies'])==5
    assert len(result['projection']['months'])==12
    assert result['projection']['closing_cash']=='29000.00'

def test_pdf_export():
    r=TestClient(app).post('/api/v1/plans/pdf',json=payload())
    assert r.status_code==200
    assert r.headers['content-type']=='application/pdf'
    assert r.content.startswith(b'%PDF-')
    assert b'%%EOF' in r.content[-100:]

def test_invalid_citation():
    p=payload()
    p['grounded']['citations']=['unknown']
    assert TestClient(app).post('/api/v1/plans',json=p).status_code==422

def test_extended_plan_projection_and_pdf():
    p=payload()
    p["horizon"]=36
    r=TestClient(app).post('/api/v1/plans',json=p)
    assert r.status_code==200
    assert r.json()["horizon"]==36
    assert len(r.json()["projection"]["months"])==36
    assert r.json()["projection"]["closing_cash"]=="77000.00"
    assert TestClient(app).post('/api/v1/plans/pdf',json=p).content.startswith(b'%PDF-')

def test_advanced_and_market_saved_plan_contract():
    p=payload()
    p["horizon"]=24
    p["advanced_finance"]=dict(confirmed=True,currency="INR",horizon=24,base=dict(model="product",monthly_units=100,unit_price="100",unit_cost="60",monthly_fixed_cost="2000",initial_cash="10000",startup_cost="5000",monthly_growth_pct="0"))
    p["market_estimates"]=dict(confirmed=True,currency="INR",estimates=[dict(name="Pilot",method="bottom_up",geography="India",buyers=1000,annual_spend="100",serviceable_pct="50",capture_pct="10")])
    r=TestClient(app).post('/api/v1/plans',json=p)
    assert r.status_code==200,r.text
    body=r.json()
    assert body["advanced_finance_result"]["base"]["projection"]["closing_cash"]==body["projection"]["closing_cash"]=="53000.00"
    assert body["market_estimates_result"]["results"][0]["estimates"]["som"]=="5000.00"
    assert TestClient(app).post('/api/v1/plans/pdf',json=p).content.startswith(b'%PDF-')
    p["advanced_finance"]["currency"]="USD"
    assert TestClient(app).post('/api/v1/plans',json=p).status_code==422
