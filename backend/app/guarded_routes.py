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


class ScopedEvidenceResponse(BaseModel):
    status: Literal['guidance_only', 'needs_verified_evidence', 'no_evidence']
    evidence: list[EvidenceItem]
    retrieval_mode: Literal['lexical', 'dense', 'hybrid'] | None


@router.post('/evidence', response_model=ScopedEvidenceResponse)
def evidence(payload: EvidenceRequest, request: Request):
    # A request for specific facts never searches a methodology-only corpus.
    if payload.intent == 'specific_fact':
        decision = scoped_retrieval(None, payload.query, intent=payload.intent)
        return ScopedEvidenceResponse(status=decision.status, evidence=[], retrieval_mode=None)
    if not retrieval_limit.allow(request.client.host if request.client else 'unknown'):
        raise HTTPException(429, 'Try searching again in a minute.', headers={'Retry-After':'60'})
    settings = get_settings()
    try:
        index = load_index(settings.rag_manifest or str(DEFAULT_MANIFEST), settings.rag_retrieval_mode,
                           settings.rag_embedding_model_path, settings.rag_index_path)
        decision = scoped_retrieval(index, payload.query, intent=payload.intent)
    except (OSError, ValueError, TypeError, KeyError, ImportError, RuntimeError):
        raise HTTPException(503, 'Guidance library unavailable.') from None
    return ScopedEvidenceResponse(status=decision.status, evidence=list(decision.evidence),
                                  retrieval_mode=settings.rag_retrieval_mode)
