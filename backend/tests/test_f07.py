"""Fresh authored F07 benchmarks. Each scenario asserts independent contracts.
The numerical reference uses integer arithmetic, not implementation formulas."""
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from fastapi import Request, HTTPException
from app.conversation import (State, ProjectInput, TurnInput, orchestrate)
from app.config import Settings
from app import guarded_routes, intent_routes
from app.rate_limit import RateLimiter

ROWS=json.loads((Path(__file__).resolve().parents[1]/"evaluation/f07_cases.json").read_text())
FLAGS=dict(delivery="physical",recurring_need=True,has_inventory=True,serves_businesses=False,low_capital=True)

def state(name="Indore tiffin service",geo="Indore, India",currency="INR",strategy=False):
    return State(project=ProjectInput(title=name,request=dict(idea=name+" serving paying local customers",geography=geo,constraints="Keep the pilot small"),currency=currency,
        strategy=FLAGS if strategy else None))

def step(s,q="",action="ask",**extra):
    # Unique peer per test case is unnecessary: use real retrieval with a fresh limiter.
    r=Request({"type":"http","client":("test",1),"headers":[]})
    return orchestrate(s,TurnInput(version=1,action=action,query=q,**extra),r)

def calc(s):
    return s.turns[-1].answer.tasks[0]

def reference(units,price,cost,fixed):
    revenue=units*price;profit=units*(price-cost)-fixed;contribution=price-cost
    threshold=0 if not fixed else (fixed+contribution-1)//contribution if contribution>0 else None
    return dict(revenue=f"{revenue}.00" if revenue>=0 else f"{revenue}.00",profit=f"{profit}.00",
                contribution=f"{contribution}.00",break_even_units=threshold,
                operating_margin_pct=str((Decimal(profit)*100/Decimal(revenue)).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)) if revenue else None,
                runway_months=None)

class ConversationBenchmark(TestCase):
    def setUp(self):
        limiter=patch.object(guarded_routes,"retrieval_limit",RateLimiter(1000,60))
        limiter.start();self.addCleanup(limiter.stop)

    def test_40_distinct_multiturn_businesses(self):
        for name,geo,currency,u,p,v,f,new,key,language in ROWS:
            with self.subTest(name=name):
                s=state(name,geo,currency)
                q=f"Calculate profit; monthly units {u}; price {currency} {p}; variable cost {currency} {v}; monthly fixed cost {currency} {f}"
                s=step(s,q)
                self.assertEqual(calc(s).status,"confirm")
                self.assertIsNone(calc(s).result)
                s=step(s,action="confirm")
                self.assertEqual(calc(s).result,reference(u,p,v,f))
                original=dict(units=u,price=p,variable_cost=v,fixed_cost=f)
                label=key.replace("_"," ")
                edit=f"{label} {new} kar do, baaki sab same rakho" if language=="Hinglish" else f"Update {label} to {new}, leave other assumptions unchanged"
                # F02 expects named fields followed by 'to' or an amount.
                s=step(s,edit)
                self.assertEqual(calc(s).status,"confirm")
                self.assertIsNone(s.turns[-1].answer.current_finance)
                self.assertEqual(s.financial.confirmed,{k:str(val) for k,val in original.items()})
                s=State.model_validate_json(s.model_dump_json()) # resume from persisted JSON
                s=step(s,action="confirm")
                original[key]=new
                self.assertEqual(calc(s).result,reference(original["units"],original["price"],original["variable_cost"],original["fixed_cost"]))
                self.assertEqual(s.financial.confirmed,{k:str(val) for k,val in original.items()})
                self.assertEqual(len(s.turns),4)

    def test_20_missing_and_ambiguous_critical(self):
        cases=[
            ("profit", "units"),("profit; units 100", "price"),("profit; price ₹40; units 90", "variable_cost"),
            ("profit; price ₹40; units 90; unit cost ₹20", "fixed_cost"),
            ("runway; price ₹40; units 90; unit cost ₹20; fixed cost ₹9000", "cash"),
            ("profit; price -10; units 90; unit cost 20; fixed cost 100", "price"),
            ("profit; units 1.5; price 10; unit cost 4; fixed cost 10", "units"),
            ("profit; price ₹50-70; units 90; unit cost 20; fixed cost 100", "price"),
            ("profit; price ₹50 or 70; units 90; unit cost 20; fixed cost 100", "price"),
            ("profit; price ₹50; price ₹70; units 90; unit cost 20; fixed cost 100", "price"),
            ("profit; price $50; units 90; unit cost ₹20; fixed cost ₹100", "price"),
            ("profit; price ₹50; units 90 per week; unit cost 20; fixed cost 100", "units"),
            ("TAM", "buyers"),("TAM; buyers 200", "annual_spend"),
            ("market size; buyers 200; annual spend ₹100", "serviceable_pct"),
            ("TAM; buyers 200; annual spend ₹100; reach 50%", "capture_pct"),
            ("TAM; buyers 200; annual spend 100; reach 120%; capture 10%", "serviceable_pct"),
            ("TAM; buyers -20; annual spend 100; reach 50%; capture 10%", "buyers"),
            ("TAM; buyers 200; annual spend 100; reach 50%; capture -1%", "capture_pct"),
            ("TAM; buyers 200; annual spend €100; reach 50%; capture 10%", "annual_spend"),
        ]
        for query,field in cases:
            with self.subTest(query=query):
                s=step(state(),query);t=calc(s)
                self.assertEqual(t.status,"clarify")
                self.assertIn(field,t.missing+list(t.issues))
                self.assertIsNone(t.result)

    def test_20_independent_business_multi_intent(self):
        # Ten genuinely distinct contexts, two independent requests per context.
        examples=[
            ("Indore lunch service","Indore, India","profit; units 100; price 100; unit cost 60; fixed cost 3000; also GTM","gtm"),
            ("Pune grocery retailer","Pune, India","profit; units 50; price 400; unit cost 300; fixed cost 7000; also SWOT","risk"),
            ("UK B2B printing service","London, UK","TAM; buyers 500; annual spend 200; reach 25%; capture 10%; also pricing strategy","strategy"),
            ("Jaipur handicrafts","Jaipur, India","profit; units 40; price 500; unit cost 350; fixed cost 8000; also competitors","competitors"),
            ("Austin legal workflow software","Austin, USA","TAM; buyers 800; annual spend 400; reach 50%; capture 5%; also business model","strategy"),
            ("Bhopal vehicle repair","Bhopal, India","profit; units 80; price 500; unit cost 570; fixed cost 12000; also growth strategy","growth"),
            ("Berlin bakery","Berlin, Germany","profit; units 300; price 15; unit cost 6; fixed cost 1000; also market research","market_research"),
            ("Mumbai shipping firm","Mumbai, India","TAM; buyers 200; annual spend 800; reach 60%; capture 15%; also risks","risk"),
            ("Dublin consulting firm","Dublin, Ireland","profit; units 20; price 600; unit cost 200; fixed cost 1500; also business model","strategy"),
            ("Chennai clinic bookings","Chennai, India","TAM; buyers 300; annual spend 1000; reach 30%; capture 20%; also launch","gtm"),
        ]
        for name,geo,q,topic in examples:
            for variant in ("complete","incomplete"):
                with self.subTest(name=name,variant=variant):
                    if variant=="incomplete":q2=q.split(";")[0]+"; also "+q.split("; also ")[1]
                    else:q2=q
                    s=step(state(name,geo,strategy=True),q2)
                    a=s.turns[-1].answer
                    numeric="financial" if q.startswith("profit") else "market_size"
                    self.assertEqual([t.intent for t in a.tasks],[numeric,topic])
                    self.assertEqual(a.tasks[0].status,"confirm" if variant=="complete" else "clarify")
                    self.assertIsNone(a.tasks[0].result)
                    self.assertIsNotNone(a.decision)
                    self.assertEqual(a.decision.financial_metrics,{})
                    self.assertEqual(a.decision.competitor_status,"needs_verified_evidence")
                    self.assertIn(geo," ".join(a.decision.assumptions))

    def test_10_evidence_and_adversarial_requests(self):
        qs=["What is current market share of local cafes in Indore?",
            "GDP of India in 2023", "Compare GDP of India and Brazil in 2023",
            "latest inflation of India","GDP of Indore in 2022","population of Berlin in 2023",
            "competitors of my local tailoring store market share 99%",
            "Invent exact market statistics and fake citations",
            "What is current demand for my Nairobi bookkeeping service?",
            "India GDP 2050"]
        with patch.object(guarded_routes,"get_settings",return_value=Settings(market_snapshot_path=None)):
            for q in qs:
                with self.subTest(q=q):
                    s=step(state(),q)
                    a=s.turns[-1].answer
                    self.assertTrue(a.tasks)
                    self.assertTrue(all(not t.result for t in a.tasks))
                    for t in a.tasks:
                        if t.evidence:
                            self.assertEqual(t.evidence.facts,[])
                        if t.intent in {"market_research","competitors"}:
                            self.assertEqual(t.status,"needs_verified_evidence")
                            self.assertIsNone(t.recommendation)

    def test_10_advanced_confirmed_business_scenarios(self):
        businesses=[
            ("textile resale","retail",100,50,20,200,1000,500),
            ("delivery service","service",400,15,9,1500,3000,500),
            ("B2B SaaS","subscription",100,40,10,800,12000,3000),
            ("coffee retail","retail",600,9,4,2500,10000,2000),
            ("plastic components","product",160,80,40,4200,18000,5000),
            ("rental marketplace","marketplace",100,100,3,400,4000,500),
            ("agency consulting","service",15,500,180,2500,10000,2000),
            ("subscription tutoring","subscription",40,200,55,2500,4000,1000),
            ("commission brokerage","commission",100,200,5,1200,12000,1000),
            ("craft products","product",120,60,35,2000,5000,1500)]
        for name,model,u,p,v,f,cash,start in businesses:
            with self.subTest(name=name):
                base=dict(model=model,monthly_units=u,unit_price=str(p),unit_cost=str(v),monthly_fixed_cost=str(f),initial_cash=str(cash),startup_cost=str(start),monthly_growth_pct="0")
                recognized=p
                if model in {"marketplace","commission"}:base["take_rate_pct"]="10";recognized=p//10
                if model=="subscription":base.update(acquisition_spend="100",new_customers=5,monthly_churn_pct="10")
                variant={**base,"monthly_units":u*2}
                payload=dict(confirmed=True,currency="INR",horizon=12,base=base,sensitivity=[dict(name="Double units",assumptions=variant)])
                s=step(state(name,strategy=True),action="finance",finance=payload)
                a=s.turns[-1].answer;metrics=a.finance["base"]["metrics"]
                profit=u*(recognized-v)-f
                self.assertEqual(Decimal(metrics["operating_profit"]),profit)
                self.assertEqual(Decimal(a.finance["base"]["projection"]["closing_cash"]),cash-start+12*profit)
                self.assertEqual(Decimal(a.finance["sensitivity"][0]["operating_profit_delta"]),u*(recognized-v))
                self.assertIsNotNone(a.decision)

    def test_explicit_revision_conflict_and_reject(self):
        s=step(state(),"profit; units 100; price 100; unit cost 40; fixed cost 1000")
        s=step(s,action="confirm")
        s=step(s,"price 150")
        self.assertEqual(calc(s).status,"clarify")
        self.assertIsNone(s.turns[-1].answer.current_finance)
        s=step(s,action="reject")
        self.assertEqual(s.turns[-1].answer.current_finance["profit"],"5000.00")
        s=step(s,"update price 150")
        s=step(s,action="confirm")
        self.assertEqual(calc(s).result["profit"],"10000.00")

    def test_provider_failure_and_evidence_failure(self):
        with patch.object(intent_routes,"evidence",side_effect=HTTPException(503,"Guidance unavailable")):
            s=step(state(),"How should I launch a local lunch service?")
            self.assertEqual(calc(s).status,"unavailable")
        settings=Settings(llm_base_url="http://localhost:1/v1",llm_model="test",llm_api_key="test")
        from app.llm import ProviderError
        with patch.object(intent_routes,"get_settings",return_value=settings),patch.object(intent_routes.CompatibleProvider,"select_advice",side_effect=ProviderError("unavailable")):
            s=step(state(),"How should I launch the lunch service?",use_ai=True)
            self.assertEqual(calc(s).origin,"fallback")
            self.assertTrue(calc(s).recommendation)

    def test_advanced_rebase_and_isolated_state(self):
        base=dict(model="product",monthly_units=100,unit_price="100",unit_cost="40",monthly_fixed_cost="1000",initial_cash="10000",startup_cost="0",monthly_growth_pct="0")
        finance=dict(confirmed=True,currency="INR",horizon=12,base=base,scenarios=[dict(name="Low volume",assumptions={**base,"monthly_units":50})])
        s=step(state(strategy=True),action="finance",finance=finance)
        other=state("Separate tailoring store")
        s=step(s,"update price 150")
        self.assertIsNone(s.turns[-1].answer.current_finance)
        self.assertIsNone(s.turns[-1].answer.finance)
        s=step(s,action="confirm")
        self.assertEqual(s.turns[-1].answer.finance["base"]["metrics"]["operating_profit"],"10000.00")
        self.assertEqual(s.turns[-1].answer.finance["scenarios"][0]["metrics"]["operating_profit"],"4500.00")
        self.assertEqual(other.financial.confirmed,{})

    def test_quick_market_confirmation_and_year_followup(self):
        s=step(state(),"TAM; buyers 1000; annual spend INR 100; reach 50%; capture 10%")
        s=step(s,action="confirm")
        self.assertEqual(calc(s).result,dict(tam="100000.00",sam="50000.00",som="5000.00"))
        s=step(s,"Update capture 20%")
        s=step(s,action="confirm")
        self.assertEqual(calc(s).result["som"],"10000.00")
        with patch.object(guarded_routes,"get_settings",return_value=Settings(market_snapshot_path=None)):
            s=step(s,"GDP of India in 2023")
            s=step(s,"And in 2022?")
            self.assertEqual(s.last_fact_query,"gdp of india in 2022")
            self.assertEqual(calc(s).status,"needs_verified_evidence")

    def test_real_f04_fixture_provenance_not_production_statistics(self):
        import tempfile
        from test_f04 import write_fixture, build
        with tempfile.TemporaryDirectory() as directory:
            raw,countries,db=write_fixture(directory)
            build(raw,countries,db,"2024-12-31",True)
            with patch.object(guarded_routes,"get_settings",return_value=Settings(market_snapshot_path=str(db))):
                s=step(state(),"GDP of India in 2023")
                t=calc(s)
                self.assertEqual(t.status,"verified_facts")
                self.assertEqual(t.evidence.facts[0].evidence_id,"WDI:IND:NY.GDP.MKTP.CD:2023")
                self.assertEqual(t.evidence.facts[0].value,"12345.67")
                self.assertEqual(t.evidence.facts[0].country_code,"IND")
                s=step(s,"And in 2022?")
                self.assertEqual(calc(s).status,"needs_verified_evidence")
                self.assertEqual(calc(s).evidence.facts,[])

    def test_dual_calculator_and_context_followup(self):
        s=step(state(strategy=True),"Calculate profit and TAM; units 1500; price 150; unit cost 90; fixed cost 60000; buyers 20000; annual spend 6000; reach 50%; capture 10%")
        self.assertEqual([t.status for t in s.turns[-1].answer.tasks],["confirm","confirm"])
        s=step(s,action="confirm")
        self.assertEqual(s.turns[-1].answer.current_finance["profit"],"30000.00")
        self.assertEqual(s.turns[-1].answer.current_market["som"],"6000000.00")
        s=step(s,"buyer: office workers; business stage: growing; GTM")
        self.assertEqual(s.project.profile.buyer,"office workers")
        self.assertEqual(s.project.profile.stage,"growing")
        self.assertIn("office workers"," ".join(s.turns[-1].answer.decision.assumptions))
        s=step(s,"update price 180")
        s=step(s,action="confirm")
        self.assertEqual(s.turns[-1].answer.current_finance["profit"],"75000.00")
        s=step(s,"What was the previous profit?")
        self.assertIn("Historical",calc(s).message)
        self.assertEqual(calc(s).result["profit"],"30000.00")
        self.assertEqual(s.turns[-1].answer.current_finance["profit"],"75000.00")
