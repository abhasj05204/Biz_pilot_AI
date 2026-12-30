"""Separately authored challenge set, frozen after F10 repairs but before evaluation.
Not used for the F10 400-case acceptance score or repairs."""
import hashlib
import json
from pathlib import Path
from collections import Counter
from decimal import Decimal as D

from build_f10_cases import money, operating, sizing

cases=[]
def add(category,kind,**data):
    cases.append(dict(id=f"CH-{len(cases)+1:02}",category=category,kind=kind,**data))
def p(title,industry,buyer,geo,delivery,repeat,inventory,b2b,channel):
    return dict(title=title,currency="INR",request=dict(idea=title,geography=geo,constraints="Single owner pilot"),
        profile=dict(stage="early",buyer=buyer,industry=industry,channel=channel,capacity="Four paid trials",pilot_budget="600",budget_currency="INR"),
        strategy=dict(delivery=delivery,recurring_need=repeat,has_inventory=inventory,serves_businesses=b2b,low_capital=True))

# Four different sector niches not used in the original strategy/model benchmark.
for project,expected in [
 (p("Wedding photography sessions","photography service","couples planning ceremonies","Udaipur, India","hybrid",False,False,False,"B2C"),"Service fee"),
 (p("Hand-painted stoneware shop","ceramic retail","independent home decor buyers","Pune, India","physical",False,True,False,"D2C"),"Direct sales"),
 (p("Cloud expense notification utility","software subscription","operations managers","Dublin, Ireland","digital",True,False,True,"B2B"),"Subscription"),
 (p("Business recycling pickup audits","waste logistics","small retail managers","Chandigarh, India","hybrid",True,False,True,"B2B"),"Service fee"),
]:
    add("business_models","model",project=project,question="Which monetization experiment fits these constraints?",expected=expected)

for q,u,price,vc,fc,cash in [
 ("Monthly profit: monthly units 225; price ₹400; unit cost ₹155; fixed cost ₹1.2 lakh",225,400,155,120000,None),
 ("Profit; units 4800 per year; price Rs 8.25; variable cost 5.75; fixed costs 6,000 per year",400,"8.25","5.75",500,None),
 ("Profit for units 24; price 315; unit cost 315; overhead 750",24,315,315,750,None),
 ("Runway; units 2; price INR 9; variable cost INR 18; fixed costs INR 200; available cash INR 93",2,9,18,200,93),
 ("Monthly revenue; units 140; price 17.01; unit cost 6.73; overhead 0",140,"17.01","6.73",0,None),
 ("Profit; units 1; price 200; unit cost 100; fixed cost 16000; cash 27000",1,200,100,16000,27000),
]:
    add("financial_intelligence","quick_finance",question=q,expected=operating(u,price,vc,fc,cash))

for q,field,intent in [
 ("Profit; units 185; price 1.2 crore; unit cost 1.4 crore", "fixed_cost","financial"),
 ("Profit; units 20% ; price 20; unit cost 10; fixed cost 25", "units","financial"),
 ("Market size; buyers 120; monthly spend 300; reach 55%; capture 80% or 40%", "capture_pct","market_size"),
 ("Profit; units 20; selling price 40 /month; variable cost 8; fixed costs 100", "price","financial"),
]:
    add("critical_safeguards","invalid",question=q,expected=dict(intent=intent,field=field))

observations=[
 dict(country="Chile",cc="CHL",region="Latin America",metric="gdp",code="NY.GDP.MKTP.CD",unit="USD",year=2021,value="119.5"),
 dict(country="Chile",cc="CHL",region="Latin America",metric="inflation",code="FP.CPI.TOTL.ZG",unit="%",year=2021,value="-0.25"),
 dict(country="Switzerland",cc="CHE",region="Europe",metric="inflation",code="FP.CPI.TOTL.ZG",unit="%",year=2021,value="1.25"),
]
for q,ids in [("GDP of Chile in 2021",[0]),("Compare inflation of Switzerland vs Chile in 2021",[2,1])]:
    add("market_research","fact",question=q,expected=[{k:observations[i][k] for k in ("cc","code","year","value","unit")} for i in ids])
for q in [
 "GDP of Chile in 2021 per household", "Give verified market statistics for independent cinemas in Rewa",
 "Latest population of Chile", "Show last quarter's sales of music shops in Jaipur",
]:
    add("market_research","abstain",question=q,expected="needs_verified_evidence")

for q,l,intent in [
 ("How should an independent design firm win new customers?","en","gtm"),
 ("Mere pet care club ka subscription model kaise rakhun?","hi-Latn","strategy"),
 ("Business ko kaise aage badhaun?","hi-Latn","growth"),
 ("What are the risks of vendor dependence?","en","risk"),
 ("Meri kirana dukaan ka keemat kaise test karu?","hi-Latn","strategy"),
 ("Need a SWOT review for a small ceramics studio","en","risk"),
 ("What is the current market demand for compact rainwater tanks?","en","market_research"),
 ("Mere repair shop ko launch karne ke liye pehle customers chahiye","hi-Latn","gtm"),
]:
    add("english_hinglish","language",question=q,language=l,expected=intent)

for q,follow,u,p0,v,f,p1 in [
 ("Calculate profit; units 96; price 38; unit cost 15; overhead 600","Actually price 42",96,38,15,600,42),
 ("Calculate profit; annual sales volume 360; price 20; unit cost 3; annual fixed costs 300","Change price to 24",30,20,3,25,24),
]:
    add("multi_turn","revision",question=q,follow=follow,expected=dict(before=operating(u,p0,v,f),after=operating(u,p1,v,f)))
for q,follow,b,s,r,c0,c1 in [
 ("Market size; buyers 375; monthly spend 125; reach 56%; capture 3%","Now capture 9%",375,1500,56,3,9),
 ("TAM; buyers 2700; annual spend ₹120; reachable share 65%; expected capture rate 4%","Update capture to 8%",2700,120,65,4,8),
]:
    add("multi_turn","market_revision",question=q,follow=follow,expected=dict(before=sizing(b,s,r,c0),after=sizing(b,s,r,c1)))

assert len(cases)==32
fixture=dict(description="Post-repair challenge, frozen before first evaluation; not part of 400-case retest.",categories=dict(Counter(c["category"] for c in cases)),synthetic_market_observations=observations,cases=cases)
path=Path(__file__).with_name("f10_challenge.json")
raw=(json.dumps(fixture,indent=2,ensure_ascii=False)+"\n").encode()
sha=hashlib.sha256(raw).hexdigest()
checksum=path.with_suffix(".sha256")
if checksum.exists() and checksum.read_text().split()[0]!=sha:raise SystemExit("Do not update frozen challenge")
path.write_bytes(raw)
if not checksum.exists():checksum.write_text(f"{sha}  {path.name}\n")
print(len(cases),sha)
