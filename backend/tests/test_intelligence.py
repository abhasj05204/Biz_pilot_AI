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
    from urllib.error import URLError
    def fail(*args, **kwargs):
        raise URLError('private detail')
    monkeypatch.setattr('app.llm.urlopen',fail)
    provider = CompatibleProvider('https://example.com','fake','test')
    with pytest.raises(ProviderError,match='Provider unavailable'):
        provider.analyze(AnalysisInput(idea='Local bakery business',geography='India'))
