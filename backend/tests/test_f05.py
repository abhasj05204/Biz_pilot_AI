"""Independent exact, hand-calculated references and HTTP safety contracts."""
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from app.config import Settings
from app import financial_analysis
from decimal import Decimal as D
from time import perf_counter
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.calculators import router
from app.intent_routes import router as intent_router
from app.financial_analysis import Assumptions, analyse
from app.scenarios import ScenarioInput, compare_scenarios
from app.intent_routing import clean,extract

app=FastAPI();app.include_router(router);app.include_router(intent_router)
client=TestClient(app)
ROOT="/api/v1/guarded/"
BASE=dict(model="product",monthly_units=100,unit_price="10",unit_cost="4",monthly_fixed_cost="200",initial_cash="1000",startup_cost="500",monthly_growth_pct="0")
def req(**kwargs):
    return dict(confirmed=True,currency="INR",horizon=12,base=BASE)|kwargs
def change(**kwargs):
    return BASE|kwargs

class F05(unittest.TestCase):
    def test_reference_grid(self):
        # Expected values calculated beforehand using integer arithmetic on constant
        # volume cases; no use of engine or its helpers to construct expectations.
        start=perf_counter()
        rows=[
            # units, price, variable, fixed, monthly revenue, operating cash flow, break even
            (100,10,4,200,1000,400,34),(0,10,4,200,0,-200,34),
            (50,20,15,250,1000,0,50),(50,20,25,250,1000,-500,None),
            (50,20,20,0,1000,0,0),(1,50,10,39,50,1,1),
            (1,50,10,41,50,-1,2),(2,0,5,2,0,-12,None),
            (200,5,2,100,1000,500,34),(10,100,0,0,1000,1000,0),
            (7,13,2,40,91,37,4),(300,20,20,500,6000,-500,None),
        ]
        total=0
        for units,price,cost,fixed,revenue,profit,threshold in rows:
            for horizon in (12,24,36):
                for currency in ("INR","USD"):
                    with self.subTest(units=units,price=price,currency=currency,horizon=horizon):
                        r=client.post(ROOT+"financial-analysis",json=req(currency=currency,horizon=horizon,base=change(monthly_units=units,unit_price=str(price),unit_cost=str(cost),monthly_fixed_cost=str(fixed))))
                        self.assertEqual(r.status_code,200,r.text);v=r.json()["base"]
                        self.assertEqual(D(v["metrics"]["monthly_revenue"]),D(revenue))
                        self.assertEqual(D(v["metrics"]["operating_profit"]),D(profit))
                        self.assertEqual(v["break_even_units"],threshold)
                        self.assertEqual(D(v["projection"]["closing_cash"]),D(500+profit*horizon))
                        self.assertEqual(D(v["projection"]["total_revenue"]),D(revenue*horizon))
                        self.assertEqual(len(v["annual"]),horizon//12)
                        self.assertEqual(sum(D(y["revenue"]) for y in v["annual"]),D(revenue*horizon))
                        total+=1
        print("reference grid cases",total,"mean HTTP ms",round((perf_counter()-start)*1000/total,2))
    def test_unit_economics_and_models(self):
        rows=[
          (change(model="subscription",unit_price="100",unit_cost="40",monthly_churn_pct="5",acquisition_spend="300",new_customers=3),{"cac":"100","ltv":"1200","ltv_cac":"12","mrr":"10000","arr":"120000","acquisition_payback_months":"1.67"}),
          (change(model="marketplace",unit_price="100",take_rate_pct="10"),{"monthly_gmv":"10000","monthly_revenue":"1000","operating_profit":"400"}),
          (change(model="commission",unit_price="100",take_rate_pct="5"),{"monthly_gmv":"10000","monthly_revenue":"500","operating_profit":"-100"}),
          (change(model="service",cogs_per_unit="2",monthly_tax="50",monthly_interest="20",inventory="0",receivables="300",payables="100"),{"gross_profit":"800","net_profit":"330","working_capital":"200"}),
          (change(model="retail",cogs_per_unit="3",monthly_interest="0",monthly_tax="0"),{"gross_profit":"700","gross_margin_pct":"70","net_profit":"400"}),
          (change(model="subscription",monthly_churn_pct="0",acquisition_spend="0",new_customers=0),{"cac":None,"ltv":None,"ltv_cac":None}),
          (change(monthly_growth_pct="0"),{"operating_roi_pct":"860","additional_funding":"0","margin_of_safety_pct":"66"}),
          (change(initial_cash="0",startup_cost="500",monthly_units=0),{"additional_funding":"2900","constant_loss_runway_months":"0","cash_burn":"200"}),
        ]
        for a,expected in rows:
            with self.subTest(a=a):
                r=analyse(Assumptions(**a),12)
                for k,v in expected.items(): self.assertEqual(None if r["metrics"][k] is None else D(r["metrics"][k]),None if v is None else D(v),k)
        first=analyse(Assumptions(**BASE),12)
        self.assertEqual(first["startup_payback_month"],2)
        self.assertIsNone(first["metrics"]["net_profit"])
        self.assertIsNone(first["metrics"]["ltv"])
    def test_growth_scenarios_sensitivity(self):
        growth=analyse(Assumptions(**change(monthly_growth_pct="10")),12)
        self.assertEqual([m["units"] for m in growth["projection"]["months"][:3]],["100","110","121"])
        r=client.post(ROOT+"financial-analysis",json=req(scenarios=[{"name":"downside","assumptions":change(monthly_units=70)},{"name":"upside","assumptions":change(monthly_units=130)}],
            sensitivity=[{"name":"price cut","assumptions":change(unit_price="8")},{"name":"cost rise","assumptions":change(unit_cost="5")}])).json()
        self.assertEqual([D(x["projection"]["closing_cash"]) for x in r["scenarios"]],[D(3140),D(7460)])
        self.assertEqual([x["name"] for x in r["sensitivity"]],["price cut","cost rise"])
        self.assertEqual(D(r["sensitivity"][0]["closing_cash_delta"]),D(-2400))
        self.assertEqual(D(r["sensitivity"][1]["operating_profit_delta"]),D(-100))
        legacy=compare_scenarios(ScenarioInput(base=dict(monthly_units=100,unit_price="10",unit_cost="4",monthly_fixed_cost="200",initial_cash="1000"),horizon=36))
        self.assertEqual(len(legacy[1].projection.months),36)
        self.assertEqual(legacy[1].projection.total_revenue,D(36000))
    def test_market_references(self):
        for method,basis,tam,sam,som in [
          ("bottom_up",dict(buyers=10000,annual_spend="500"),"5000000","2000000","100000"),
          ("top_down",dict(annual_market_revenue="1000000"),"1000000","400000","20000"),
          ("bottom_up",dict(buyers=0,annual_spend="100"),"0","0","0"),
        ]:
            for currency in ("INR","USD","EUR","GBP"):
                p=dict(confirmed=True,currency=currency,estimates=[dict(name="test",method=method,geography="India",serviceable_pct="40",capture_pct="5",**basis)])
                r=client.post(ROOT+"market-analysis",json=p)
                self.assertEqual(r.status_code,200,r.text)
                t=r.json()["results"][0]["estimates"]
                self.assertEqual([D(t[k]) for k in ("tam","sam","som")],[D(tam),D(sam),D(som)])
                self.assertGreaterEqual(D(t["tam"]),D(t["sam"]));self.assertGreaterEqual(D(t["sam"]),D(t["som"]))
    def test_unsafe_payloads(self):
        invalid=[req(confirmed=False),req(currency="INR/USD"),req(horizon=13),req(base={k:v for k,v in BASE.items() if k!="startup_cost"}),
                 req(base=change(monthly_units=True)),req(base=change(monthly_units=1.5)),req(base=change(unit_price="-1")),req(base=change(unit_price="NaN")),
                 req(base=change(unit_price=True)),req(base=change(unit_price="0.001")),req(base=change(monthly_growth_pct="101")),
                 req(base=change(take_rate_pct="10")),req(base=change(model="marketplace")),req(base=change(monthly_churn_pct="5")),
                 req(base=change(cogs_per_unit="5")),req(base=change(unit_price="1000000000000")),req(base=change(period="year")),
                 req(base=change(currency="USD")),req(sensitivity=[{"name":"bad","assumptions":change(unit_price="9",unit_cost="5")}]),
                 req(scenarios=[{"name":"base","assumptions":BASE}]),req(scenarios=[{"name":"different","assumptions":change(model="service")}])]
        for p in invalid:
            with self.subTest(p=p): self.assertEqual(client.post(ROOT+"financial-analysis",json=p).status_code,422)
        b=dict(name="x",method="bottom_up",geography="India",buyers=4,annual_spend="10",serviceable_pct=50,capture_pct=50)
        for v in [b|{"capture_pct":101},b|{"serviceable_pct":-1},b|{"buyers":True},b|{"annual_spend":"NaN"},b|{"annual_market_revenue":"1"},b|{"period":"monthly"}]:
            self.assertEqual(client.post(ROOT+"market-analysis",json=dict(confirmed=True,currency="INR",estimates=[v])).status_code,422)
    def test_advanced_routing(self):
        for q in ["calculate net profit","gross margin batao","CAC kitna hai","LTV calculate karo","36-month financial projection","scenario analysis","ROI batao","working capital","bottom-up market sizing","sensitivity analysis","MRR calculate","churn kitna hai"]:
            response=client.post(ROOT+"route",json=dict(query=q,confirmed=True,use_ai=True)).json()[0]
            self.assertEqual(response["intent"],"financial_analysis");self.assertEqual(response["status"],"clarify");self.assertIsNone(response["result"])
        self.assertEqual(extract(clean("buyers 1 billion"),"market_size")[0]["buyers"],D(1000000000))
        self.assertEqual(extract(clean("cash ₹1 crore"),"financial")[0]["cash"],D(10000000))
    def test_population_grounding(self):
        from test_f04 import write_fixture,build
        with tempfile.TemporaryDirectory() as d:
            raw,country,db=write_fixture(d)
            build(raw,country,db,"2024-12-31",True)
            estimate=dict(method="population_assumption",name="eligible buyer estimate",geography="India",annual_spend="120",eligible_pct="10",population_year=2023,serviceable_pct=50,capture_pct=10)
            with patch.object(financial_analysis,"get_settings",return_value=Settings(market_snapshot_path=str(db))):
                r=client.post(ROOT+"market-analysis",json=dict(currency="INR",confirmed=True,estimates=[estimate]))
                self.assertEqual(r.status_code,200,r.text)
                row=r.json()["results"][0]
                self.assertEqual(row["evidence"]["value"],"10000")
                self.assertEqual(row["evidence"]["country_code"],"IND")
                self.assertEqual(row["estimates"],dict(tam="120000.00",sam="60000.00",som="6000.00"))
                for updates in [dict(geography="Indore"),dict(population_year=2022),dict(geography="World")]:
                    self.assertEqual(client.post(ROOT+"market-analysis",json=dict(currency="INR",confirmed=True,estimates=[estimate|updates])).status_code,422)
    def test_precision_extreme_and_risk(self):
        a=analyse(Assumptions(**change(monthly_units=3,unit_price="0.05",unit_cost="0.02",monthly_fixed_cost="0.07",startup_cost="0")),12)
        self.assertEqual(a["metrics"]["operating_profit"],"0.02")
        self.assertEqual(a["break_even_units"],3)
        extreme=analyse(Assumptions(**change(monthly_units=100000000,unit_price="999999999999.99",monthly_growth_pct="100")),36)
        self.assertEqual(extreme["projection"]["months"][-1]["units"],"3435973836800000000")
        self.assertIn("growth_assumption",[r["code"] for r in extreme["risks"]])
        loss=analyse(Assumptions(**change(unit_price="1",unit_cost="2",initial_cash="100",startup_cost="0")),12)
        self.assertEqual(loss["first_negative_cash_month"],1)
        self.assertIn("nonpositive_contribution",[r["code"] for r in loss["risks"]])
    def test_legacy_break_even_zero_fixed(self):
        self.assertEqual(compare_scenarios(ScenarioInput(base=dict(monthly_units=10,unit_price=4,unit_cost=4,monthly_fixed_cost=0,initial_cash=0)))[0].break_even_units,0)
if __name__=="__main__": unittest.main()
