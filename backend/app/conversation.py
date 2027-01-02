"""Project-scoped guarded orchestration. No LLM-produced tools or numbers."""
import re
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError
from fastapi import HTTPException, Request
from .calculators import OperatingInputs, FinancialCall, MarketCall, calculate, operating_values
from .financial_analysis import AnalysisRequest, Assumptions as AdvancedAssumptions, MarketRequest, financial_analysis, market_analysis
from .intent_routes import RoutedTask, RouteRequest, group, guidance_task, cac_handoff
from .intent_routing import clean, extract, FIELDS, COUNT, FOLLOW
from .metric_calculations import requested_metrics, required_fields, validate_inputs, results, FINANCE, MARKET, REQUIRED
from .market_data import parse_question
from .language import response_language, localize_calculator_message
from .intelligence import AnalysisInput
from .strategy import StrategyInput
from .strategy_brief import Profile, DecisionBrief, build_decisions

Currency = Literal["INR", "USD", "EUR", "GBP"]
ADVANCED = re.compile(r"\b(?:net profit|gross profit|gross margin|net margin|roi|return on investment|payback|cac|ltv|unit economics|mrr|arr|churn|working capital|sensitivity|24.month|36.month|financial projections?|cash flow projections?|scenario analysis|financial scenarios?)\b")
MARKET_ADVANCED = re.compile(r"\b(?:top.down|bottom.up|population.assumption)\b")
STRATEGY = {"strategy", "gtm", "growth", "risk", "competitors", "market_research"}
QUICK = ("financial", "market_size")
QUICK_TO_ADV = {"units":"monthly_units", "price":"unit_price", "variable_cost":"unit_cost",
                "fixed_cost":"monthly_fixed_cost", "cash":"initial_cash"}


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProjectInput(Contract):
    title: str = Field(min_length=1, max_length=200)
    request: AnalysisInput
    currency: Currency
    profile: Profile = Field(default_factory=Profile)
    strategy: StrategyInput | None = None


class TurnInput(Contract):
    version: int = Field(ge=1, strict=True)
    action: Literal["ask", "confirm", "reject", "finance", "market"] = "ask"
    query: str = Field(default="", max_length=2000)
    use_ai: StrictBool = False
    finance: AnalysisRequest | None = None
    market: MarketRequest | None = None


class Assumptions(Contract):
    confirmed: dict[str, str] = Field(default_factory=dict)
    pending: dict[str, str] = Field(default_factory=dict)
    issues: dict[str, str] = Field(default_factory=dict)
    require_cash: bool = False
    metrics: list[Literal["revenue", "profit", "contribution", "break_even_units", "runway_months", "annual_revenue", "annual_profit", "contribution_margin_pct", "tam", "sam", "som"]] = Field(default_factory=list)


class Answer(Contract):
    tasks: list[RoutedTask] = Field(default_factory=list)
    finance: dict | None = None
    market: dict | None = None
    decision: DecisionBrief | None = None
    note: str = ""
    # Every turn may refer to previous results, but old results are historical only.
    current_finance: dict | None = None
    current_market: dict | None = None


class Turn(Contract):
    action: str
    query: str
    answer: Answer
    changes: dict[str, dict[str, str]] = Field(default_factory=dict)


class State(Contract):
    project: ProjectInput
    financial: Assumptions = Field(default_factory=Assumptions)
    market_size: Assumptions = Field(default_factory=Assumptions)
    advanced_finance: AnalysisRequest | None = None
    advanced_market: MarketRequest | None = None
    turns: list[Turn] = Field(default_factory=list, max_length=60)
    saved_plan_ids: list[str] = Field(default_factory=list, max_length=20)
    last_intents: list[str] = Field(default_factory=list)
    last_fact_query: str = ""


def normalized(query):
    q = clean(query)
    q = re.sub(r"\bmonthly (?:sales|sales volume)(?=\s*[:=]?\s*\d)", "monthly units", q)
    q = re.sub(r"\bmonthly fixed expenses?\b", "monthly fixed cost", q)
    q = re.sub(r"\b(?:variable cost|selling price|price) per (?:meal|item|order|product)\b",
               lambda m: m.group().split(" per ")[0], q)
    return q


def quick_task(intent, a, currency, *, confirm=False):
    values = {**a.confirmed, **a.pending}
    required = required_fields(intent, a.metrics, a.require_cash)
    parsed, invalid = validate_inputs(values)
    issues = {**invalid, **a.issues}
    missing = [f for f in required if f not in values and f not in issues]
    details = dict(inputs=values, missing=missing, issues=issues, currency=currency)
    if missing or issues:
        return RoutedTask(intent=intent, status="clarify", message="Provide or correct the listed inputs.", **details)
    if a.pending and not confirm:
        return RoutedTask(intent=intent, status="confirm", message="Review and confirm these assumptions before calculating.", **details)
    if confirm:
        a.confirmed = values
        a.pending = {}
    result = results(intent, a.metrics, parsed)
    return RoutedTask(intent=intent, status="calculated", message=(
        "Hypothetical operating calculation from confirmed inputs. Standard amounts are monthly; annual-prefixed metrics are yearly. Not a demand forecast."
        if intent == "financial" else "Annual market estimates from confirmed assumptions; not observed market statistics."),
        result=result, **details)


def stage_values(a, source, intent, currency):
    values, currencies, issues = extract(source, intent)
    if re.search(r"\b(?:add|include|assume|guess|invent|treat)\b.{0,80}\b(?:unknown|unconfirmed|unspecified|missing|unverified)\b", source):
        issues["assumptions"] = "Supply explicit values for additional assumptions or reject the pending revision; unknown values cannot be confirmed."
    if intent == "financial" and re.search(r"\b(?:runway|cash burn|cash flow)\b", source):
        a.require_cash = True
    _, invalid = validate_inputs(values)
    issues.update(invalid)
    for k, v in values.items():
        a.issues.pop(k, None)
        if currencies.get(k, currency) != currency:
            issues[k] = "Currency differs from the project; no conversion performed."
        if k in issues:
            continue
        val = format(v, "f")
        old = a.pending.get(k, a.confirmed.get(k))
        if old is not None and Decimal(old) != v and not FOLLOW.search(source):
            a.issues[k] = "Conflicting value; explicitly say change/update and confirm."
            continue
        if k not in a.confirmed or Decimal(a.confirmed[k]) != v:
            a.pending[k] = val
        else:
            a.pending.pop(k, None)
    a.issues.update(issues)
    return {k:format(v,"f") for k,v in values.items()}


def rebase_finance(state):
    """Apply a confirmed quick revision to compatible advanced assumptions and
    preserve explicit scenario overrides. Do not reinterpret transaction values."""
    prior = state.advanced_finance
    if not prior:
        return
    if prior.base.model in {"marketplace", "commission"} or (prior.base.startup_cost and "cash" in state.financial.confirmed):
        state.advanced_finance = None
        return
    old = prior.base.model_dump()
    new = {**old, **{QUICK_TO_ADV[k]: int(Decimal(v)) if k == "units" else v for k,v in state.financial.confirmed.items()}}
    try:
        new = AdvancedAssumptions.model_validate(new).model_dump()
    except ValidationError:
        state.advanced_finance = None
        return
    data = prior.model_dump()
    data["base"] = new
    for kind in ("scenarios", "sensitivity"):
        revised = []
        for case in data[kind]:
            overrides = {k:v for k,v in case["assumptions"].items() if v != old[k]}
            assumptions = {**new, **overrides}
            if kind == "sensitivity" and all(assumptions[k] == new[k] for k in overrides):
                continue
            revised.append({"name":case["name"], "assumptions":assumptions})
        data[kind] = revised
    try:
        state.advanced_finance = AnalysisRequest.model_validate(data)
    except (ValidationError, ArithmeticError):
        state.advanced_finance = None


def advanced_result(state):
    if state.advanced_finance is None or state.financial.pending or state.financial.issues:
        return None
    return financial_analysis(state.advanced_finance)


def confirmed_market_request(state):
    if state.market_size.pending or state.market_size.issues:
        return None
    if state.advanced_market:
        return state.advanced_market
    a=state.market_size
    if not set(MARKET) <= a.confirmed.keys() or quick_task("market_size",a,state.project.currency).status!="calculated":
        return None
    if len(state.project.request.geography)>100:
        return None
    values={**a.confirmed,"buyers":int(Decimal(a.confirmed["buyers"]))}
    try:
        return MarketRequest(confirmed=True,currency=state.project.currency,estimates=[dict(
            name="Confirmed buyer estimate",method="bottom_up",geography=state.project.request.geography,**values)])
    except ValidationError:
        return None


def available_market(state):
    payload=confirmed_market_request(state)
    if payload is None:
        return None
    try:
        return market_analysis(payload)
    except HTTPException:
        return None


def current(state, intent):
    a = getattr(state, intent)
    if not a.confirmed or a.pending or a.issues:
        return None
    task = quick_task(intent, a, state.project.currency)
    return task.result if task.status == "calculated" else None


def decisions(state, question, finance, market, quick):
    p = state.project
    if p.strategy is None:
        return None
    legacy = None
    if quick and finance is None and {"contribution","runway_months","revenue","profit","break_even_units","operating_margin_pct"} <= quick.keys():
        warnings = []
        if Decimal(quick["contribution"]) <= 0:
            warnings.append(dict(code="nonpositive_contribution",message="Nonpositive contribution from confirmed inputs.",mitigation="Repair price or variable costs before scaling."))
        if quick["runway_months"] is not None and Decimal(quick["runway_months"]) < 3:
            warnings.append(dict(code="short_runway",message="Confirmed constant-loss runway is under three months.",mitigation="Reduce commitments and reassess financing."))
        legacy = ({"monthly_revenue":quick["revenue"], "operating_profit":quick["profit"],
                   "contribution_per_unit":quick["contribution"], "break_even_units":quick["break_even_units"],
                   "operating_margin_pct":quick["operating_margin_pct"]}, warnings)
    profile = p.profile.model_copy(update={"question":question[:1500]})
    return build_decisions(p.request, profile, p.strategy, finance, p.currency if (finance or legacy) else None,
                           legacy=legacy, markets=market)


def explicit_profile(state, query):
    """Only explicitly labelled non-financial context, never inferred facts.
    Keep these user statements separate from financial inputs/evidence."""
    updates={}
    labels={"buyer":"buyer","target customers":"buyer","paying customer":"buyer",
            "industry":"industry","weekly capacity":"capacity","capacity":"capacity"}
    for match in re.finditer(r"(?:^|[;\n])\s*(buyer|target customers|paying customer|industry|weekly capacity|capacity|business stage|stage)\s*:\s*([^;\n]+)",query,re.I):
        label=match[1].lower()
        value=match[2].strip()
        if not value or len(value)>200:
            continue
        if label in {"business stage","stage"}:
            if value.lower() in {"idea","early","growing","established"}:
                updates["stage"]=value.lower()
        else:
            updates[labels[label]]=value
    if updates:
        state.project.profile=state.project.profile.model_copy(update=updates)
    return updates


def earlier_result(state, intent):
    live=current(state,intent)
    for turn in reversed(state.turns):
        for task in turn.answer.tasks:
            if task.intent==intent and task.status=="calculated" and task.result and task.result!=live and not task.message.startswith("Historical saved calculation"):
                return task.model_copy(update={"message":"Historical saved calculation — not the current assumption set."})
    return RoutedTask(intent=intent,status="clarify",message="No different earlier confirmed calculation found in this project.")


def orchestrate(state: State, payload: TurnInput, request: Request) -> State:
    """Pure state transition except bounded existing retrieval/provider calls.
    Persistence is a separate compare-and-swap transaction."""
    state = state.model_copy(deep=True)
    if len(state.turns) >= 60:
        raise HTTPException(409, "This conversation has reached 60 turns; save it and start another project.")
    p = state.project
    answer = Answer()
    changes = {}
    q = normalized(payload.query)
    if payload.action == "ask":
        if not q or payload.finance or payload.market:
            raise HTTPException(422, "Send a nonempty question, or use the typed finance/market action.")
        if re.fullmatch(r"(?:confirm|confirm (?:inputs|assumptions)|yes confirm|reject|reject (?:inputs|assumptions|pending revisions))[.!]?", q):
            # Typed acknowledgements never implicitly mutate a staged revision.
            # A dedicated explicit action remains the sole confirmation boundary.
            has_pending = any(a.pending or a.issues for a in (state.financial, state.market_size))
            message = ("Use Confirm project assumptions or Reject pending revisions to review the staged changes."
                       if has_pending else "No assumptions await confirmation or rejection.")
            answer.tasks.append(RoutedTask(intent="general", status="clarify", message=message))
            answer.current_finance = current(state, "financial")
            answer.current_market = current(state, "market_size")
            state.turns.append(Turn(action=payload.action, query=payload.query, answer=answer))
            return state
        profile_changes=explicit_profile(state,payload.query)
        if profile_changes:
            changes["profile"]=profile_changes
            answer.note="Updated explicitly supplied business context."
        # A narrow exact historical year continuation; all other factual scope is preserved.
        year = re.fullmatch(r"(?:and |aur |what about |in |for |ab )*(?:in |for )?(\d{4})(?: mein| me)?[?]?", q)
        if year and state.last_fact_query and parse_question(state.last_fact_query):
            q = re.sub(r"\b\d{4}\b", year[1], state.last_fact_query)
        if parse_question(q):
            tasks = {"market_research": q}
            state.last_fact_query = q
        else:
            tasks = group(q)
            state.last_fact_query = ""
        advanced = bool(ADVANCED.search(q))
        advanced_market = bool(MARKET_ADVANCED.search(q))
        if advanced:
            source = tasks.get("financial", "")
            # Preserve a genuinely separate operating/revenue task, not net/gross profit.
            if not re.search(r"\b(?:revenue|operating profit|break[ -]?even|runway)\b", source):
                tasks.pop("financial", None)
            tasks["financial_analysis"] = q
            if tasks.get("general") == q: tasks.pop("general")
        if advanced_market:
            tasks.pop("market_size", None)
            tasks["market_analysis"] = q
            if tasks.get("general") == q: tasks.pop("general")
        # Named calculator fields can be a follow-up even after an independent task.
        # Do not treat a vague 'same' as permission to change any assumption.
        if set(tasks) == {"general"}:
            matches = [i for i in QUICK if any(extract(q, i)) and
                       (i != "market_size" or i in state.last_intents or re.search(r"\b(?:potential buyers|annual spend|serviceable|capture)\b", q))]
            if len(matches) == 1:
                tasks = {matches[0]: q}
            elif len(matches) > 1:
                answer.tasks.append(RoutedTask(intent="general",status="clarify",message="Specify which financial or market calculation to update."))
                tasks = {}
            elif re.search(r"^(?:what about|what if|and |aur |ab |now |same )", q) and len(state.last_intents)==1 and state.last_intents[0] in STRATEGY:
                tasks = {state.last_intents[0]: q}
        if all(i in tasks for i in QUICK):
            # In multi-intent sentences users often name both tasks before listing
            # all inputs. Each schema only recognizes its own named fields.
            for i in QUICK:
                tasks[i]=q
        # Execute calculator dependencies before strategy synthesis, regardless of word order.
        for intent in QUICK:
            if intent not in tasks:
                continue
            if re.search(r"\b(?:previous|earlier|before the (?:change|increase|decrease|revision)|purana|pehle wala)\b",tasks[intent]) and not any(extract(tasks[intent],intent)):
                answer.tasks.append(earlier_result(state,intent))
                continue
            a = getattr(state, intent)
            source = tasks[intent]
            metrics = requested_metrics(intent, source)
            # Field-only corrections preserve the active metric contract.
            if intent in group(source):
                a.metrics = metrics
            changes[intent] = stage_values(a, source, intent, p.currency)
            task = quick_task(intent, a, p.currency)
            task.message = localize_calculator_message(task.status, intent, task.message, response_language(payload.query))
            answer.tasks.append(task)
        if "financial_analysis" in tasks:
            cac = cac_handoff(q, p.currency)
            if cac:
                answer.tasks.append(cac)
            else:
                answer.finance = advanced_result(state)
                answer.tasks.append(RoutedTask(intent="financial_analysis", status="calculated" if answer.finance else "clarify",
                    message="Confirmed advanced finance results." if answer.finance else "Enter and confirm the advanced finance assumptions in the project form. No missing inputs were inferred."))
        if "market_analysis" in tasks:
            answer.market = available_market(state)
            answer.tasks.append(RoutedTask(intent="market_analysis",status="calculated" if answer.market else "clarify",
                message="Confirmed advanced market estimates." if answer.market else "Enter and confirm the advanced sizing assumptions in the project form."))
        context = (p.request.idea + " " + p.request.geography + " " + p.request.constraints + " " + p.profile.buyer)[:2000]
        history = [context] + [t.query[:2000] for t in state.turns[-4:] if t.action=="ask" and t.query]
        route = RouteRequest(query=payload.query, history=history, use_ai=payload.use_ai)
        for intent, source in tasks.items():
            if intent not in QUICK and intent not in {"financial_analysis","market_analysis"}:
                # Provider selection is bounded by F03 to a closed set; at most one call/turn.
                answer.tasks.append(guidance_task(intent, source, route, request))
                route = route.model_copy(update={"use_ai":False})
        state.last_intents = list(tasks)
    elif payload.action in {"confirm","reject"}:
        if payload.query or payload.finance or payload.market:
            raise HTTPException(422,"Confirmation or rejection applies only to the current pending inputs.")
        for intent in QUICK:
            a = getattr(state,intent)
            if not a.pending and not a.issues:
                continue
            changes[intent] = dict(a.pending)
            if payload.action == "reject":
                a.pending.clear()
                a.issues.clear()
                # Retain only calculable metrics after rejecting pending values.
                a.metrics = [m for m in a.metrics if set(REQUIRED[m]) <= a.confirmed.keys()]
                answer.tasks.append(RoutedTask(intent=intent,status="clarify",message="Pending revisions rejected; previously confirmed inputs retained.",inputs=a.confirmed.copy()))
            else:
                was_pending = bool(a.pending)
                task = quick_task(intent,a,p.currency,confirm=True)
                answer.tasks.append(task)
                if task.status=="calculated" and was_pending:
                    if intent=="financial":
                        had_advanced=state.advanced_finance is not None
                        rebase_finance(state)
                        if had_advanced and state.advanced_finance is None:
                            answer.note += " Advanced assumptions are incompatible with this revision; reconfirm them before saving or projecting."
                    else:
                        if state.advanced_market is not None:
                            answer.note += " Earlier advanced market estimates are historical; the latest quick buyer estimate replaces them."
                        state.advanced_market=None
        if not answer.tasks:
            raise HTTPException(409,"No assumptions await confirmation or rejection.")
    elif payload.action=="finance":
        if payload.query or payload.market or not payload.finance or not payload.finance.confirmed or payload.finance.currency!=p.currency:
            raise HTTPException(422,"Supply confirmed advanced finance in the project currency.")
        answer.finance=financial_analysis(payload.finance)
        state.advanced_finance=payload.finance
        # Transaction value is not operating unit price. Do not substitute it.
        state.financial=Assumptions(confirmed={
            k:str(getattr(payload.finance.base,v)) for k,v in QUICK_TO_ADV.items()
        if k != "cash" or payload.finance.base.startup_cost == 0
        } if payload.finance.base.model not in {"marketplace","commission"} else {})
    elif payload.action=="market":
        if payload.query or payload.finance or not payload.market or not payload.market.confirmed or payload.market.currency!=p.currency:
            raise HTTPException(422,"Supply confirmed market sizing in the project currency.")
        answer.market=market_analysis(payload.market)
        state.advanced_market=payload.market
        state.market_size=Assumptions()
    finance = advanced_result(state)
    market = available_market(state)
    quick = current(state,"financial")
    answer.current_finance = quick
    answer.current_market = current(state,"market_size")
    if payload.action in {"confirm","finance"} and finance:
        answer.finance = finance
    if payload.action in {"market","confirm"} and market:
        answer.market=market
    if p.strategy and (set(state.last_intents)&STRATEGY or payload.action != "ask"):
        try:
            answer.decision=decisions(state,payload.query,finance,market,quick)
        except ValueError:
            answer.note="Strategy inputs conflict; review profile currency and assumptions."
    elif set(state.last_intents)&STRATEGY:
        answer.note="Complete the project business-model profile for a detailed strategy brief."
    if state.financial.pending or state.market_size.pending or state.financial.issues or state.market_size.issues:
        answer.note += " Pending or conflicting assumptions are not used as confirmed results."
    state.turns.append(Turn(action=payload.action,query=payload.query,answer=answer,changes=changes))
    return state

