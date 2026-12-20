"""Provider mock tests: no secret, paid API, or network calls."""
import json
from pathlib import Path
import httpx

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.grounded_analysis import GroundedAnalysis
from app.intelligence import AnalysisInput
from app.llm import CompatibleProvider, ProviderError, strict_json_schema
from app.main import create_app


ANALYSIS = {
    "summary": "Illustrative small food subscription pilot.",
    "assumptions": ["Students may prefer prepaid deliveries."],
    "risks": [{
        "category": "market", "description": "Demand may be insufficient.",
        "likelihood": "unknown", "impact": "unknown",
        "mitigation": "Interview prospective customers.",
    }],
    "audiences": [{
        "segment": "College students", "needs": ["Affordable meals"],
        "validation_method": "Customer interviews",
    }],
    "monetization": [{
        "revenue_model": "Subscriptions", "pricing_approach": "Test prices",
        "assumptions": ["Students accept prepaid plans."],
    }],
    "launch_steps": [{
        "action": "Run a small pilot", "channel": "Campus",
        "success_metric": "Number of paid renewals",
    }],
    "validation_questions": ["Will students prepay for meals?"],
}


class FakeResponse:
    def __init__(self, content):
        self.data = json.dumps({"choices": [{"message": {"content": json.dumps(content)}}]}).encode()
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def raise_for_status(self):
        pass
    def iter_bytes(self):
        yield self.data


def test_groq_strict_format_and_valid_output(monkeypatch):
    sent = {}
    def fake_urlopen(self, method, url, **kwargs):
        sent.update(kwargs['json'])
        assert kwargs['headers']['Authorization'] == 'Bearer secret-do-not-display'
        return FakeResponse({"analysis": ANALYSIS, "citations": ["E1"]})
    monkeypatch.setattr("app.llm.httpx.Client.stream", fake_urlopen)
    provider = CompatibleProvider("https://api.groq.com/openai/v1", "secret-do-not-display", "openai/gpt-oss-120b")
    result = provider.analyze_grounded(AnalysisInput(idea="College tiffin subscription business", geography="India"), [{
        "evidence_id": "E1", "source_id": "seed", "title": "Notes",
        "url": "https://example.com", "word_offset": 0, "excerpt": "Customer interviews",
    }])
    assert result.citations == ["E1"]
    assert result.analysis.risks[0].likelihood == "unknown"
    assert sent["response_format"]["type"] == "json_schema"
    assert sent["response_format"]["json_schema"]["strict"] is True
    assert sent["max_completion_tokens"] == 5000
    assert sent["reasoning_effort"] == "low"
    assert "secret-do-not-display" not in json.dumps(sent)


def test_groq_schema_requires_all_properties():
    schema = strict_json_schema(GroundedAnalysis)
    assert schema["required"] == ["analysis", "citations"]
    assert schema["additionalProperties"] is False
    assert schema["$defs"]["BusinessAnalysis"]["additionalProperties"] is False
    assert "minItems" not in json.dumps(schema)


def test_provider_rejects_invalid_response_without_leaking(monkeypatch):
    monkeypatch.setattr("app.llm.httpx.Client.stream", lambda *a, **kw: FakeResponse({"invalid": "payload"}))
    provider = CompatibleProvider("https://api.groq.com/openai/v1", "not-for-logs", "openai/gpt-oss-120b")
    with pytest.raises(ProviderError) as exc:
        provider.analyze(AnalysisInput(idea="Small bakery start-up", geography="India"))
    assert exc.value.code == "invalid_structured_response"
    assert "not-for-logs" not in str(exc.value)


def test_provider_http_error_categorized(monkeypatch):
    def reject(*args, **kwargs):
        request = httpx.Request("POST", "https://api.groq.com/")
        response = httpx.Response(429, request=request)
        raise httpx.HTTPStatusError("rate limited", request=request, response=response)
    monkeypatch.setattr("app.llm.httpx.Client.stream", reject)
    provider = CompatibleProvider("https://api.groq.com/openai/v1", "fake", "openai/gpt-oss-120b")
    with pytest.raises(ProviderError) as exc:
        provider.analyze(AnalysisInput(idea="Small bakery start-up", geography="India"))
    assert exc.value.code == "rate_limited"


def test_grounded_endpoint_with_mock_llm(monkeypatch):
    manifest = Path(__file__).resolve().parents[2] / "rag" / "knowledge" / "manifest.json"
    with monkeypatch.context() as m:
        m.setenv("BIZPILOT_RAG_MANIFEST", str(manifest))
        m.setenv("BIZPILOT_LLM_BASE_URL", "https://api.groq.com/openai/v1")
        m.setenv("BIZPILOT_LLM_MODEL", "openai/gpt-oss-120b")
        m.setenv("BIZPILOT_LLM_API_KEY", "test-only")
        get_settings.cache_clear()
        try:
            def fake_analyze(self, request, evidence):
                assert evidence and evidence[0]["evidence_id"] == "E1"
                assert "bizpilot-food-service" in {item["source_id"] for item in evidence}
                return GroundedAnalysis.model_validate({"analysis": ANALYSIS, "citations": ["E1"]})
            m.setattr(CompatibleProvider, "analyze_grounded", fake_analyze)
            with TestClient(create_app()) as client:
                response = client.post("/api/v1/intelligence/grounded", json={
                    "idea": "Subscription tiffin food pricing for students in India",
                    "geography": "India",
                })
                assert response.status_code == 200, response.text
                data = response.json()
                assert data["citations"] == ["E1"]
                assert data["evidence"][0]["evidence_id"] == "E1"
                assert "bizpilot-food-service" in {item["source_id"] for item in data["evidence"]}
                assert data["analysis"]["monetization"][0]["revenue_model"] == "Subscriptions"
        finally:
            get_settings.cache_clear()


def test_grounded_endpoint_safe_schema_error(monkeypatch):
    manifest = Path(__file__).resolve().parents[2] / "rag" / "knowledge" / "manifest.json"
    with monkeypatch.context() as m:
        m.setenv("BIZPILOT_RAG_MANIFEST", str(manifest))
        m.setenv("BIZPILOT_LLM_BASE_URL", "https://api.groq.com/openai/v1")
        m.setenv("BIZPILOT_LLM_MODEL", "openai/gpt-oss-120b")
        m.setenv("BIZPILOT_LLM_API_KEY", "secret-not-in-error")
        get_settings.cache_clear()
        try:
            def fail(*args, **kwargs):
                raise ProviderError("invalid_structured_response")
            m.setattr(CompatibleProvider, "analyze_grounded", fail)
            with TestClient(create_app()) as client:
                response = client.post("/api/v1/intelligence/grounded", json={
                    "idea": "Subscription tiffin food pricing for students in India",
                    "geography": "India",
                })
                assert response.status_code == 502
                assert "secret-not-in-error" not in response.text
        finally:
            get_settings.cache_clear()
