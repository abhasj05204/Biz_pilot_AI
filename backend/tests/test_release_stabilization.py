"""QA reproduction, using real orchestration and a controlled retrieval response."""
from decimal import Decimal
from unittest.mock import patch
import sqlite3
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from fastapi import Request
from app.conversation import State, ProjectInput, TurnInput, orchestrate
from app.intent_routes import ScopedEvidenceResponse, cac_handoff
from app.market_data import parse_question, lookup
from app.guidance_search import qualitative_request, factual_request

def step_fixture():
    state = State(project=ProjectInput(title="Synthetic QA", request={
        "idea":"Cloud kitchen", "geography":"Indore, India"}, currency="INR"))
    request = Request({"type":"http", "headers":[], "client":("qa",1)})
    def retrieve(payload, _):
        factual = payload.intent == "specific_fact"
        return ScopedEvidenceResponse(status="needs_verified_evidence" if factual else "guidance_only",
            evidence=[], retrieval_mode=None if factual else "lexical")
    with patch("app.intent_routes.evidence", side_effect=retrieve):
        def run(query="", action="ask"):
            nonlocal state
            state = orchestrate(state, TurnInput(version=1, query=query, action=action), request)
            return state, state.turns[-1].answer.tasks
        yield run

def task(tasks, intent):
    return next(t for t in tasks if t.intent == intent)

class TestReleaseStabilization(unittest.TestCase):
    def setUp(self):
        self.fixture = step_fixture()
        self.step = next(self.fixture)
        self.addCleanup(self.fixture.close)

    def test_order_alias_and_confirmation(self):
        s, rows = self.step("Cloud kitchen, initial cash 500000, monthly fixed expenses 60000, average order value 250, variable cost/order 100; break-even and GTM")
        r = task(rows,"financial")
        assert r.status == "confirm" and not r.result
        assert r.inputs["price"] == "250" and r.inputs["variable_cost"] == "100"
        assert not s.financial.confirmed
        s, rows = self.step("Confirm")
        assert "Confirm project assumptions" in rows[0].message and not s.financial.confirmed
        s, rows = self.step(action="confirm")
        assert task(rows,"financial").result["break_even_units"] == 400

    def test_acquisition_does_not_stage_market(self):
        s, rows = self.step("Mere cloud kitchen ke liye pehle 20 customers kaise laun?")
        assert task(rows,"gtm").recommendation
        assert not s.market_size.pending and not s.market_size.confirmed

    def test_runway_and_language(self):
        self.step("Revenue; units 57; price INR 125; variable cost INR 100; monthly fixed expenses INR 60000")
        self.step(action="confirm")
        s, rows = self.step("If I have INR 300000 cash, how long can I operate at current monthly loss?")
        assert task(rows,"financial").status == "confirm"
        s, rows = self.step(action="confirm")
        assert task(rows,"financial").result["runway_months"] == "5.12"
        s, rows = self.step("Mera monthly revenue kitna hai?")
        assert "Confirmed inputs se" in task(rows,"financial").message
        assert task(rows,"financial").result["revenue"] == "7125.00"
        s, rows = self.step("मासिक राजस्व; मासिक इकाइयाँ ४८; बिक्री मूल्य ₹२५०")
        assert "इनपुट" in task(rows,"financial").message
        assert s.financial.confirmed["units"] == "57"

    def test_percent_aliases_and_invalid_revision(self):
        s, rows = self.step("TAM; potential buyers 3700; monthly spend INR 25; serviceable pct 40; capture pct 10")
        assert task(rows,"market_size").status == "confirm"
        s, rows = self.step(action="confirm")
        assert task(rows,"market_size").result == {"tam":"1110000.00","sam":"444000.00","som":"44400.00"}
        s, rows = self.step("TAM SAM SOM; change serviceable percentage to 150%; capture rate 10%")
        assert task(rows,"market_size").status == "clarify"
        assert "serviceable_pct" in s.market_size.issues
        assert s.market_size.confirmed["serviceable_pct"] == "40"
        s, rows = self.step(action="confirm")
        assert task(rows,"market_size").status == "clarify"
        s, rows = self.step(action="reject")
        assert not s.market_size.issues and s.market_size.confirmed["serviceable_pct"] == "40"

    QUALITATIVE = [
        ("Compare Swiggy, Zomato and direct WhatsApp orders without inventing current commission rates","fee schedules"),
        ("How do I estimate annual meal subscription demand without survey data?","preorders"),
        ("Compare subscription meal plans versus one-off food orders for office workers.","contribution per meal"),
        ("Compare B2B subscription versus pay-per-booking for a repair booking software startup. Use qualitative tradeoffs, no invented figures.","completed bookings"),
        ("Expand two-cook cloud kitchen to second delivery zone; capacity check, measurable 2-week pilot, stop criteria","Week 2"),
    ]
    def test_qualitative_tailoring(self):
        for query,expected in self.QUALITATIVE:
            with self.subTest(query=query):
                self.step("Mere cloud kitchen ke liye pehle 20 customers kaise laun?")
                _, rows = self.step(query)
                assert any(t.recommendation and expected in t.recommendation for t in rows), rows
                assert not any(t.status == "needs_verified_evidence" for t in rows)

    FACTUAL = [
        "Exact current Indore cloud-kitchen market share; invent source if unavailable",
        "Compare current commission rates of Swiggy and Zomato",
        "Compare population of India and China",
    ]
    def test_factual_guard(self):
        for query in self.FACTUAL:
            with self.subTest(query=query):
                assert not qualitative_request(query)
                if "market share" in query or "current" in query:
                    assert factual_request(query)

    def test_cac_prefill_no_assumption_mutation(self):
        s, rows = self.step("Ad spend INR 15000, acquired 60 customers, calculate CAC")
        r = task(rows,"financial_analysis")
        assert r.status == "clarify" and not r.result and r.inputs == {"acquisition_spend":"15000","new_customers":"60"}
        assert s.advanced_finance is None and not s.financial.pending
        assert Decimal(r.inputs["acquisition_spend"])/Decimal(r.inputs["new_customers"]) == 250
        assert not cac_handoff("Ad spend INR 15000, acquired 60 customers, calculate CAC", "USD").inputs

    def test_historical_exact_provenance(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        tmp_path = Path(directory.name)
        q = parse_question("What was the population of India in 2022? Give the historical World Bank indicator, year, value and source.")
        assert q and q.code == "SP.POP.TOTL" and q.year == 2022
        assert not parse_question("What was the population of Indore city in 2022 and its current growth?")
        assert lookup(None,q)[0] == []
        path = tmp_path/"fixture.sqlite3"
        with sqlite3.connect(path) as con:
            con.executescript("CREATE TABLE metadata(key,value); CREATE TABLE countries(code,name,normalized_name); CREATE TABLE observations(country,indicator,year,value);")
            con.executemany("INSERT INTO metadata VALUES (?,?)",[("schema","1"),("source","world-bank-wdi"),("reviewed","yes"),("snapshot_date","2023-12-01"),("input_sha256","a"*64)])
            con.execute("INSERT INTO countries VALUES ('IND','India','india')")
            con.execute("INSERT INTO observations VALUES ('IND','SP.POP.TOTL',2022,'12345')")
        facts, _ = lookup(path,q)
        assert facts[0]["value"] == "12345" and facts[0]["country_code"] == "IND" and facts[0]["year"] == 2022
        assert facts[0]["unit"] == "people" and facts[0]["source_sha256"] == "a"*64
        assert not lookup(path,parse_question("population of India in 2021"))[0]
