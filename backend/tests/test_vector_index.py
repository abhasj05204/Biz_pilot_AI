from app.vector_index import VectorIndex
from app.retrieval import Chunk

class FakeEmbedder:
    model_id = 'test-only'
    def encode(self,texts):
        return [[1.,0.] if 'pricing' in t else [0.,1.] for t in texts]

def test_persistence_and_replacement(tmp_path):
    path = tmp_path/'vectors.db'
    index = VectorIndex(path,FakeEmbedder())
    index.replace_source('a',[Chunk('a','Pricing','https://example.com/a',0,'pricing')])
    index.replace_source('b',[Chunk('b','Operations','https://example.com/b',0,'inventory')])
    reopened = VectorIndex(path,FakeEmbedder())
    assert reopened.search('pricing')[0][0].source_id == 'a'
    reopened.replace_source('a',[])
    assert [c.source_id for c,s in reopened.search('pricing')] == ['b']
