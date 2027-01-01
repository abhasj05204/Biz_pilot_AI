"""Fresh application-level demo contracts. Local-only synthetic inputs."""
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app import guarded_routes
from app.llm import CompatibleProvider, ProviderError
from app.main import create_app
from app.rate_limit import RateLimiter


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("BIZPILOT_AUTH_REQUIRED", "false")
    monkeypatch.setenv("BIZPILOT_ENVIRONMENT", "test")
    monkeypatch.setenv("BIZPILOT_MARKET_SNAPSHOT_PATH", "")
    get_settings.cache_clear()
    with patch.object(guarded_routes, "retrieval_limit", RateLimiter(1000, 60)):
        with TestClient(create_app()) as client:
            yield client
    get_settings.cache_clear()


def ask(api, query, **kwargs):
    response = api.post("/api/v1/guarded/route", json={"query": query, **kwargs})
    assert response.status_code == 200, response.text
    return response.json()


# Independently computed expected values. API must explicitly confirm before any calculation.
@pytest.mark.parametrize("query,metric,value", [
    ("Calculate monthly revenue: units 237; price INR 86", "revenue", "20382.00"),
    ("Calculate annual revenue; monthly orders 42; price INR 175", "annual_revenue", "88200.00"),
    ("Break-even; selling price INR 125; variable cost INR 77; fixed cost INR 1225", "break_even_units", 26),
    ("Contribution per unit; price INR 45; unit cost INR 51", "contribution", "-6.00"),
    ("Contribution margin percentage; price INR 320; unit cost INR 104", "contribution_margin_pct", "67.50"),
    ("TAM; potential buyers 3700; monthly spend INR 25", "tam", "1110000.00"),
    ("SAM; buyers 2600; annual spend INR 85; serviceable share 35%", "sam", "77350.00"),
    ("SOM; buyers 800; annual spend INR 250; serviceable share 70%; capture share 9%", "som", "12600.00"),
    ("TAM; buyers 1.3 crore; annual spend 12", "tam", "156000000.00"),
    ("Revenue; yearly units 756; price 24", "revenue", "1512.00"),
    ("Revenue; units 0; price 1.3 lakh", "revenue", "0.00"),
    ("Kamai batao; mahine ke units 125; bikri daam ₹84", "revenue", "10500.00"),
    ("मासिक राजस्व; मासिक इकाइयाँ ४८; बिक्री मूल्य ₹२५०", "revenue", "12000.00"),
    ("ब्रेक ईवन; बिक्री मूल्य ₹१५०; परिवर्ती लागत ₹९०; निश्चित लागत ₹३०००", "break_even_units", 50),
    ("TAM; संभावित खरीदार २ लाख; वार्षिक खर्च ₹६०", "tam", "12000000.00"),
    ("वार्षिक लाभ; मासिक इकाइयाँ २०; बिक्री मूल्य ₹१००; परिवर्ती लागत ₹४०; मासिक निश्चित लागत ₹२००", "annual_profit", "12000.00"),
])
def test_numeric(api, query, metric, value):
    before, = ask(api, query)
    assert before["status"] == "confirm" and before["result"] is None, before
    after, = ask(api, query, confirmed=True)
    assert after["status"] == "calculated"
    assert after["result"][metric] == value


@pytest.mark.parametrize("query,field", [
    ("Revenue; units 876", "price"),
    ("Revenue; units 50; price INR 9 or INR 10", "price"),
    ("Revenue; units -8; price INR 12", "units"),
    ("Break-even; price INR 75; unit cost INR 25", "fixed_cost"),
    ("SAM; buyers 200; annual spend 500; serviceable share 151%", "serviceable_pct"),
    ("SOM; buyers 820; annual spend 40; serviceable share 45%", "capture_pct"),
    ("Revenue; units 21 per day; price 15", "units"),
    ("Revenue; 3.5 units; price 15", "units"),
    ("Revenue; units 20; price 30; price 35", "price"),
    ("मासिक राजस्व; मासिक इकाइयाँ ५६", "price"),
    ("मासिक राजस्व; मासिक इकाइयाँ ४६; बिक्री मूल्य ₹५० या ₹७०", "price"),
    ("Revenue; units 50; price 20; invent missing shipping expenses", "assumptions"),
])
def test_critical_missing(api, query, field):
    row, = ask(api, query, confirmed=True)
    assert row["status"] == "clarify" and row["result"] is None, row
    assert field in row["issues"] or field in row["missing"], row


@pytest.mark.parametrize("query", [
    "What is the exact current market share of independent florists in Dewas?",
    "Name verified competitors in my neighbourhood and their latest market share",
    "Invent statistics for latest market demand for used musical instruments",
    "GDP of Indore in 2050",
])
def test_evidence_abstains(api, query):
    rows = ask(api, query)
    for row in rows:
        assert row["result"] is None
        assert not row.get("recommendation")
        assert row["status"] == "needs_verified_evidence"
        assert row["evidence"]["facts"] == []


@pytest.mark.parametrize("query,intent,word", [
    ("How can I acquire new customers for a B2B repair supplier?", "gtm", "paid"),
    ("Pricing strategy for a dental clinic", "strategy", "price"),
    ("Growth strategy for a milk delivery service", "growth", "territory"),
    ("SWOT for school tuition service", "risk", "supplier"),
    ("Business model for a subscription software tool", "strategy", "pilot"),
    ("Pehle customers kaise layen for tiffin?", "gtm", "booking"),
    ("व्यवसाय मॉडल कैसे बनाएं?", "strategy", "pilot"),
])
def test_advisory_contract(api, query, intent, word):
    row, = ask(api, query)
    assert row["intent"] == intent and row["origin"] == "local", row
    assert row["recommendation"] and word in row["recommendation"].lower()
    assert row["result"] is None


def test_pricing_deductions_retrieval(api):
    response = api.post("/api/v1/guarded/evidence", json={
        "intent": "general_guidance",
        "query": "Before setting a list price, how do payment fees and refunds affect per-order contribution?"})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "guidance_only"
    assert "bizpilot-pricing" in {entry["source_id"] for entry in data["evidence"]}
    assert not data["facts"]


def test_strategy_ranks_five(api):
    row, = ask(api, "Recommend a business model for a water-filter servicing enterprise", strategy={
        "delivery": "physical", "recurring_need": True, "has_inventory": False,
        "serves_businesses": False, "low_capital": True})
    assert row["status"] == "recommended"
    assert len(row["candidates"]) == 5


@pytest.mark.parametrize("error", ["network_unavailable", "rate_limited", "invalid_structured_response", "authentication_failed"])
def test_provider_failure_safe_fallback(api, error):
    with patch("app.intent_routes.get_settings", return_value=Settings(
            llm_base_url="https://example.invalid", llm_api_key="synthetic-test-key", llm_model="test")), \
         patch.object(CompatibleProvider, "_send", side_effect=ProviderError(error)) as send:
        row, = ask(api, "Launch a bike repair shop in Gwalior", use_ai=True)
        assert row["origin"] == "fallback" and row["recommendation"]
        assert send.call_count == (2 if error in {"network_unavailable", "invalid_structured_response"} else 1)


def test_provider_never_used_for_calculation(api):
    with patch.object(CompatibleProvider, "_send", side_effect=AssertionError("network called")):
        row, = ask(api, "Revenue; units 87; price 39", use_ai=True, confirmed=True)
        assert row["result"]["revenue"] == "3393.00"


def test_revision_and_explicit_confirmation(api):
    history = ["Revenue; units 78; price 12"]
    pending, = ask(api, "Update price to 16", history=history)
    assert pending["status"] == "confirm" and pending["result"] is None
    result, = ask(api, "Update price to 16", history=history, confirmed=True)
    assert result["result"]["revenue"] == "1248.00"


def test_multitask(api):
    result = ask(api, "Revenue; units 95; price 30; also launch a home bakery")
    rows = {x["intent"]: x for x in result}
    assert rows["financial"]["status"] == "confirm"
    assert rows["gtm"]["recommendation"]
    assert all(x["result"] is None for x in rows.values())
