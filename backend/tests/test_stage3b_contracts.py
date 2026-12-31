"""Stage 3B generalization checks, independent of public BIB cases."""
import sys
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.intent_routing import classify, extract, clean
from app.intent_routes import router
from app.calculators import FinancialCall,MarketCall
from app.guidance_search import normalize_query,factual_request
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"llm/stage3b"),str(ROOT/"llm/stage3")]
from expand import build

def test_production_tool_arguments():
    cases=[r for r in build() if r["kind"]=="tool"]
    assert len(cases)==6
    for r in cases:
        s=r["spec"]
        schema,intent=(FinancialCall,"financial") if s["tool"]=="financial_metrics" else (MarketCall,"market_size")
        actual=schema.model_validate(s)
        parsed,_,issues=extract(clean(r["messages"][1]["content"]),intent)
        assert not issues and parsed==actual.arguments.model_dump()

def test_tradeoff_diagnostic_and_capacity_routing():
    assert classify("Should we prioritize marketing or fulfillment quality first?")==["general"]
    assert classify("Which test would diagnose whether delays are due to packaging or pricing?")==["general"]
    assert classify("What capacity limits are enough to onboard additional accounts?")==["growth"]
    assert classify("Launch customer acquisition campaign and calculate revenue")==["gtm","financial"]
    assert classify("Calculate profit and assess risk")==["financial","risk"]
    assert classify("Latest market share data for delivery") == ["market_research"]

def test_concept_normalization_retains_source_terms():
    q=normalize_query("A single purchase versus recurring payment for a software add-on")
    assert {"single","purchase","subscriptions","recurring","software"}<=set(q.split())
    q=normalize_query("Damaged items and subcontractor costs")
    assert {"damaged","items","subcontractor","costs","returns","utilization"}<=set(q.split())

def test_measurement_methodology_not_current_fact():
    app=FastAPI();app.include_router(router);client=TestClient(app)
    url="/api/v1/guarded/route"
    response=client.post(url,json={"query":"Which metrics should we track for inventory spoilage and supplier quality?","use_ai":False})
    assert response.status_code==200
    tasks=response.json()
    assert all(t["status"]!="needs_verified_evidence" for t in tasks)
    response=client.post(url,json={"query":"What current statistics on stock damage should we collect for today?","use_ai":False})
    assert response.status_code==200
    assert any(t["status"]=="needs_verified_evidence" for t in response.json())
