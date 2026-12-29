"""Compose a transparent plan without inventing financial assumptions."""
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict
from .intelligence import AnalysisInput
from .grounded_analysis import GroundedResponse
from .finance import FinancialInputs, Projection, project
from .strategy import StrategyInput, Candidate, recommend

from .scenarios import ScenarioInput, ScenarioResult, compare_scenarios
from .financial_analysis import AnalysisRequest as FinancialAnalysisRequest, MarketRequest, financial_analysis, market_analysis, projection_inputs


class Options(BaseModel):
    selected_model: str | None = None
    horizon: Literal[12,24,36] = 12
    downside_sales_factor: float = Field(default=0.7, ge=0, le=1)
    upside_sales_factor: float = Field(default=1.3, ge=1, le=2)


class PlanInput(Options):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    currency: str = Field(pattern=r'^[A-Z]{3}$')
    request: AnalysisInput
    grounded: GroundedResponse
    strategy: StrategyInput
    financials: FinancialInputs
    advanced_finance: FinancialAnalysisRequest | None = None
    market_estimates: MarketRequest | None = None

class BusinessPlan(Options):
    scenarios: list[ScenarioResult] = Field(default_factory=list)
    title: str
    currency: str
    request: AnalysisInput
    grounded: GroundedResponse
    strategy_inputs: StrategyInput
    strategies: list[Candidate]
    financial_inputs: FinancialInputs
    projection: Projection
    limitations: list[str]
    advanced_finance_result: dict | None = None
    market_estimates_result: dict | None = None

def compose_plan(payload: PlanInput) -> BusinessPlan:
    ids = [item.evidence_id for item in payload.grounded.evidence]
    if len(ids) != len(set(ids)) or not set(payload.grounded.citations).issubset(ids):
        raise ValueError('Invalid evidence references')
    advanced = None
    markets = None
    if payload.advanced_finance:
        if (payload.advanced_finance.currency != payload.currency or payload.advanced_finance.horizon != payload.horizon
            or projection_inputs(payload.advanced_finance.base) != payload.financials):
            raise ValueError("Advanced base, currency or horizon differs from the plan")
        advanced = financial_analysis(payload.advanced_finance)
    if payload.market_estimates:
        if payload.market_estimates.currency != payload.currency:
            raise ValueError("Market estimate currency differs from the plan")
        markets = market_analysis(payload.market_estimates)
    ranked = recommend(payload.strategy)
    selected = payload.selected_model or ranked[0].model
    if selected not in {c.model for c in ranked}:
        raise ValueError('Unknown model')
    scenarios = compare_scenarios(ScenarioInput(base=payload.financials, horizon=payload.horizon,
        downside_sales_factor=payload.downside_sales_factor,
        upside_sales_factor=payload.upside_sales_factor))
    return BusinessPlan(selected_model=selected, scenarios=scenarios, horizon=payload.horizon,
        advanced_finance_result=advanced, market_estimates_result=markets,
        downside_sales_factor=payload.downside_sales_factor,
        upside_sales_factor=payload.upside_sales_factor, title=payload.title, currency=payload.currency,
        request=payload.request, grounded=payload.grounded,
        strategy_inputs=payload.strategy, strategies=ranked,
        financial_inputs=payload.financials, projection=scenarios[1].projection,
        limitations=['AI analysis and evidence are supplied by the client; provenance and factual accuracy are not independently verified.',
                     'Strategy scores are heuristic, not probabilities.',
                     'Financial projections use supplied assumptions and exclude taxes, financing and working capital.'])
