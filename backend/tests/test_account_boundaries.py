from fastapi.testclient import TestClient
from app.config import get_settings
from app.main import create_app
import os
import pytest

def test_mode_local(monkeypatch):
    monkeypatch.setenv('BIZPILOT_AUTH_REQUIRED','false')
    get_settings.cache_clear()
    try:
        assert TestClient(create_app()).get('/api/v1/auth/mode').json()=={'required':False}
    finally:
        get_settings.cache_clear()

@pytest.mark.skipif(not os.getenv('BIZPILOT_DATABASE_URL'),reason='Requires PostgreSQL')
def test_account_mode_protects_compute(monkeypatch):
    monkeypatch.setenv('BIZPILOT_AUTH_REQUIRED','true')
    get_settings.cache_clear()
    try:
        c=TestClient(create_app())
        assert c.get('/api/v1/auth/mode').json()=={'required':True}
        for path in ['intelligence/analyze','intelligence/grounded','financials/project','financials/scenarios','strategies/recommend','plans','plans/pdf']:
            assert c.post('/api/v1/'+path,json={}).status_code==401
    finally:
        get_settings.cache_clear()
