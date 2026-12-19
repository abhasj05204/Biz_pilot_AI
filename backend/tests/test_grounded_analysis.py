import pytest
from app.grounded_analysis import analyze_with_retrieval
from app.intelligence import AnalysisInput
from app.retrieval import Document, LexicalIndex, chunk_document

class Provider:
    def __init__(self,citations):
        self.citations = citations
    def analyze_grounded(self,request,evidence):
        from types import SimpleNamespace
        assert evidence[0]['source_id'] == 'a'
        return SimpleNamespace(analysis='fixture',citations=self.citations)

def test_retrieval_and_citation_validation():
    index = LexicalIndex(chunk_document(Document('a','Pricing','https://example.com','bakery pricing strategy')))
    request = AnalysisInput(idea='Local bakery business',geography='India')
    assert analyze_with_retrieval(request,index,Provider(['E1']))['citations'] == ['E1']
    with pytest.raises(ValueError):
        analyze_with_retrieval(request,index,Provider(['E99']))
