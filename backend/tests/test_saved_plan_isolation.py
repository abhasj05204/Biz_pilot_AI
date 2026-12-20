import os
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from app.config import get_settings
from app.main import create_app
from app.auth import login_limit, register_limit
from test_plans import payload

@pytest.mark.skipif(not os.getenv('BIZPILOT_DATABASE_URL'),reason='Requires PostgreSQL')
def test_saved_plan_cross_account(monkeypatch):
    monkeypatch.setenv('BIZPILOT_AUTH_REQUIRED','true')
    get_settings.cache_clear()
    # Isolate process-local throttle state from other integration tests.
    monkeypatch.setattr(login_limit,'entries',type(login_limit.entries)())
    monkeypatch.setattr(register_limit,'entries',type(register_limit.entries)())
    try:
        with TestClient(create_app()) as c:
            def account():
                p={'email':str(uuid4())+'@example.test','password':'long test password'}
                assert c.post('/api/v1/auth/register',json=p).status_code==201
                r=c.post('/api/v1/auth/login',json=p)
                assert r.status_code==200
                return {'Authorization':'Bearer '+r.json()['access_token']}
            a,b=account(),account()
            r=c.post('/api/v1/saved-plans',json=payload(),headers=a)
            assert r.status_code==201,r.text
            id=r.json()['id']
            path='/api/v1/saved-plans/'+id
            try:
                assert c.get(path,headers=a).status_code==200
                assert c.get(path+'/pdf',headers=a).content.startswith(b'%PDF-')
                assert c.get(path,headers=b).status_code==404
                assert c.get(path+'/pdf',headers=b).status_code==404
                assert c.delete(path,headers=b).status_code==404
                assert id not in {p['id'] for p in c.get('/api/v1/saved-plans',headers=b).json()}
                assert c.get(path).status_code==401
            finally:
                assert c.delete(path,headers=a).status_code==204
    finally:
        get_settings.cache_clear()
