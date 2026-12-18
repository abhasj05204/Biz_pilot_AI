"""Provider-independent business analysis contracts."""
from typing import Literal, Protocol
from pydantic import BaseModel, Field, ConfigDict

class AnalysisInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    idea: str = Field(min_length=10, max_length=10000)
    geography: str = Field(min_length=1, max_length=200)
    constraints: str = Field(default='', max_length=3000)

class Risk(BaseModel):
    category: Literal['market','financial','operational','competitive','regulatory']
    description: str = Field(min_length=1, max_length=2000)
    likelihood: Literal['low','medium','high','unknown']
    impact: Literal['low','medium','high','unknown']
    mitigation: str = Field(min_length=1, max_length=2000)

class Audience(BaseModel):
    segment: str
    needs: list[str] = Field(min_length=1, max_length=8)
    validation_method: str

class Monetization(BaseModel):
    revenue_model: str
    pricing_approach: str
    assumptions: list[str] = Field(min_length=1, max_length=10)

class LaunchStep(BaseModel):
    action: str
    channel: str
    success_metric: str

class BusinessAnalysis(BaseModel):
    summary: str
    assumptions: list[str] = Field(min_length=1, max_length=15)
    risks: list[Risk] = Field(min_length=1, max_length=10)
    audiences: list[Audience] = Field(min_length=1, max_length=5)
    monetization: list[Monetization] = Field(min_length=1, max_length=5)
    launch_steps: list[LaunchStep] = Field(min_length=1, max_length=10)
    validation_questions: list[str] = Field(min_length=1, max_length=10)

class AnalysisProvider(Protocol):
    def analyze(self, request: AnalysisInput) -> BusinessAnalysis: ...
