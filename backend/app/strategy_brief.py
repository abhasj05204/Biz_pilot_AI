"""F06 decision support from explicit context, trusted tool outputs and methodology."""
import re
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator, field_validator

from .advisory import render
from .config import get_settings
from .financial_analysis import AnalysisRequest, MarketRequest, financial_analysis, market_analysis
from .grounded_analysis import EvidenceItem
from .intelligence import AnalysisInput
from .intelligence_guard import scoped_retrieval
from .intent_routing import classify
from .rag_service import load_index
from .strategy import StrategyInput, recommend
from .strategy_playbooks import playbook

router = APIRouter(prefix="/api/v1/guarded", tags=["strategy"])
Short = Annotated[str, Field(max_length=200)]
Stage = Literal["unspecified", "idea", "early", "growing", "established"]


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    stage: Stage = "unspecified"
    buyer: Short = ""
    industry: Short = ""
    capacity: Short = ""
    use_plan_financials: StrictBool = False
    pilot_budget: Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)] | None = None
    budget_currency: Literal["INR","USD","EUR","GBP"] | None = None
    channel: Literal["unspecified", "B2B", "B2C", "D2C", "B2B2C"] = "unspecified"
    question: str = Field(default="", max_length=1500)

    @field_validator("pilot_budget", mode="before")
    @classmethod
    def numeric_budget(cls, value):
        if isinstance(value, bool):
            raise ValueError("Budget must be monetary.")
        return value

    @model_validator(mode="after")
    def budget_units(self):
        if (self.pilot_budget is None) != (self.budget_currency is None):
            raise ValueError("Specify both pilot budget and currency.")
        return self


class StrategyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request: AnalysisInput
    profile: Profile = Field(default_factory=Profile)
    strategy: StrategyInput
    finance: AnalysisRequest | None = None
    market: MarketRequest | None = None


class Entry(BaseModel):
    topic: str
    action: str
    decision: str
    likelihood: str | None = None
    impact: str | None = None
    indicator: str | None = None
    contingency: str | None = None
    priority: str | None = None
    dependency: str | None = None
    kpi: str | None = None


class Section(BaseModel):
    title: str
    rows: list[Entry]


class DecisionBrief(BaseModel):
    decision: Literal["stabilize", "validate", "controlled_pilot"]
    questions: list[str]
    assumptions: list[str]
    financial_metrics: dict[str, str | int | None]
    currency: str | None
    competitor_status: Literal["needs_verified_evidence"] = "needs_verified_evidence"
    evidence_status: str
    guidance: list[EvidenceItem]
    sections: list[Section]


def section(title, rows):
    return Section(title=title, rows=[Entry(topic=t, action=a, decision=d) for t, a, d in rows])


def guidance(idea):
    settings = get_settings()
    manifest = settings.rag_manifest or str(Path(__file__).resolve().parents[2] / "rag/knowledge/manifest.json")
    try:
        index = load_index(manifest, settings.rag_retrieval_mode, settings.rag_embedding_model_path, settings.rag_index_path)
        decision = scoped_retrieval(index, "customer validation pricing acquisition " + idea[:1000], intent="general_guidance")
        return decision.status, list(decision.evidence)
    except (OSError, ValueError, TypeError, KeyError, ImportError, RuntimeError):
        return "unavailable", []


TRADEOFF = {
    "Direct sales": "Own the customer relationship. Test fulfilment and returns before carrying stock.",
    "Wholesale": "Concentrate deliveries. Validate buyer credit terms and minimum order sizes.",
    "Subscription": "Test a renewal before promising recurring revenue. Check cancellations and support load.",
    "Service fee": "Deliver a paid fixed-scope trial. Record billable time and rework.",
    "Licensing": "Confirm rights, buyer approval and implementation effort before offering a licence.",
    "Freemium": "Measure paid upgrades against the cost of serving free users before widening access.",
    "Marketplace commission": "Match both sides manually. Verify liquidity, disputes and fee acceptance.",
    "Usage-based": "Meter one observable unit. Ask buyers to compare predictability against a fixed fee.",
    "Advertising": "Get a sponsor commitment and measure returning audience before selling reach.",
    "Hybrid": "Sell the base offer and optional add-on separately. Keep the bundle only if incremental contribution improves.",
}

def model_options(flags, idea):
    names = [c.model for c in recommend(flags)]
    explicit = [
        (r"marketplace|two-sided|commission", "Marketplace commission"),
        (r"subscription|saas|membership", "Subscription"),
        (r"licen[sc]", "Licensing"), (r"usage.based|metered|per.api", "Usage-based"),
        (r"sponsor|advertis|publisher|newsletter", "Advertising"), (r"freemium", "Freemium"),
        (r"bundle|hybrid monetization", "Hybrid"), (r"wholesale", "Wholesale"),
        (r"\b(?:agenc(?:y|ies)|consulting|freelanc(?:e|er)|services?|audits?|maintenance|repair|courier|logistics)\b", "Service fee"),
    ]
    matches = [name for pattern,name in explicit if re.search(pattern, idea, re.I)]
    if flags.delivery == "physical":
        matches = [name for name in matches if name not in {"Usage-based", "Freemium", "Licensing"}]
    if not flags.recurring_need:
        matches = [name for name in matches if name != "Subscription"]
    if flags.has_inventory:
        matches = [name for name in matches if name != "Marketplace commission"]
    if flags.low_capital:
        names = [name for name in names if name != "Freemium"] or names
    return list(dict.fromkeys(matches + names))[:3]


def roadmap(buyer, geo, pilot, channel, gate, stable, stage):
    expansion = ("Repeat only within existing capacity and repair cash or margin first." if stable
                 else "Trial one adjacent segment only after the original cohort repeats profitably.")
    first = {"idea":"Interview recent buyers about their last purchase.", "early":"Review paid pilot refusals.",
             "growing":"Review retention by cohort.", "established":"Audit the least profitable segment."}.get(stage,"Confirm the business stage and interview a recent buyer.")
    return [
        ("7 days", f"{first} Recruit {buyer} in {geo} through {channel}.", "Record payer, substitute, actual purchase and switching objection before defining the offer."),
        ("30 days", pilot, "Track paid commitments per qualified offer. Revise scope if interest fails to convert."),
        ("60 days", f"Compare repeat use and delivery effort for {buyer}.", "Continue only where repeat orders cover variable delivery and support costs."),
        ("90 days", "Assign fulfilment and support owners. Rehearse a capacity interruption.", gate),
        ("6 months", expansion, "Compare retention, cash floor and on-time fulfilment against the original cohort."),
        ("12 months", "Review the model against renewal, capacity and cash evidence.", gate if stable else "Choose consolidation, another bounded pilot or exit using the measured cohort economics."),
    ]


def build_decisions(request, profile, flags, finance=None, currency=None, legacy=None, markets=None):
    idea, geo = request.idea, request.geography
    segment, need, channel, pilot = playbook(profile.industry or idea)
    buyer = profile.buyer or segment
    metrics, warnings = {}, []
    if finance is not None:
        base = finance["base"]
        metrics = {**base["metrics"], "break_even_units":base["break_even_units"]}
        warnings = list(base["risks"])
        if any(c["first_negative_cash_month"] is not None for c in finance["scenarios"]):
            warnings.append(dict(code="scenario_shortfall", message="A confirmed scenario runs out of cash.",
                                 mitigation="Review scenario assumptions and cash coverage before scaling."))
    elif legacy:
        metrics, warnings = legacy
    if profile.budget_currency and currency and profile.budget_currency != currency:
        raise ValueError("Use the same currency for the pilot budget and financial analysis.")
    if profile.pilot_budget is not None and finance is not None:
        opening = Decimal(finance["base"]["projection"]["opening_cash_after_startup"])
        if profile.pilot_budget > max(Decimal(0), opening):
            warnings = [*warnings, dict(code="budget_shortfall", message="Pilot budget exceeds assumed opening cash.",
               mitigation="Cap commitments at confirmed available funds after reserving operating expenses.")]
    codes = {w["code"] for w in warnings}
    hold = bool(codes & {"nonpositive_contribution","short_runway","funding_shortfall","unreachable_break_even","scenario_shortfall","budget_shortfall","unit_economics"})
    state = "stabilize" if hold else "controlled_pilot" if metrics and profile.stage in {"growing","established"} and profile.capacity and profile.buyer and profile.pilot_budget is not None else "validate"
    gate = ("Pause expansion. Repair contribution and cash coverage, then rerun the downside case." if hold
            else "Require positive contribution, affordable acquisition and cash coverage before increasing spend.")
    route = profile.channel if profile.channel != "unspecified" else ("B2B" if flags.serves_businesses else "B2C")
    route_test = {"B2B":"Obtain sign-off from the budget owner and trial with the daily user.",
                  "B2C":"Test a paid reservation with the end buyer.","D2C":"Test fulfilment, direct acquisition cost and returns on prepaid orders.",
                  "B2B2C":"Validate the partner's incentive and conversion among its end users separately."}[route]
    questions = []
    for value, question in [(profile.buyer,"Who uses the offer and who pays?"),(profile.capacity,"What can your team deliver in one week?"),
                            (profile.stage != "unspecified","Is the business at idea, early, growing or established stage?"),
                            (metrics,"Which price, costs, cash and monthly sales have you confirmed?")]:
        if not value:
            questions.append(question)
    assumptions = [f"User brief: {idea}", f"Geography: {geo}", f"Stage: {profile.stage}",
                   f"Buyer {'supplied' if profile.buyer else 'hypothesis'}: {buyer}",
                   f"Distribution {'hypothesis' if profile.channel=='unspecified' else 'supplied'}: {route}",
                   f"Constraints supplied: {request.constraints or 'unspecified'}",
                   f"Weekly capacity supplied: {profile.capacity or 'unspecified'}"]
    if profile.pilot_budget is None:
        questions.append("What is the maximum spend for this pilot, in which currency?")
    else:
        assumptions.append(f"User pilot spending ceiling: {profile.budget_currency} {profile.pilot_budget}.")
    if profile.channel != "unspecified" and flags.serves_businesses != (profile.channel in {"B2B","B2B2C"}):
        questions.append("Confirm whether the paying customer is a business or individual; distribution and model inputs disagree.")
        if state != "stabilize":
            state = "validate"
    models = model_options(flags, idea)
    rows = [(name, TRADEOFF[name], f"Test with {buyer} in {geo}. Compare paid conversion, repeat use and cost per fulfilled order.") for name in models]
    rows[0]=(rows[0][0],rows[0][1],f"First model to test on the stated delivery and demand assumptions. {rows[0][2]}")
    acquisition = "Founder outreach and partner introductions" if flags.low_capital or hold or profile.pilot_budget in (None, 0) else "Compare founder outreach with one capped channel pilot"
    risk_rows = []
    for warning in warnings:
        risk_rows.append(Entry(topic=warning["code"], action=warning["message"],
            decision=warning["mitigation"], likelihood="Unknown; conditional on supplied inputs",
            impact="High (heuristic)" if hold else "Review (heuristic)", indicator=warning["message"],
            contingency="Defer new commitments; rerun the confirmed downside after corrective action."))
    for label, description, indicator, mitigation, contingency in [
        ("Demand and substitution","Buyers may retain their present workaround.","Paid trials per qualified offer and lost-deal reason.",
         "Interview refusals and narrow the segment.","Revise the proposition or pause this segment."),
        ("Operational capacity","Promised delivery may exceed reliable capacity.","Late jobs, rework and fulfilment backlog.",
         "Measure one repeatable service window.","Cap bookings or use a backup operator."),
        ("Supply chain" if flags.has_inventory else "Technology and continuity",
         "Stockouts or excess stock can strand cash." if flags.has_inventory else "A failed dependency can interrupt fulfilment.",
         "Unfilled orders and recovery time.","Pilot a second supplier or a manual fallback.","Suspend new orders until recovery."),
        ("Permissions and privacy",f"Local obligations in {geo} require verification before launch.",
         "Unresolved permits, consents or data handling checks.","Identify the relevant local authority and obtain requirements.",
         "Hold the affected activity until the requirement is resolved."),
        ("Acquisition and pricing","Paid leads can consume more contribution than they return.",
         "Cohort acquisition cost and realised contribution.","Compare acquisition costs and repeat paid purchases.",
         "Pause channels when costs cannot be recovered."),
        ("Business model and retention","Billing may fail to match buying frequency.",
         "Repeat paid use and cancellations.","Test renewal and pay-per-use against actual purchases.",
         "Switch to a simpler paid offer if recurring demand is absent."),
        ("Scaling and concentration","Dependence on one buyer or operator may interrupt receipts.",
         "Revenue concentration, fulfilment backlog and cash floor.","Validate backup ownership and cash coverage.",
         "Postpone expansion if capacity or cash fails."),
    ]:
        risk_rows.append(Entry(topic=label,action=description,decision=mitigation,
            likelihood="Unknown",impact="Potentially high (heuristic)",indicator=indicator,contingency=contingency))
    milestones = roadmap(buyer,geo,pilot,channel,gate,hold,profile.stage)
    milestone_dependencies = ["Confirm buyer and objective", "Require recurring pain and approved pilot spend",
                              "Record paid pilot and actual delivery cost", "Demonstrate repeat fulfilment and cash coverage",
                              "Review downside and capacity", "Review cohort economics and constraints"]
    milestone_kpis = ["Documented buyer interviews", "Paid commitments per qualified offer", "Repeat purchase and contribution",
                      "Delivery backlog and projected cash floor", "Retention, cash and on-time fulfilment", "Cohort contribution and renewal"]
    milestones = [Entry(topic=t,action=a,decision=d,priority="Immediate" if i<2 else "Conditional",
                       dependency=milestone_dependencies[i],kpi=milestone_kpis[i])
                  for i,(t,a,d) in enumerate(milestones)]
    components = [
        section("Business models",rows),
        section("Buyers and positioning",[(route,route_test,"Document payer, user, approval process and purchase trigger."),
          ("Early adopter hypothesis",f"Recruit {buyer} in {geo} who recently paid for a workaround to achieve {need}.",
           "Ask for the last purchase, actual cost and rejected alternatives. Survey the broader segment only after interviews."),
          ("Value proposition canvas",f"Test whether {need} matters more to {buyer} than price or switching effort.",
           "Keep the promise only when buyers can demonstrate the problem and commit to a trial.")]),
        section("Competitive positioning",[(kind,action,"Record dated primary source, geography, offer, billing unit and switching cost. Leave unsupported cells unknown.")
            for kind,action in [("Direct","Ask which provider sells the same outcome to the same buyer."),
                                ("Indirect","Ask who else receives the same budget for a different approach."),
                                ("Substitute","Observe the current manual workflow, internal team or decision to do nothing.")]]+
            [("Differentiation hypothesis",f"Compare the pilot's {need} with the buyer's last alternative.",
              "Interview lost deals about switching barriers before describing a market gap or durable advantage.")]),
        section("Pricing experiments",[(models[0],TRADEOFF[models[0]],gate),
            ("Cost-plus and value",f"Quote the same outcome to comparable {buyer} prospects. Record fulfilment, returns and support.",
             "Compare contribution per qualified lead with accepted quotes and the buyer's documented alternative."),
            ("Premium, tiers and bundles","Offer a narrowly scoped entry package and one premium add-on. Isolate one variable per quote.",
             "Keep the tier or bundle only if incremental contribution covers its extra delivery cost."),
            ("Penetration and competitive pricing",gate if hold else "Test a time-limited introductory offer only with verified comparable quotes and a spend cap.",
             "Track full-price repeat purchases and stop if discounting erodes contribution.")]),
        section("Go-to-market and growth",[(acquisition,f"In {geo}, use {channel} to reach {buyer}. {pilot}.",
             "Measure introductions, paid pilots and fulfilment cost before buying reach."),
            ("Retention and expansion",roadmap(buyer,geo,pilot,channel,gate,hold,profile.stage)[4][1],gate),
            ("Capacity",f"Test one service window against {profile.capacity or 'measured weekly team capacity'}.",
             "Automate the repeated bottleneck only after recording errors, rework and delivery time.")]),
        section("SWOT and decision frameworks",[
            ("Strength to validate",f"Test whether {flags.delivery} delivery can achieve {need}.",pilot),
            ("Weakness to validate","Check inventory cash exposure." if flags.has_inventory else "Measure founder time per delivery.","Compare measured capacity to promised volume."),
            ("Opportunity hypothesis",f"Interview underserved {buyer} in {geo}.","Require evidence of paid switching before expanding."),
            ("Threat hypothesis","Observe how buyers respond when offered their current substitute.","Record lost deals and the switching barrier."),
            ("Product-market fit",f"Observe whether {buyer} repeat the paid pilot without founder prompting.","Compare repeat purchases and contribution by cohort.")]),
        Section(title="Risk register",rows=risk_rows),
        Section(title="Execution milestones",rows=milestones),
    ]
    if profile.stage in {"idea","early","unspecified"} or re.search(r"canvas|business model", profile.question,re.I):
        components.append(section("Business model canvas",[
            ("Customer segments",f"Test {buyer} in {geo}.",route_test),
            ("Value proposition",f"Validate {need} against the current workaround.",pilot),
            ("Channels",f"Start with {channel}.","Measure paid conversion per introduction."),
            ("Customer relationships","Test onboarding and repeat support.","Track time and return use."),
            ("Revenue streams",f"Compare {', '.join(models)}.","Verify paid commitments and contribution."),
            ("Key resources",f"Assess {profile.capacity or 'available hours and equipment'}.","Record cost and capacity."),
            ("Key activities","Deliver one complete pilot.","Measure fulfilment time and rework."),
            ("Key partners","Identify the supplier, channel or distribution dependency.","Obtain a real quote and test handoff."),
            ("Cost structure","List variable delivery costs and recurring commitments.",gate),
        ]))
    if profile.stage in {"growing","established"} or re.search(r"porter|five forces|competit|market|pestle|ansoff|swot|risk",profile.question,re.I):
        components.append(section("Five forces research",[
            ("Rivalry","Compare direct offers for the same buyer and outcome.","Record dated price, scope and switching friction."),
            ("Buyer power","Measure alternatives and repeat negotiation by payer.","Record discounts needed to retain a buyer."),
            ("Supplier power","Identify the hardest resource to replace.","Obtain alternative quote and lead time."),
            ("Entry barriers","Identify access, capacity and permission prerequisites.","Check actual local requirements and time to pilot."),
            ("Substitutes","Observe what the buyer uses today.","Record actual expense and reasons not to switch."),
        ]))
        components.append(section("PESTLE verification",[
            ("Political",f"Check trade or procurement restrictions relevant to {geo}.","Obtain dated authoritative guidance."),
            ("Economic","Test the buyer's budget and supplier quote sensitivity.","Rerun confirmed finance downside."),
            ("Social","Interview buyers about purchase norms and access barriers.","Compare responses with actual paid commitments."),
            ("Technological","Test reliability and support requirements.","Record downtime and recovery."),
            ("Legal","Identify relevant permissions and data obligations.","Check with appropriate local authority before committing."),
            ("Environmental","Measure packaging, waste and delivery resource use.","Compare measured waste and cost per order."),
        ]))
        components.append(section("Ansoff growth choices",[
            ("Market penetration","Test repeat purchases in the current segment.",gate),
            ("Market development","Compare one adjacent territory with the proven segment.",gate),
            ("Product development","Offer one optional add-on to current buyers.","Require incremental contribution and spare capacity."),
            ("Diversification","Investigate adjacent outcomes with buyer interviews.","Defer commitment until original model and cash are sustainable."),
        ]))
    if finance is not None and finance["scenarios"]:
        components.append(section("Confirmed pricing and operating scenarios", [
            (case["name"], f'Contribution per unit {currency} {case["metrics"]["contribution_per_unit"]}, monthly operating profit {currency} {case["metrics"]["operating_profit"]}, break-even units {case["break_even_units"]}.',
             "Compare the supplied scenario against the base result and collect buyer commitments before changing prices.")
            for case in finance["scenarios"]]))
    if metrics:
        components.append(section("Financial decision gates", [
            ("Contribution and break-even", "Review the calculated contribution per unit and break-even units in Financial checks.",
             "Reject an offer whose contribution is nonpositive. Verify capacity can reach the break-even volume."),
            ("Cash and cohort economics", "Review operating profit, runway, funding shortfall and CAC/LTV where supplied.",
             gate + " Unknown metrics require confirmed inputs; use contribution per customer and support costs before hiring."),
        ]))
    if markets:
        components.append(section("Market opportunity assumptions", [
            (item["name"], f'{item["geography"]}: annual TAM {markets["currency"]} {item["estimates"]["tam"]}, SAM {item["estimates"]["sam"]}, SOM {item["estimates"]["som"]}.',
             "Validate eligible buyers, annual spend and capture with the pilot. These are conditional F05 sizing estimates.")
            for item in markets["results"]]))
    if profile.question:
        topics = classify(profile.question)
        from .advisory import OPTIONS, local_option, topic_for
        options = [topic_for(t,profile.question) for t in topics]
        advice = [(t,render(t,[idea,profile.question],local_option(profile.question)),gate)
                  for t in dict.fromkeys(options) if t in OPTIONS]
        if "competitors" in topics or "market_research" in topics:
            advice.append(("Evidence request","A primary source for the named business, geography and date is required.",
                           "Collect a dated offer and check its billing unit before comparing firms."))
        if hold:
            advice = [(t, gate if t == "growth" else a, d) for t,a,d in advice]
        if advice:
            components.append(section("Your question",advice))
    if profile.pilot_budget is not None:
        components.append(section("Pilot spending decision", [("Budget ceiling",
            f"Cap the pilot at {profile.budget_currency} {profile.pilot_budget}. Obtain actual quotes before allocating spend.",
            "Pause before committing funds if quotes exceed the ceiling or a financial warning is unresolved.")]))
    status, sources = guidance(idea)
    return DecisionBrief(decision=state,questions=questions,assumptions=assumptions,financial_metrics=metrics,
                         currency=currency,evidence_status=status,guidance=sources,sections=components)


@router.post("/strategy-brief", response_model=DecisionBrief)
def strategy_brief(payload: StrategyRequest):
    try:
        finance = financial_analysis(payload.finance) if payload.finance else None
        if payload.finance and payload.market and payload.finance.currency != payload.market.currency:
            raise ValueError("Finance and market estimate currencies differ.")
        return build_decisions(payload.request,payload.profile,payload.strategy,finance,
                               payload.finance.currency if payload.finance else None,
                               markets=market_analysis(payload.market) if payload.market else None)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
