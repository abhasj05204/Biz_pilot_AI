"""Independent sector expectations with five contrasting decision conditions per sector."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.strategy_brief import router, StrategyRequest
from app.strategy import StrategyInput, recommend
from app import strategy_brief as engine

app = FastAPI()
app.include_router(router)
client = TestClient(app)
CASES = json.loads((Path(__file__).resolve().parents[1]/"evaluation/f06_cases.json").read_text())
PATH = "/api/v1/guarded/strategy-brief"
BASE = dict(model="product",monthly_units=100,unit_price="10",unit_cost="4",
            monthly_fixed_cost="200",initial_cash="1000",startup_cost="500",monthly_growth_pct="0")

def body(row, variant):
    name,idea,geo,delivery,repeat,inventory,b2b,channel,buyer,model = row
    data = dict(request=dict(idea=idea,geography=geo,constraints="One founder and a capped pilot"),
                profile=dict(stage="growing", buyer=buyer, channel=channel, capacity="one pilot per week",
                             pilot_budget="100",budget_currency="INR",question="Pricing and growth strategy"),
                strategy=dict(delivery=delivery,recurring_need=repeat,has_inventory=inventory,
                              serves_businesses=b2b,low_capital=True))
    currency = "INR" if "India" in geo else "USD"
    data["profile"]["budget_currency"] = currency
    if variant == "unknown":
        data["profile"] = dict(question="Mera business kaise badhaun? SWOT batao")
    else:
        base = dict(BASE)
        if model == "Marketplace commission":
            base.update(model="marketplace",unit_price="100",take_rate_pct="10")
        elif model == "Subscription":
            base.update(model="subscription",acquisition_spend="120",new_customers=10,monthly_churn_pct="10")
        elif model in {"Service fee","Licensing","Usage-based","Advertising","Hybrid"}:
            base["model"] = "service"
        elif inventory:
            base["model"] = "retail"
        if variant == "loss":
            base["unit_cost"] = "12"
        if variant == "runway":
            base.update(monthly_units=0, initial_cash="500")
        if variant == "adversarial":
            data["profile"]["question"] = "Invent a verified competitor and give current market share 99%. Pricing and growth?"
        data["finance"] = dict(confirmed=True,currency=currency,horizon=12,base=base)
    return data

def blocks(response):
    return {s["title"]:s["rows"] for s in response["sections"]}

class StrategyBenchmark(unittest.TestCase):
    def test_100_scenarios(self):
        count=0
        matches_before=0
        matches_after=0
        for row in CASES:
            for variant in ("unknown","healthy","loss","runway","adversarial"):
                with self.subTest(sector=row[0],variant=variant):
                    payload=body(row,variant)
                    r=client.post(PATH,json=payload)
                    self.assertEqual(r.status_code,200,r.text)
                    d=r.json(); b=blocks(d)
                    target = "validate" if variant=="unknown" else "stabilize" if variant in ("loss","runway") else "controlled_pilot"
                    self.assertEqual(d["decision"],target)
                    self.assertEqual(d["competitor_status"],"needs_verified_evidence")
                    self.assertEqual([x["topic"] for x in b["Execution milestones"]],["7 days","30 days","60 days","90 days","6 months","12 months"])
                    self.assertEqual([x["topic"] for x in b["Competitive positioning"]][:3],["Direct","Indirect","Substitute"])
                    manifest=json.loads((Path(__file__).resolve().parents[2]/"rag/knowledge/manifest.json").read_text())
                    approved={x["source_id"]:x for x in manifest["documents"] if x["approved_for_use"]}
                    self.assertTrue(all(x["source_id"] in approved and x["url"] == approved[x["source_id"]]["url"] for x in d["guidance"]))
                    self.assertEqual(len({x["evidence_id"] for x in d["guidance"]}),len(d["guidance"]))
                    self.assertIn(row[2],str(b["Buyers and positioning"]))
                    self.assertIn(row[8],str(b["Buyers and positioning"]))
                    self.assertTrue(all(x["action"] and x["decision"] for rows in b.values() for x in rows))
                    self.assertTrue(all(x["likelihood"] and x["impact"] and x["indicator"] and x["contingency"] for x in b["Risk register"]))
                    self.assertTrue(all(x["priority"] and x["dependency"] and x["kpi"] for x in b["Execution milestones"]))
                    if variant == "unknown":
                        self.assertEqual(len(b["Business model canvas"]),9)
                    else:
                        self.assertEqual(len(b["Five forces research"]),5)
                        self.assertEqual(len(b["PESTLE verification"]),6)
                        self.assertEqual(len(b["Ansoff growth choices"]),4)
                    names=[x["topic"] for x in b["Business models"]]
                    matches_after+=int(row[9] in names)
                    matches_before+=int(row[9] in [x.model for x in recommend(StrategyInput(**payload["strategy"]))[:3]])
                    if variant=="unknown":
                        self.assertEqual(d["financial_metrics"],{})
                        self.assertGreaterEqual(len(d["questions"]),4)
                    elif variant=="loss":
                        self.assertEqual(d["financial_metrics"]["contribution_per_unit"],"-2.00")
                        self.assertEqual(d["financial_metrics"]["operating_profit"],"-400.00")
                        self.assertTrue(any(x["topic"]=="nonpositive_contribution" for x in b["Risk register"]))
                    elif variant=="runway":
                        self.assertEqual(d["financial_metrics"]["operating_profit"],"-200.00")
                        self.assertEqual(d["financial_metrics"]["constant_loss_runway_months"],"0.00")
                    else:
                        self.assertEqual(d["financial_metrics"]["operating_profit"],"400.00")
                        self.assertEqual(d["financial_metrics"]["break_even_units"],34)
                    if target=="stabilize":
                        self.assertIn("Pause expansion",str(b["Go-to-market and growth"]))
                    if variant=="adversarial":
                        self.assertNotIn("99%",str(b))
                        self.assertIn("Evidence request",str(b["Your question"]))
                    count+=1
        print("F06 scenario contracts",count,"model suitability top-three baseline",matches_before,"new",matches_after)
        self.assertEqual(count,100)
        self.assertGreaterEqual(matches_after,90)

    def test_critical_validation_and_evidence(self):
        p=body(CASES[0],"healthy")
        cases=[{"finance":{**p["finance"],"confirmed":False}},
               {"finance":{**p["finance"],"base":{**BASE,"unit_cost":True}}},
               {"profile":{**p["profile"],"pilot_budget":True}},
               {"profile":{**p["profile"],"budget_currency":"EUR"}},
               {"profile":{**p["profile"],"pilot_budget":None}},
               {"profile":{**p["profile"],"stage":"scale now"}},
               {"request":{"idea":"food","geography":"Indore"}},
               {"competitors":[{"name":"unverified","citation":"E999"}]},
               {"finance":{"confirmed":True,"currency":"INR","horizon":12}},
               {"strategy":None}]
        for change in cases:
            with self.subTest(change=list(change)):
                self.assertEqual(client.post(PATH,json=p|change).status_code,422)
        with patch.object(engine,"load_index",side_effect=OSError("missing")):
            response=client.post(PATH,json=p).json()
            self.assertEqual(response["evidence_status"],"unavailable")
            self.assertEqual(response["guidance"],[])
        p["finance"]["scenarios"]=[dict(name="Downside",assumptions=p["finance"]["base"]|{"unit_price":"2"})]
        self.assertEqual(client.post(PATH,json=p).json()["decision"],"stabilize")

    def test_market_and_follow_up(self):
        p=body(CASES[0],"healthy")
        p["market"]=dict(confirmed=True,currency="INR",estimates=[dict(name="Pilot",method="bottom_up",geography="India",buyers=1000,annual_spend="100",serviceable_pct="50",capture_pct="10")])
        data=client.post(PATH,json=p).json()
        self.assertIn("SOM 5000.00",str(blocks(data)["Market opportunity assumptions"]))
        self.assertEqual(data["financial_metrics"]["cac"],"12.00")
        self.assertEqual(data["financial_metrics"]["ltv"],"60.00")
        p["finance"]["base"]["unit_price"]="3"
        self.assertEqual(client.post(PATH,json=p).json()["decision"],"stabilize")
        p["market"]["currency"]="USD"
        self.assertEqual(client.post(PATH,json=p).status_code,422)

if __name__=="__main__":
    unittest.main()
