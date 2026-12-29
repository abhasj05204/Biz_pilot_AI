"""Confirmed, deterministic finance and market estimates. No LLM dispatch."""
from decimal import Decimal as D, localcontext
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator, model_validator
from fastapi import APIRouter, HTTPException
from .finance import FinancialInputs, project, money, break_even_units
from .config import get_settings
from .market_data import market_answer

router = APIRouter()
Amount = Annotated[D, Field(ge=0, le=D("999999999999.99"), decimal_places=2, allow_inf_nan=False)]
Share = Annotated[D, Field(ge=0, le=100, decimal_places=4, allow_inf_nan=False)]
Count = Annotated[StrictInt, Field(ge=0, le=10**8)]
Horizon = Literal[12,24,36]
Currency = Literal["INR","USD","EUR","GBP"]
Model = Literal["product","retail","service","subscription","marketplace","commission"]

class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    @field_validator("*", mode="before")
    @classmethod
    def no_bool(cls, value, info):
        if isinstance(value, bool) and info.field_name != "confirmed":
            raise ValueError("Boolean is not a financial input")
        return value

class Assumptions(StrictInput):
    model: Model
    monthly_units: Count
    unit_price: Amount  # recognised sales price; marketplace/commission uses transaction value instead
    unit_cost: Amount   # all variable cost per sale, not necessarily COGS
    monthly_fixed_cost: Amount
    initial_cash: Amount
    startup_cost: Amount
    monthly_growth_pct: Annotated[D, Field(ge=-100, le=100, decimal_places=2, allow_inf_nan=False)]
    take_rate_pct: Share | None = None
    cogs_per_unit: Amount | None = None
    monthly_interest: Amount | None = None
    monthly_tax: Amount | None = None
    acquisition_spend: Amount | None = None
    new_customers: Count | None = None
    monthly_churn_pct: Share | None = None
    inventory: Amount | None = None
    receivables: Amount | None = None
    payables: Amount | None = None

    @model_validator(mode="after")
    def consistent(self):
        if (self.model in ("marketplace","commission")) != (self.take_rate_pct is not None):
            raise ValueError("Take rate required only for marketplace/commission")
        if self.model != "subscription" and self.monthly_churn_pct is not None:
            raise ValueError("Churn only applies to subscription model")
        if self.cogs_per_unit is not None and self.cogs_per_unit > self.unit_cost:
            raise ValueError("COGS cannot exceed all variable costs")
        return self

class Scenario(StrictInput):
    name: Annotated[str, Field(min_length=1,max_length=50)]
    assumptions: Assumptions

class AnalysisRequest(StrictInput):
    confirmed: StrictBool
    currency: Currency
    horizon: Horizon
    base: Assumptions
    scenarios: list[Scenario] = Field(default_factory=list,max_length=5)
    sensitivity: list[Scenario] = Field(default_factory=list,max_length=8)

    @model_validator(mode="after")
    def compare(self):
        names = [s.name.casefold().strip() for s in self.scenarios+self.sensitivity]
        if len(names)!=len(set(names)) or "base" in names or "" in names:
            raise ValueError("Use unique scenario names, excluding base")
        baseline = self.base.model_dump()
        for item in self.scenarios+self.sensitivity:
            if item.assumptions.model != self.base.model:
                raise ValueError("Use the same business model in the comparison")
        for item in self.sensitivity:
            if sum(v!=baseline[k] for k,v in item.assumptions.model_dump().items()) != 1:
                raise ValueError("Sensitivity changes exactly one assumption")
        return self

def decimal_text(x):
    return None if x is None else format(money(x),"f")

def ratio(a,b):
    return None if b == 0 else a/b

def market_values(tam, serviceable_pct, capture_pct):
    sam = tam * serviceable_pct / 100
    return dict(tam=tam, sam=sam, som=sam * capture_pct / 100)

def projection_inputs(a: Assumptions) -> FinancialInputs:
    price = a.unit_price if a.take_rate_pct is None else money(a.unit_price*a.take_rate_pct/100)
    return FinancialInputs(monthly_units=a.monthly_units,unit_price=price,unit_cost=a.unit_cost,
        monthly_fixed_cost=a.monthly_fixed_cost,initial_cash=a.initial_cash,startup_cost=a.startup_cost,
        monthly_growth=a.monthly_growth_pct/100)

def analyse(a, horizon):
    with localcontext() as ctx:
        ctx.prec=60
        units=D(a.monthly_units)
        legacy=projection_inputs(a)
        price=legacy.unit_price
        projection=project(legacy,horizon)
        margin=price-a.unit_cost
        revenue=units*price; variable=units*a.unit_cost; profit=revenue-variable-a.monthly_fixed_cost
        threshold=break_even_units(price,a.unit_cost,a.monthly_fixed_cost)
        gross=None if a.cogs_per_unit is None else revenue-units*a.cogs_per_unit
        net=None if a.monthly_interest is None or a.monthly_tax is None else profit-a.monthly_interest-a.monthly_tax
        cash0=projection.opening_cash_after_startup
        runway=max(D(0),cash0)/(-profit) if profit<0 else None
        if cash0<0: runway=D(0)
        first_shortfall=0 if cash0<0 else next((m.month for m in projection.months if m.closing_cash<0),None)
        first_operating=next((m.month for m in projection.months if m.operating_cash_flow>=0),None)
        funding=max(D(0),-min([cash0]+[m.closing_cash for m in projection.months]))
        first_payback=None
        if a.startup_cost>0:
            earned=D(0)
            for m in projection.months:
                earned+=m.operating_cash_flow
                if earned>=a.startup_cost:
                    first_payback=m.month;break
        cac=None if a.acquisition_spend is None or not a.new_customers else a.acquisition_spend/a.new_customers
        ltv=margin/(a.monthly_churn_pct/100) if a.model=="subscription" and a.monthly_churn_pct and margin>0 else None
        working=None if any(x is None for x in (a.inventory,a.receivables,a.payables)) else a.inventory+a.receivables-a.payables
        metrics=dict(monthly_revenue=revenue,annual_run_rate=revenue*12,monthly_variable_cost=variable,
            monthly_fixed_cost=a.monthly_fixed_cost,contribution_per_unit=margin,contribution_margin_pct=ratio(margin*100,price),
            gross_profit=gross,gross_margin_pct=None if gross is None else ratio(gross*100,revenue),
            operating_profit=profit,operating_margin_pct=ratio(profit*100,revenue),net_profit=net,
            net_margin_pct=None if net is None else ratio(net*100,revenue),
            break_even_revenue=None if threshold is None else D(threshold)*price,
            margin_of_safety_pct=None if threshold is None or not units else (units-threshold)*100/units,
            cash_burn=max(D(0),-profit),constant_loss_runway_months=runway,additional_funding=funding,
            working_capital=working,operating_roi_pct=None if not a.startup_cost else (projection.total_operating_cash_flow-a.startup_cost)*100/a.startup_cost,
            cac=cac,ltv=ltv,ltv_cac=None if ltv is None or not cac else ltv/cac,
            acquisition_payback_months=None if cac is None or margin<=0 or a.model!="subscription" else cac/margin,
            mrr=revenue if a.model=="subscription" else None,arr=revenue*12 if a.model=="subscription" else None,
            monthly_churn_pct=a.monthly_churn_pct,monthly_gmv=units*a.unit_price if a.take_rate_pct is not None else None)
        risks=[]
        def risk(code, message, mitigation):
            risks.append(dict(code=code,message=message,mitigation=mitigation))
        if margin<=0: risk("nonpositive_contribution","Each sale has zero or negative contribution.","Review recognised price and variable cost before increasing volume.")
        if threshold is None: risk("unreachable_break_even","Fixed costs cannot be recovered at the supplied margin.","Reduce costs or raise contribution.")
        if profit<0: risk("operating_loss","Starting monthly operating cash flow is negative.","Validate demand, pricing and recurring expenses.")
        if runway is not None and runway<3: risk("short_runway","Starting constant-loss runway is under three months (heuristic).","Test spending reductions and funding timing.")
        if funding>0: risk("funding_shortfall","Projected cash becomes negative.","Review financing or reduce upfront/ongoing outlays.")
        if a.monthly_growth_pct>20: risk("growth_assumption","Monthly growth exceeds 20% (heuristic).","Stress-test lower demand.")
        if ltv is not None and cac and ltv/cac<3: risk("unit_economics","Estimated contribution LTV:CAC below 3 (heuristic).","Test acquisition cost and retention.")
        if cac is not None and margin<=0: risk("acquisition_margin","Customer acquisition cannot be recovered from nonpositive contribution.","Reassess unit economics.")
        years=[]
        for start in range(0,horizon,12):
            rows=projection.months[start:start+12]
            years.append(dict(year=start//12+1,revenue=decimal_text(sum(m.revenue for m in rows)),
                operating_cash_flow=decimal_text(sum(m.operating_cash_flow for m in rows)),closing_cash=decimal_text(rows[-1].closing_cash)))
        projection_json=projection.model_dump(mode="json")
        for row in projection_json["months"]:
            row["units"]=str(row["units"])  # no JS integer precision loss
        return dict(assumptions=a.model_dump(mode="json"),metrics={k:decimal_text(v) for k,v in metrics.items()},
            break_even_units=threshold,first_nonnegative_operating_month=first_operating,first_negative_cash_month=first_shortfall,
            startup_payback_month=first_payback,projection=projection_json,annual=years,risks=risks)

@router.post("/financial-analysis")
def financial_analysis(payload: AnalysisRequest):
    if not payload.confirmed: raise HTTPException(422,"Confirm all assumptions before calculation.")
    try:
        base=analyse(payload.base,payload.horizon)
        scenarios=[dict(name=s.name,**analyse(s.assumptions,payload.horizon)) for s in payload.scenarios]
        sensitivity=[]
        for s in payload.sensitivity:
            result=analyse(s.assumptions,payload.horizon)
            delta=D(result["projection"]["closing_cash"])-D(base["projection"]["closing_cash"])
            changed=next(k for k,v in s.assumptions.model_dump().items() if v!=payload.base.model_dump()[k])
            bm=base["metrics"]; rm=result["metrics"]
            runway_delta=None if bm["constant_loss_runway_months"] is None or rm["constant_loss_runway_months"] is None else D(rm["constant_loss_runway_months"])-D(bm["constant_loss_runway_months"])
            sensitivity.append(dict(name=s.name,field=changed,closing_cash_delta=decimal_text(delta),operating_profit_delta=decimal_text(D(rm["operating_profit"])-D(bm["operating_profit"])),runway_delta=decimal_text(runway_delta),assumptions=result["assumptions"]))
        sensitivity.sort(key=lambda s:abs(D(s["closing_cash_delta"])),reverse=True)
        baseline_profit=D(base["metrics"]["operating_profit"])
        for case in sensitivity:
            delta=D(case["operating_profit_delta"])
            if (baseline_profit>0 and baseline_profit+delta<=0) or (baseline_profit!=0 and abs(delta)>=abs(baseline_profit)/2):
                base["risks"].append(dict(code="sensitivity_"+case["field"],message="A supplied sensitivity case changes starting profit by at least 50% or crosses zero (heuristic).",mitigation="Validate the changed assumption and test conservative alternatives."))
                break
        return dict(currency=payload.currency,horizon=payload.horizon,legacy_inputs=projection_inputs(payload.base).model_dump(mode="json"),base=base,scenarios=scenarios,sensitivity=sensitivity,
            limitations=["Hypothetical constant-price operating cash model; financing, collection timing, taxes and working capital excluded from projection.",
                "Net profit is a separate starting-month estimate only when tax and interest are supplied.",
                "Subscription demand is explicitly net growth; churn is used only for the simplified contribution LTV, not subtracted twice.",
                "Cash-based ROI covers the chosen horizon relative to startup cost; not an investment guarantee."])
    except (ValueError,ArithmeticError) as e:
        raise HTTPException(422,"Invalid projection assumptions or numerical bounds.") from e

class MarketEstimate(StrictInput):
    name: Annotated[str,Field(min_length=1,max_length=80)]
    method: Literal["bottom_up","top_down","population_assumption"]
    geography: Annotated[str,Field(min_length=1,max_length=100)]
    annual_market_revenue: Amount | None = None
    buyers: Annotated[StrictInt, Field(ge=0,le=10**10)] | None = None
    annual_spend: Amount | None = None
    eligible_pct: Share | None = None
    population_year: Annotated[StrictInt,Field(ge=1960,le=2099)] | None = None
    serviceable_pct: Share
    capture_pct: Share
    @model_validator(mode="after")
    def consistent(self):
        fields={"annual_market_revenue","buyers","annual_spend","eligible_pct","population_year"}
        expected={"bottom_up":{"buyers","annual_spend"},"top_down":{"annual_market_revenue"},
            "population_assumption":{"annual_spend","eligible_pct","population_year"}}[self.method]
        if {k for k in fields if getattr(self,k) is not None}!=expected:
            raise ValueError("Supply exactly the assumptions for the selected sizing method")
        return self

class MarketRequest(StrictInput):
    confirmed: StrictBool
    currency: Currency
    estimates: list[MarketEstimate]=Field(min_length=1,max_length=4)

@router.post("/market-analysis")
def market_analysis(payload:MarketRequest):
    if not payload.confirmed: raise HTTPException(422,"Confirm the sizing assumptions.")
    results=[]
    with localcontext() as ctx:
        ctx.prec=60
        for item in payload.estimates:
            evidence=None; estimated_buyers=None
            if item.method=="top_down": tam=item.annual_market_revenue
            elif item.method=="bottom_up":
                estimated_buyers=D(item.buyers);tam=estimated_buyers*item.annual_spend
            else:
                facts,_=market_answer(get_settings().market_snapshot_path,f"population of {item.geography} in {item.population_year}")
                if len(facts)!=1: raise HTTPException(422,"Exact historical national population unavailable; provide validated buyer assumptions instead.")
                evidence=facts[0]
                estimated_buyers=D(evidence["value"])*item.eligible_pct/100
                tam=estimated_buyers*item.annual_spend
            values=market_values(tam,item.serviceable_pct,item.capture_pct)
            results.append(dict(name=item.name,method=item.method,geography=item.geography,assumptions=item.model_dump(mode="json"),
                estimates={k:decimal_text(v) for k,v in values.items()},estimated_buyers=decimal_text(estimated_buyers),evidence=evidence))
    return dict(currency=payload.currency,period="annual",results=results,limitations=[
        "Market sizes are estimates, not verified industry revenue. Serviceability and capture are supplied assumptions.",
        "Historical country population is only a denominator; eligibility, spend and capture must be validated independently."])
