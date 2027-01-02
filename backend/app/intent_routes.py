"""Authenticated entry point for routing user questions to existing services."""
import re
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError, TypeAdapter

from .advisory import OPTIONS, PROMPTS, local_option, render, topic_for
from .config import get_settings
from .llm import CompatibleProvider, ProviderError
from .market_data import parse_question
from .guidance_search import factual_request, qualitative_request
from .calculators import FinancialCall, MarketCall, calculate
from .financial_analysis import Amount, Count
from .guarded_routes import EvidenceRequest, ScopedEvidenceResponse, evidence
from .intent_routing import COUNT, FIELDS, FOLLOW, classify, clean, extract, sections
from .metric_calculations import requested_metrics, required_fields, validate_inputs, results
from .strategy import StrategyInput, recommend, Candidate
from .language import response_language, localize_calculator_message

router = APIRouter(prefix="/api/v1/guarded", tags=["guarded tools"])
Query = Annotated[str, Field(min_length=1, max_length=2000)]
Status = Literal["clarify", "confirm", "calculated", "needs_verified_evidence",
                 "guidance_only", "no_evidence", "unavailable", "recommended", "verified_facts"]


class RouteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    query: Query
    history: list[Query] = Field(default_factory=list, max_length=5)
    use_ai: StrictBool = False
    confirmed: StrictBool = False
    strategy: StrategyInput | None = None


class RoutedTask(BaseModel):
    intent: str
    status: Status
    message: str
    inputs: dict[str, str] = Field(default_factory=dict)
    missing: list[str] = Field(default_factory=list)
    issues: dict[str, str] = Field(default_factory=dict)
    currency: str | None = None
    result: dict[str, str | int | None] | None = None
    evidence: ScopedEvidenceResponse | None = None
    recommendation: str | None = None
    origin: Literal["local", "provider", "fallback"] | None = None
    candidates: list[Candidate] | None = None


def group(query):
    grouped = {}
    for intent, source in sections(query):
        grouped.setdefault(intent, []).append(source)
    return {intent: "; ".join(parts) for intent, parts in grouped.items()}


def applicable_history(history, intent):
    """Only reuse context from the current calculator conversation."""
    matching = []
    for turn in history:
        tasks = group(turn)
        if intent in tasks:
            matching.append(tasks[intent])
        elif set(tasks) == {"general"} and matching:
            matching.append(clean(turn))
        else:
            matching.clear()
    return matching


def checked_inputs(intent, source, history):
    values, currencies, issues = {}, {}, {}
    for turn in [*applicable_history(history, intent), source]:
        new_values, new_currencies, new_issues = extract(turn, intent)
        for field, value in new_values.items():
            old_currency, new_currency = currencies.get(field), new_currencies.get(field)
            changed = field in values and (
                values[field] != value or (old_currency and new_currency and old_currency != new_currency)
            )
            if changed and not FOLLOW.search(turn):
                issues[field] = "conflicts with earlier input; specify an update"
                continue
            issues.pop(field, None)
            values[field] = value
            if new_currency:
                currencies[field] = new_currency
        issues.update(new_issues)

    codes = set(currencies.values())
    if len(codes) > 1:
        issues["currency"] = "use one currency throughout"
    if len(codes) == 1:
        bare_money = set(values) - set(currencies) - COUNT - {"serviceable_pct", "capture_pct"}
        if bare_money:
            issues["currency"] = "specify the same currency for each monetary input"
    # Keep the historic stateless full-financial/profit contract (including
    # cash). Explicit other metric requests need only their own inputs.
    metrics = []
    for turn in [*applicable_history(history, intent), source]:
        if intent in group(turn):
            metrics = requested_metrics(intent, turn)
    if metrics == ["profit"]:
        metrics = []
    parsed, invalid = validate_inputs(values)
    issues.update(invalid)
    if re.search(r"\b(?:add|include|assume|guess|invent|treat)\b.{0,80}\b(?:unknown|unconfirmed|unspecified|missing|unverified)\b", source):
        issues["assumptions"] = "Specify the additional assumptions; no unknown values are inferred."
    missing = [field for field in required_fields(intent, metrics, legacy_cash=True)
               if field not in values and field not in issues]
    return (metrics, parsed), dict(
        inputs={field: format(value, "f") for field, value in values.items()},
        missing=missing,
        issues=issues,
        currency=next(iter(codes)) if len(codes) == 1 else None,
    )


def calculator_task(intent, source, payload):
    (metrics, parsed), details = checked_inputs(intent, source, payload.history)
    if details["missing"] or details["issues"]:
        return RoutedTask(intent=intent, status="clarify",
                          message=localize_calculator_message("clarify", intent, "Provide or correct the listed inputs.", response_language(payload.query)), **details)
    if not payload.confirmed:
        return RoutedTask(intent=intent, status="confirm",
                          message=localize_calculator_message("confirm", intent, "Confirm these inputs before calculating.", response_language(payload.query)), **details)
    return RoutedTask(intent=intent, status="calculated", message=(
        "Operating metrics from confirmed inputs; standard amounts monthly, annual-prefixed metrics yearly." if intent == "financial" else
        "Annual market estimates from confirmed assumptions, not observed statistics."),
        result=results(intent, metrics, parsed, include_margin=False), **details)


def guidance_task(intent, source, payload, request):
    if intent == "strategy" and payload.strategy is not None:
        return RoutedTask(intent=intent, status="recommended", message="Provisional business model comparison.",
                          candidates=recommend(payload.strategy))
    # A request for what metrics to collect is methodology, not an assertion
    # that the user wants a live statistic. Never bypass explicit fact/freshness
    # indicators or market/competitor source requirements.
    collection_method = bool(re.search(r"\b(?:what|which)\b.{0,120}\b(?:statistics|metrics|measurements|indicators|data)\b.{0,120}\b(?:collect\w*|track\w*|measure\w*|record\w*)\b",source,re.I))
    factual = not qualitative_request(source) and (intent in {"market_research", "competitors"} or factual_request(source) or bool(
        re.search(r"\b(?:exact|actual|current|latest|market share|kitna percent)\b", source)
        or (not collection_method and re.search(r"\bstatistics\b", source))
    ))
    try:
        result = evidence(EvidenceRequest(intent="specific_fact" if factual else "general_guidance",
                                          query=source[:4000]), request)
    except HTTPException as exc:
        if exc.status_code not in {429, 503}:
            raise
        return RoutedTask(intent=intent, status="unavailable", message=str(exc.detail))
    messages = {
        "verified_facts": "Historical country-level evidence retrieved; not a live market estimate.",
        "needs_verified_evidence": "A verified source covering the business, location and period is needed.",
        "guidance_only": "Related guidance from the knowledge base.",
        "no_evidence": "No relevant guidance was found. Add details about the business or goal.",
    }
    task = RoutedTask(intent=intent, status=result.status, message=result.detail or messages[result.status], evidence=result)
    topic = topic_for(intent, source)
    if factual or result.status in {"verified_facts", "needs_verified_evidence"} or topic not in OPTIONS:
        return task
    context = payload.query
    option = local_option(context)
    task.origin = "local"
    if payload.use_ai and not payload.confirmed:
        task.origin = "fallback"
        settings = get_settings()
        if settings.llm_base_url and settings.llm_api_key and settings.llm_model:
            try:
                provider = CompatibleProvider(settings.llm_base_url, settings.llm_api_key.get_secret_value(),
                                              settings.llm_model, timeout=8)
                option = provider.select_advice(
                    PROMPTS[topic] + (" " + PROMPTS["follow"] if payload.history else ""),
                    dict(question=payload.query, history=payload.history, options=OPTIONS[topic],
                         guidance=[item.excerpt[:400] for item in result.evidence[:2]]),
                )
                task.origin = "provider"
            except (ProviderError, ValueError):
                pass
    task.recommendation = render(topic, [*payload.history[:1], payload.query], option)
    return task


def cac_handoff(query, currency=None):
    """Conservative prefill for a complete, explicit CAC-only prompt.
    Unrecognized or mixed wording falls back to the existing structured form.
    """
    q = clean(query).strip(" .?!")
    match = re.fullmatch(r"(?:ad spend|acquisition spend)\s*(?:[:=]\s*)?(inr|usd|eur|gbp|₹|\$|€|£)\s*(\d+(?:\.\d{1,2})?)\s*[,;]\s*acquired\s+(\d+)\s+(?:new )?customers\s*[,;]\s*(?:calculate|compute)\s+(?:cac|customer acquisition cost)", q)
    if not match:
        return None
    code = {"₹":"INR", "$":"USD", "€":"EUR", "£":"GBP"}.get(match[1], match[1].upper())
    try:
        spend = TypeAdapter(Amount).validate_python(Decimal(match[2]))
        count = TypeAdapter(Count).validate_python(int(match[3]))
        if count == 0 or (currency and currency != code):
            raise ValueError("Invalid count or currency")
    except (ValueError, ValidationError):
        return RoutedTask(intent="financial_analysis", status="clarify",
                          message="Enter a positive customer count and valid spend in the project currency in Advanced finance.")
    return RoutedTask(intent="financial_analysis", status="clarify",
        message="Review the prefilled acquisition spend and new customer count in Advanced finance. Complete the remaining required assumptions and confirm there; CAC is spend divided by new customers.",
        inputs={"acquisition_spend":format(spend,"f"), "new_customers":str(count)}, currency=code)


@router.post("/route", response_model=list[RoutedTask])
def route_question(payload: RouteRequest, request: Request):
    # Preserve complete comparison questions rather than splitting on "and".
    if parse_question(payload.query):
        return [guidance_task("market_research", payload.query, payload, request)]
    cac = cac_handoff(payload.query)
    if cac:
        return [cac]
    # Advanced financial metrics have additional assumptions. Never answer them
    # with the legacy operating-profit calculation or a generative substitute.
    if re.search(r"\b(?:net profit|gross profit|gross margin|net margin|roi|return on investment|payback|cac|ltv|unit economics|mrr|arr|churn|working capital|sensitivity|24.month|36.month|top.down|bottom.up|funding shortfall|financial projection|scenario analysis)\b", clean(payload.query)):
        return [RoutedTask(intent="financial_analysis", status="clarify",
            message="Use Advanced finance to enter and confirm the required assumptions. No advanced estimate was generated from incomplete or ambiguous text.")]
    tasks = group(payload.query)
    if set(tasks) == {"general"} and payload.history:
        # A continuation must contain recognized calculator fields.
        previous_intents = list(dict.fromkeys(
            intent for turn in payload.history for intent in classify(turn) if intent in FIELDS
        ))
        matches = [intent for intent in previous_intents if applicable_history(payload.history, intent) and any(extract(clean(payload.query), intent))]
        if len(matches) == 1:
            tasks = {matches[0]: clean(payload.query)}
        elif not matches and re.search(r"^(what if|and if|now |ab |aur agar|instead|same for)", clean(payload.query)):
            prior = classify(payload.history[-1])
            if len(prior) == 1 and prior[0] in OPTIONS:
                tasks = {prior[0]: clean(payload.history[-1] + " " + payload.query)[:3900]}
        elif matches:
            return [RoutedTask(intent="general", status="clarify",
                               message="Specify which calculation these inputs belong to.")]
    return [
        calculator_task(intent, source, payload) if intent in FIELDS else guidance_task(intent, source, payload, request)
        for intent, source in tasks.items()
    ]

