"""Regression coverage for scoped calculations and explicit confirmation."""
from decimal import Decimal
import pytest
from fastapi import Request
from app.conversation import State, ProjectInput, TurnInput, orchestrate, confirmed_market_request
from app.intent_routes import calculator_task, RouteRequest
from app.intent_routing import clean, extract

def step(state=None, q="", action="ask"):
    state = state or State(project=ProjectInput(title="Original Stage 3 test", currency="INR",
        request={"idea":"Repair service", "geography":"India","constraints":"Limited capital"}))
    return orchestrate(state, TurnInput(version=1, query=q, action=action),
                        Request({"type":"http","headers":[],"client":("test",1)}))

@pytest.mark.parametrize("query,metric,expected", [
    ("Calculate monthly revenue: 83 units sold at price ₹125", "revenue", "10375.00"),
    ("Break-even; selling price ₹180; variable cost ₹130; fixed cost ₹1301", "break_even_units", 27),
    ("Contribution margin per unit; price ₹70; variable cost ₹90", "contribution", "-20.00"),
    ("Estimate TAM from 750 potential buyers with monthly spend ₹35", "tam", "315000.00"),
    ("Calculate SAM; buyers 280; annual spend ₹430; serviceable share 25%", "sam", "30100.00"),
    ("Revenue: yearly units 2400; price 18", "revenue", "3600.00"),
    ("Calculate annual revenue; monthly orders 30; price INR 95", "annual_revenue", "34200.00"),
    ("Contribution margin percentage; price ₹100; unit cost ₹65", "contribution_margin_pct", "35.00"),
    ("TAM; buyers 1.2 lakh; annual spend 35", "tam", "4200000.00"),
    ("Contribution margin; price 0; variable cost 0", "contribution", "0.00"),
    ("break even; price 5; unit cost 7; fixed cost 100", "break_even_units", None),
])
def test_scoped_query(query, metric, expected):
    s=step(q=query);t=s.turns[-1].answer.tasks[0]
    assert t.status=="confirm" and t.result is None and not t.missing
    # Serialize and restore exactly as DB JSON before explicit confirmation.
    s=step(State.model_validate_json(s.model_dump_json()),action="confirm")
    assert s.turns[-1].answer.tasks[0].result[metric]==expected
    if metric in ("tam","sam"):
        assert confirmed_market_request(s) is None

@pytest.mark.parametrize("query,field", [
    ("Revenue; price 20","units"),("Revenue; 300 units sold","price"),
    ("Revenue; 10 or 20 units; price 12","units"),
    ("Revenue; units 99; price -100","price"),
    ("Revenue; units 10; price ₹50 or €60","price"),
    ("Revenue; 33 units per week; price ₹12","units"),
    ("Revenue; 1.5 units sold; price ₹20","units"),
    ("TAM; potential buyers 200; annual spend 42; reach 101%","serviceable_pct"),
    ("Break-even; price ₹90; unit cost ₹25","fixed_cost"),
    ("Contribution margin; unit cost ₹30","price"),
    ("SAM; annual spend 70; buyers 300","serviceable_pct"),
    ("Revenue; 40 units sold; price ₹25; add unspecified shipping fee","assumptions"),
    ("Revenue; units 10; price ₹15; price ₹25","price"),
])
def test_critical_scope_missing_or_invalid(query,field):
    s=step(q=query);t=s.turns[-1].answer.tasks[0]
    assert t.status=="clarify" and t.result is None and field in t.missing+list(t.issues)
    if s.financial.pending or s.financial.issues or s.market_size.pending or s.market_size.issues:
        t=step(s,action="confirm").turns[-1].answer.tasks[0]
        assert t.status=="clarify" and t.result is None

def test_revision_and_expanded_scope():
    s=step(q="Revenue; 130 units sold; price ₹10")
    s=step(s,action="confirm")
    assert s.turns[-1].answer.current_finance=={"revenue":"1300.00"}
    s=step(s,q="update price ₹15")
    assert s.turns[-1].answer.tasks[0].status=="confirm"
    assert s.turns[-1].answer.current_finance is None
    s=step(s,action="reject")
    assert s.turns[-1].answer.current_finance=={"revenue":"1300.00"}
    s=step(s,q="revenue and break-even; variable cost ₹4; fixed cost ₹600")
    assert s.turns[-1].answer.tasks[0].status=="confirm"
    s=step(s,action="confirm")
    assert s.turns[-1].answer.tasks[0].result["break_even_units"]==100

def test_scoped_stateless():
    q="Revenue; 88 units sold; price ₹25"
    p=RouteRequest(query=q)
    assert calculator_task("financial",clean(q),p).status=="confirm"
    assert calculator_task("financial",clean(q),p.model_copy(update={"confirmed":True})).result=={"revenue":"2200.00"}
