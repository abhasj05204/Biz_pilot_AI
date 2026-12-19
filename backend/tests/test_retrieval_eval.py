from app.retrieval_eval import evaluate
from app.retrieval import Document, LexicalIndex, chunk_document

def test_metrics():
    index = LexicalIndex(chunk_document(Document('a','Pricing','https://example.com','pricing subscription')))
    result = evaluate(index,[{'query':'pricing','relevant_source_ids':['a']},{'query':'unknown','relevant_source_ids':['a']}],k=1)
    assert result['recall_at_k'] == result['mrr_at_k'] == .5
