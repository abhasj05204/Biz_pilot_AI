"""Compose a transparent plan without inventing financial assumptions."""
from pydantic import BaseModel, Field, ConfigDict
from .intelligence import AnalysisInput
from .grounded_analysis import GroundedResponse
from .finance import FinancialInputs, Projection, project
from .strategy import StrategyInput, Candidate, recommend

class PlanInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    currency: str = Field(pattern=r'^[A-Z]{3}$')
    request: AnalysisInput
    grounded: GroundedResponse
    strategy: StrategyInput
    financials: FinancialInputs

class BusinessPlan(BaseModel):
    title: str
    currency: str
    request: AnalysisInput
    grounded: GroundedResponse
    strategy_inputs: StrategyInput
    strategies: list[Candidate]
    financial_inputs: FinancialInputs
    projection: Projection
    limitations: list[str]

def compose_plan(payload: PlanInput) -> BusinessPlan:
    ids = [item.evidence_id for item in payload.grounded.evidence]
    if len(ids) != len(set(ids)) or not set(payload.grounded.citations).issubset(ids):
        raise ValueError('Invalid evidence references')
    return BusinessPlan(title=payload.title, currency=payload.currency,
        request=payload.request, grounded=payload.grounded,
        strategy_inputs=payload.strategy, strategies=recommend(payload.strategy),
        financial_inputs=payload.financials, projection=project(payload.financials),
        limitations=['AI analysis and evidence are supplied by the client; provenance and factual accuracy are not independently verified.',
                     'Strategy scores are heuristic, not probabilities.',
                     'Financial projections use supplied assumptions and exclude taxes, financing and working capital.'])
