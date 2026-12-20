import pytest
from app.retrieval import Chunk,LexicalIndex
from app.chunk_eval import evaluate_chunks

def test_metrics():
    index=LexicalIndex([Chunk('a','A','https://example.org',0,'subscription revenue'),
                        Chunk('a','A','https://example.org',180,'inventory warehouse')])
    result=evaluate_chunks(index,[{'query':'subscription','relevant_chunks':[('a',0)]},
                                  {'query':'unknownword','relevant_chunks':[('a',180)]}],k=2)
    assert result['recall_at_k']==.5
    assert result['precision_at_k']==.25
    assert result['mrr_at_k']==.5

def test_empty():
    with pytest.raises(ValueError): evaluate_chunks(None,[])

def test_missing_labels():
    with pytest.raises(ValueError): evaluate_chunks(None,[{'query':'test','relevant_chunks':[]}])
