from pathlib import Path
import runpy

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from app.intent_routes import router
from app.intent_routing import extract

app = FastAPI()
app.include_router(router)
client = TestClient(app)
URL = "/api/v1/guarded/route"

FINANCE = [
    "monthly units 200", "price ₹500", "unit cost ₹250",
    "fixed cost ₹1,20,000 per year", "cash ₹1 lakh",
]
MARKET = ["buyers 1,000", "monthly spend ₹100", "reachable share 40%", "capture 10%"]


def ask(query, **options):
    response = client.post(URL, json=dict(query=query, **options))
    assert response.status_code == 200
    return response.json()


def test_frozen_routing_evaluation():
    path = Path(__file__).resolve().parents[1] / "evaluation" / "evaluate_f02.py"
    result = runpy.run_path(str(path))["evaluate"]()
    assert result["total"] >= 100
    assert result["correct"] / result["total"] >= .90


@pytest.mark.parametrize("topic, fields, index, expected", [
    ("profit", FINANCE, 0, "units"),
    ("profit", FINANCE, 1, "price"),
    ("profit", FINANCE, 2, "variable_cost"),
    ("profit", FINANCE, 3, "fixed_cost"),
    ("profit", FINANCE, 4, "cash"),
    ("market size", MARKET, 0, "buyers"),
    ("market size", MARKET, 1, "annual_spend"),
    ("market size", MARKET, 2, "serviceable_pct"),
    ("market size", MARKET, 3, "capture_pct"),
])
@pytest.mark.parametrize("confirmed", [False, True])
def test_each_critical_input_is_required(topic, fields, index, expected, confirmed):
    query = topic + "; " + "; ".join(fields[:index] + fields[index+1:])
    row, = ask(query, confirmed=confirmed)
    assert row["status"] == "clarify"
    assert row["missing"] == [expected]
    assert row["result"] is None


def test_financial_conversion_and_confirmation():
    query = "munafa; " + "; ".join(FINANCE)
    row, = ask(query)
    assert row["status"] == "confirm"
    assert row["inputs"]["fixed_cost"] == "10000"
    assert row["inputs"]["cash"] == "100000"
    assert row["currency"] == "INR"
    row, = ask(query, confirmed=True)
    assert row["status"] == "calculated"
    assert row["result"]["profit"] == "40000.00"


def test_market_and_competitor_routing():
    query = "market size; " + "; ".join(MARKET) + "; also identify competitors"
    market, competitor = ask(query, confirmed=True)
    assert market["result"]["som"] == "48000.00"
    assert competitor["status"] == "needs_verified_evidence"
    assert competitor["evidence"]["evidence"] == []


@pytest.mark.parametrize("replacement, issue", [
    ("fixed cost ₹-1000", "fixed_cost"),
    ("fixed cost ₹1000 or ₹2000", "fixed_cost"),
    ("fixed cost ₹1000; fixed cost ₹2000", "fixed_cost"),
    ("fixed cost $1000", "currency"),
    ("fixed cost ₹100 daily", "fixed_cost"),
    ("fixed cost ₹1000 per month per year", "fixed_cost"),
])
def test_invalid_and_ambiguous_inputs_block_execution(replacement, issue):
    query = "profit; " + "; ".join([*FINANCE[:3], replacement, FINANCE[4]])
    row, = ask(query, confirmed=True)
    assert row["status"] == "clarify"
    assert issue in row["issues"]
    assert row["result"] is None


def test_follow_up_and_conflicting_update():
    first = "profit; " + "; ".join(FINANCE[:4])
    row, = ask("cash ₹1 lakh", history=[first], confirmed=True)
    assert row["status"] == "calculated"
    row, = ask("price ₹600; cash ₹1 lakh", history=[first], confirmed=True)
    assert row["status"] == "clarify"
    assert "price" in row["issues"]
    row, = ask("update price ₹600; cash ₹1 lakh", history=[first], confirmed=True)
    assert row["result"]["profit"] == "60000.00"


def test_unrelated_turn_does_not_reuse_old_calculator_values():
    row, = ask("cash ₹1 lakh", history=["profit; price ₹500", "who are the competitors?"])
    assert row["intent"] == "general"


def test_supported_input_spellings():
    values, currencies, issues = extract(
        "saal ke units 1200, price rs. 2,500, prati unit kharcha inr 500, "
        "monthly overhead inr 1.5 lakh, cash inr 1 crore", "financial"
    )
    assert values == {"units": 100, "price": 2500, "variable_cost": 500,
                      "fixed_cost": 150000, "cash": 10000000}
    assert set(currencies.values()) == {"INR"}
    assert not issues
