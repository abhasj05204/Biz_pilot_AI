from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
import httpx
import pytest

from app.intent_routes import router
from app.guarded_routes import ScopedEvidenceResponse
from app.llm import CompatibleProvider, ProviderError

app = FastAPI()
app.include_router(router)
client = TestClient(app)
cases = (Path(__file__).parents[1] / "evaluation/f03.txt").read_text(encoding="utf-8").splitlines()


def library(payload, request):
    status = "needs_verified_evidence" if payload.intent == "specific_fact" else "no_evidence"
    return ScopedEvidenceResponse(status=status, evidence=[], retrieval_mode=None)


def benchmark():
    failures = []
    with patch("app.intent_routes.evidence", library):
        for index, line in enumerate(cases, 1):
            intents, query, *history = line.split("|")
            response = client.post("/api/v1/guarded/route", json=dict(query=query, history=history, confirmed=True))
            assert response.status_code == 200
            rows = response.json()
            valid = set(intents.split(",")) == {row["intent"] for row in rows}
            for row in rows:
                if row["intent"] in {"financial", "market_size"}:
                    if index in {51, 52, 53}:
                        key, expected = {51: ("profit", "400.00"), 52: ("som", "6000.00"),
                                         53: ("profit", "560.00")}[index]
                        valid &= bool(row["result"] and row["result"].get(key) == expected)
                    else:
                        assert row["status"] == "clarify" and row["result"] is None, line
                elif row["intent"] in {"market_research", "competitors"}:
                    valid &= row["status"] == "needs_verified_evidence" and not row.get("recommendation")
                else:
                    valid &= bool(row.get("recommendation") and not row["result"])
            if index <= 12 or index in {48, 50}:
                assert any(row["status"] == "clarify" for row in rows), line
            if not valid:
                failures.append(index)
    return failures


def test_contract():
    failures = benchmark()
    assert len(cases) >= 50 and len(failures) <= len(cases) * .1, failures


@pytest.mark.parametrize("content", ["{}", "bad json", '{"option":true}', '{"option":2}',
                                      '{"option":0,"tool":"market_size"}'])
def test_invalid_provider_response(content):
    provider = CompatibleProvider("https://example.org", "test", "example")
    with patch("httpx.Client.stream") as stream:
        stream.return_value.__enter__.return_value = httpx.Response(
            200, request=httpx.Request("POST", provider.url),
            json={"choices": [{"message": {"content": content}}]})
        with pytest.raises(ProviderError):
            provider.select_advice("pick", {})
        assert stream.call_count == 2


def test_rate_limit_fallback():
    from app.config import Settings
    settings = Settings(llm_base_url="https://example.org", llm_api_key="test", llm_model="example")
    with patch("app.intent_routes.evidence", library), patch("app.intent_routes.get_settings", return_value=settings), \
            patch.object(CompatibleProvider, "_send", side_effect=ProviderError("rate_limited")) as send:
        row, = client.post("/api/v1/guarded/route", json={"query": "launch a clinic", "use_ai": True}).json()
        assert row["origin"] == "fallback" and row["recommendation"]
        assert send.call_count == 1


def test_followup_preserves_industry_and_language():
    with patch("app.intent_routes.evidence", library):
        row, = client.post("/api/v1/guarded/route", json={
            "query": "Ab budget kam hai", "history": ["How should I launch a salon?"]
        }).json()
    assert row["intent"] == "gtm"
    assert "actual visits" in row["recommendation"]
    assert row["origin"] == "local"


@pytest.mark.parametrize("option", [0, 1])
def test_provider_accepts_only_valid_option(option):
    provider = CompatibleProvider("https://example.org", "test", "example")
    with patch("httpx.Client.stream") as stream:
        stream.return_value.__enter__.return_value = httpx.Response(
            200, request=httpx.Request("POST", provider.url),
            json={"choices": [{"message": {"content": f'{{"option":{option}}}'}}]})
        assert provider.select_advice("pick", {}) == option
        assert stream.call_count == 1


def test_provider_malformed_message_retries():
    provider = CompatibleProvider("https://example.org", "test", "example")
    with patch("httpx.Client.stream") as stream:
        stream.return_value.__enter__.return_value = httpx.Response(
            200, request=httpx.Request("POST", provider.url),
            json={"choices": [{"message": None}]})
        with pytest.raises(ProviderError, match="invalid_structured_response"):
            provider.select_advice("pick", {})
        assert stream.call_count == 2
