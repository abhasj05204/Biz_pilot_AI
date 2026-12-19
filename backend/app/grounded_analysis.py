"""Orchestrate retrieval and generation with explicit evidence references."""
from typing import Protocol
from pydantic import BaseModel, Field
from .intelligence import AnalysisInput, BusinessAnalysis
from .rag_context import build_context, validate_citations
from .retrieval import Chunk

class GroundedAnalysis(BaseModel):
    analysis: BusinessAnalysis
    citations: list[str] = Field(max_length=50)

class EvidenceItem(BaseModel):
    evidence_id: str
    source_id: str
    title: str
    url: str
    word_offset: int
    excerpt: str

class GroundedResponse(GroundedAnalysis):
    evidence: list[EvidenceItem]

class GroundedProvider(Protocol):
    def analyze_grounded(self, request: AnalysisInput, evidence: list[dict]) -> GroundedAnalysis: ...

class SearchIndex(Protocol):
    def search(self, query: str, k: int = 5) -> list[tuple[Chunk,float]]: ...

def analyze_with_retrieval(request: AnalysisInput, index: SearchIndex, provider: GroundedProvider):
    evidence = build_context(index.search(request.idea + ' ' + request.geography))
    result = provider.analyze_grounded(request,evidence)
    validate_citations(result.citations,evidence)
    return {'analysis':result.analysis,'citations':result.citations,'evidence':evidence}
