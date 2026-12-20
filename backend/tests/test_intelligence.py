import pytest
from pydantic import ValidationError
from app.intelligence import AnalysisInput, BusinessAnalysis
from app.llm import CompatibleProvider, ProviderError

def test_invalid_analysis_rejected():
    with pytest.raises(ValidationError):
        BusinessAnalysis.model_validate({'summary':'Incomplete'})

def test_https_required():
    with pytest.raises(ValueError):
        CompatibleProvider('http://example.com','fake','test')

def test_provider_failure(monkeypatch):
    from httpx import ConnectError
    def fail(*args, **kwargs):
        raise ConnectError('private detail')
    monkeypatch.setattr('app.llm.httpx.Client.stream',fail)
    provider = CompatibleProvider('https://example.com','fake','test')
    with pytest.raises(ProviderError) as exc:
        provider.analyze(AnalysisInput(idea='Local bakery business',geography='India'))
    assert exc.value.code == 'network_unavailable'
    assert 'private detail' not in str(exc.value)


def test_unconfigured_ai_endpoint(monkeypatch):
    from fastapi.testclient import TestClient
    from app.config import get_settings
    from app.main import create_app
    with monkeypatch.context() as m:
        for name in ('BIZPILOT_LLM_BASE_URL','BIZPILOT_LLM_MODEL','BIZPILOT_LLM_API_KEY'):
            m.setenv(name, '')
        get_settings.cache_clear()
        try:
            with TestClient(create_app()) as client:
                assert client.post('/api/v1/intelligence/analyze',json={'idea':'Local bakery business','geography':'India'}).status_code == 503
        finally:
            get_settings.cache_clear()
