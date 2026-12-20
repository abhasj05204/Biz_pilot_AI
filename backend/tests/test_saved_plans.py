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
