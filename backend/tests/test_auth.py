import os
import pytest
from uuid import uuid4
from fastapi.testclient import TestClient
from app.auth import hash_password,verify_password
from app.config import get_settings
from app.main import create_app
from test_plans import payload

def test_password_hash():
    a=hash_password('long test password')
    assert a!=hash_password('long test password')
    assert verify_password('long test password',a)
    assert not verify_password('incorrect password',a)

@pytest.mark.skipif(not os.getenv('BIZPILOT_DATABASE_URL'),reason='Requires PostgreSQL')
def test_account_isolation(monkeypatch):
    monkeypatch.setenv('BIZPILOT_AUTH_REQUIRED','true')
    get_settings.cache_clear()
    try:
        with TestClient(create_app()) as c:
            assert c.get('/api/v1/saved-plans').status_code==401
            def account():
                p={'email':str(uuid4())+'@example.test','password':'long test password'}
                assert c.post('/api/v1/auth/register',json=p).status_code==201
                r=c.post('/api/v1/auth/login',json=p)
                assert r.status_code==200
                return {'Authorization':'Bearer '+r.json()['access_token']}
            a,b=account(),account()
            r=c.post('/api/v1/ideas',headers=a,json={'title':'Test','description':'A test business idea','geography':'India','currency':'INR'})
            assert r.status_code==201
            path='/api/v1/ideas/'+r.json()['id']
            assert c.get(path,headers=a).status_code==200
            assert c.get(path,headers=b).status_code==404
            saved=c.post('/api/v1/saved-plans',headers=a,json=payload())
            assert saved.status_code==201,saved.text
            plan='/api/v1/saved-plans/'+saved.json()['id']
            for endpoint in ['/report','/report/pdf']:
                assert c.post(plan+endpoint,headers=a,json={}).status_code==200
                assert c.post(plan+endpoint,headers=b,json={}).status_code==404
                assert c.post(plan+endpoint,json={}).status_code==401
            assert c.get(plan+'/pdf',headers=b).status_code==404
            assert c.delete(plan,headers=a).status_code==204
            assert c.get('/api/v1/auth/me',headers=a).status_code==200
            assert c.post('/api/v1/auth/logout',headers=a).status_code==204
            assert c.get(path,headers=a).status_code==401
    finally:
        get_settings.cache_clear()
