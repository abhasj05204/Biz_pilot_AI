import os
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from app.main import create_app
from app.db import get_engine
from app.models import BusinessIdea

@pytest.mark.skipif(not os.getenv('BIZPILOT_DATABASE_URL'), reason='Requires migrated PostgreSQL')
def test_idea_round_trip():
    with TestClient(create_app()) as client:
        response = client.post('/api/v1/ideas', json={'title':'Bakery','description':'Local artisan bakery','geography':'India','currency':'INR'})
        assert response.status_code == 201
        idea_id = response.json()['id']
        try:
            assert client.get('/api/v1/ideas/'+idea_id).json()['title'] == 'Bakery'
            assert client.get('/api/v1/ideas/'+str(uuid4())).status_code == 404
        finally:
            from uuid import UUID
            with Session(get_engine()) as session:
                session.delete(session.get(BusinessIdea, UUID(idea_id)))
                session.commit()


def test_finance_endpoint():
    with TestClient(create_app()) as client:
        response = client.post('/api/v1/financials/project', json={'monthly_units':100,'unit_price':'10','unit_cost':'4','monthly_fixed_cost':'200','initial_cash':'1000'})
        assert response.status_code == 200
        assert len(response.json()['months']) == 12
