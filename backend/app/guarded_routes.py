"""Opt-in structured tools for the development workspace, without LLM calls."""
from pathlib import Path
from typing import Annotated, Literal
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr

from .config import get_settings
from .finance import Projection
from .grounded_analysis import EvidenceItem
from .intelligence_guard import guarded_financial_action, scoped_retrieval
from .rag_service import load_index
from .market_data import market_answer
from .rate_limit import RateLimiter
from .scenarios import ScenarioResult

router = APIRouter(prefix='/api/v1/guarded', tags=['guarded tools'])
DEFAULT_MANIFEST = Path(__file__).resolve().parents[2]/'rag/knowledge/manifest.json'
retrieval_limit = RateLimiter(30, 60)
DecimalText = Annotated[StrictStr, Field(max_length=32)]


class ConfirmedFinancialInputs(BaseModel):
    model_config = ConfigDict(extra='forbid')
    monthly_units: StrictInt | None = None
    unit_price: DecimalText | None = None
    unit_cost: DecimalText | None = None
    monthly_fixed_cost: DecimalText | None = None
    initial_cash: DecimalText | None = None
    startup_cost: DecimalText | None = None
    monthly_growth: DecimalText | None = None
    downside_sales_factor: DecimalText | None = None
    upside_sales_factor: DecimalText | None = None


class FinancialRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    intent: Literal['financials/project', 'financials/scenarios']
    confirmed: StrictBool
    values: ConfirmedFinancialInputs


class Clarification(BaseModel):
    status: Literal['clarify'] = 'clarify'
    missing: list[str]


class ProjectionReady(BaseModel):
    status: Literal['ready'] = 'ready'
    intent: Literal['financials/project'] = 'financials/project'
    projection: Projection


class ScenariosReady(BaseModel):
    status: Literal['ready'] = 'ready'
    intent: Literal['financials/scenarios'] = 'financials/scenarios'
    scenarios: list[ScenarioResult]


@router.post('/financials', response_model=Clarification | ProjectionReady | ScenariosReady)
def financials(payload: FinancialRequest):
    if not payload.confirmed:
        raise HTTPException(422, 'Confirm the entered values before calculating.')
    try:
        decision = guarded_financial_action(payload.intent, payload.values.model_dump(exclude_unset=True))
    except (ValueError, ArithmeticError):
        raise HTTPException(422, 'Invalid confirmed financial inputs. Check amounts, growth and multipliers.') from None
    if decision.status == 'clarify':
        return Clarification(missing=list(decision.missing))
    if payload.intent == 'financials/project':
        return ProjectionReady(projection=decision.result)
    return ScenariosReady(scenarios=decision.result)


class EvidenceRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    intent: Literal['general_guidance', 'specific_fact']
    query: str = Field(min_length=1, max_length=4000)


class HistoricalFact(BaseModel):
    evidence_id: str
    source_id: str
    title: str
    country: str
    country_code: str
    indicator: str
    year: int
    value: str
    unit: str
    url: str
    snapshot_date: str
    publication_date: str | None = None
    source_sha256: str
    license: str
    license_url: str
    scope: str
    kind: Literal["historical_statistic"]


class ScopedEvidenceResponse(BaseModel):
    status: Literal['guidance_only', 'needs_verified_evidence', 'no_evidence', 'verified_facts']
    evidence: list[EvidenceItem]
    retrieval_mode: Literal['lexical', 'dense', 'hybrid'] | None
    facts: list[HistoricalFact] = Field(default_factory=list)
    detail: str | None = None


@router.post('/evidence', response_model=ScopedEvidenceResponse)
def evidence(payload: EvidenceRequest, request: Request):
    # Both lanes have bounded request rates; facts never search methodology.
    if not retrieval_limit.allow(request.client.host if request.client else 'unknown'):
        raise HTTPException(429, 'Try searching again in a minute.', headers={'Retry-After':'60'})
    settings = get_settings()
    from .guidance_search import factual_request
    from .market_data import parse_question
    if payload.intent == 'specific_fact' or factual_request(payload.query) or parse_question(payload.query):
        facts, detail = market_answer(settings.market_snapshot_path, payload.query)
        return ScopedEvidenceResponse(status='verified_facts' if facts else 'needs_verified_evidence',
                                      evidence=[], facts=facts, detail=detail, retrieval_mode=None)
    try:
        index = load_index(settings.rag_manifest or str(DEFAULT_MANIFEST), settings.rag_retrieval_mode,
                           settings.rag_embedding_model_path, settings.rag_index_path)
        decision = scoped_retrieval(index, payload.query, intent=payload.intent)
    except (OSError, ValueError, TypeError, KeyError, ImportError, RuntimeError):
        raise HTTPException(503, 'Guidance library unavailable.') from None
    return ScopedEvidenceResponse(status=decision.status, evidence=list(decision.evidence),
                                  retrieval_mode=settings.rag_retrieval_mode)
