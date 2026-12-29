import os
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from app.main import app
from test_plans import payload

pytestmark = pytest.mark.skipif(not os.getenv('BIZPILOT_DATABASE_URL'),reason='Integration database required')

def test_saved_plan_lifecycle():
    client=TestClient(app)
    p=payload()
    p['title']='Integration '+str(uuid4())
    response=client.post('/api/v1/saved-plans',json=p)
    assert response.status_code==201,response.text
    data=response.json()
    path='/api/v1/saved-plans/'+data['id']
    try:
        assert data['plan']['projection']['closing_cash']=='29000.00'
        assert client.get(path).json()==data
        assert any(r['id']==data['id'] for r in client.get('/api/v1/saved-plans?limit=100').json())
        pdf=client.get(path+'/pdf')
        assert pdf.status_code==200
        assert pdf.content.startswith(b'%PDF-')
        assert client.get('/api/v1/saved-plans?limit=101').status_code==422
    finally:
        assert client.delete(path).status_code==204
    assert client.get(path).status_code==404
    assert client.delete(path).status_code==404

def test_missing_plan():
    assert TestClient(app).get('/api/v1/saved-plans/'+str(uuid4())).status_code==404

def test_saved_advanced_plan_roundtrip():
    client=TestClient(app)
    p=payload()
    p["title"]="Advanced integration "+str(uuid4())
    p["horizon"]=24
    p["advanced_finance"]=dict(confirmed=True,currency="INR",horizon=24,base=dict(model="product",monthly_units=100,unit_price="100",unit_cost="60",monthly_fixed_cost="2000",initial_cash="10000",startup_cost="5000",monthly_growth_pct="0"))
    p["market_estimates"]=dict(confirmed=True,currency="INR",estimates=[dict(name="Pilot",method="bottom_up",geography="India",buyers=1000,annual_spend="100",serviceable_pct="50",capture_pct="10")])
    response=client.post("/api/v1/saved-plans",json=p)
    assert response.status_code==201,response.text
    body=response.json()
    path="/api/v1/saved-plans/"+body["id"]
    try:
        assert body["plan"]["advanced_finance_result"]["base"]["projection"]["closing_cash"]=="53000.00"
        assert body["plan"]["market_estimates_result"]["results"][0]["estimates"]["som"]=="5000.00"
        assert client.get(path).json()==body
        assert client.get(path+"/pdf").content.startswith(b"%PDF-")
    finally:
        assert client.delete(path).status_code==204


def test_f06_strategy_snapshot_roundtrip():
    client = TestClient(app)
    p = payload()
    p["title"] = "F06 strategy " + str(uuid4())
    p["profile"] = dict(stage="growing", buyer="office meal buyers", capacity="one route",
                        channel="B2C", pilot_budget="100", budget_currency="INR", use_plan_financials=True)
    response = client.post("/api/v1/saved-plans", json=p)
    assert response.status_code == 201, response.text
    body = response.json()
    path = "/api/v1/saved-plans/" + body["id"]
    try:
        decision = body["plan"]["decision_brief"]
        assert decision["financial_metrics"]["operating_profit"] == "2000.00"
        assert decision["competitor_status"] == "needs_verified_evidence"
        assert client.get(path).json() == body
        assert client.get(path + "/pdf").content.startswith(b"%PDF-")
    finally:
        assert client.delete(path).status_code == 204
