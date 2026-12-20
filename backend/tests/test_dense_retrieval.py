import pytest
from app.retrieval import Chunk,LexicalIndex
from app.dense_retrieval import DenseIndex,HybridIndex

class Fake:
    def encode(self,texts):
        return [[1,0] if t in ('meal','food') else [0,1] for t in texts]

def test_semantic_and_hybrid():
    chunks=[Chunk('a','Food','https://example.test',0,'meal'),Chunk('b','Tech','https://example.test',0,'software')]
    dense=DenseIndex(chunks,Fake())
    assert dense.search('food',1)[0][0].source_id=='a'
    assert HybridIndex(LexicalIndex(chunks),dense).search('meal',1)[0][0].source_id=='a'
    assert dense.search('')==[]

def test_invalid_embeddings():
    class Bad:
        def encode(self,texts):return [[0,0] for _ in texts]
    with pytest.raises(ValueError):
        DenseIndex([Chunk('a','A','https://example.test',0,'a')],Bad())
