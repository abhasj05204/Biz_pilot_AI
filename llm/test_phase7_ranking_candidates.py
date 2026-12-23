import json
from pathlib import Path
import unittest
from phase7_ranking_eval import run, ROOT
from app.retrieval import Chunk
from app.retrieval_candidates import BM25Index, SourceAwareHybrid


class FixedIndex:
    def __init__(self,hits): self.hits=hits
    def search(self,query,k): return self.hits[:k]


class FakeEmbedder:
    model_id='fixture-not-semantic-model'
    def encode(self,texts): return [[1+len(t)%3,1+len(t)%5,1+len(t)%7] for t in texts]


class RankingTests(unittest.TestCase):
    def test_bm25_positive_and_term_repetition(self):
        a=Chunk('a','a','https://example.org',0,'cash cash cash cash')
        b=Chunk('b','b','https://example.org',0,'customer interview')
        index=BM25Index([a,b])
        self.assertEqual(index.search('cash',k=1)[0][0],a)
        self.assertEqual(index.search('zzzz',k=1),[])
        self.assertEqual(index.search('cash cash cash'),index.search('cash'))

    def test_fusion_nonpositive_and_duplicate_source(self):
        a=Chunk('a','a','https://example.org',0,'a')
        another=Chunk('a','a','https://example.org',180,'another a')
        b=Chunk('b','b','https://example.org',0,'b')
        c=Chunk('c','c','https://example.org',0,'c')
        d=Chunk('d','d','https://example.org',0,'d')
        e=Chunk('e','e','https://example.org',0,'e')
        lexical=FixedIndex([(a,10),(another,9),(b,8)])
        dense=FixedIndex([(c,0),(d,float('nan')),(e,-.2),(b,.4),(another,.2)])
        result=SourceAwareHybrid(lexical,dense).search('question',k=5)
        self.assertEqual({chunk.source_id for chunk,_ in result},{'a','b'})
        self.assertEqual(len(result),2)
        self.assertAlmostEqual(result[0][1],1/61+1/62)
        self.assertAlmostEqual(result[1][1],1/61+1/62)
        self.assertEqual(result[0][0],a)

    def test_local_receipt(self):
        result=run(ROOT/'rag/knowledge/manifest.json')
        self.assertEqual(result,json.loads((Path(__file__).parent/'results/phase7_ranking_candidates.json').read_text()))
        self.assertIsNone(result['embedding_fingerprint'])
        self.assertFalse(result['production_approved'])

    def test_real_corpus_fake_embedding_wiring(self):
        result=run(ROOT/'rag/knowledge/manifest.json',FakeEmbedder())
        self.assertEqual(result['embedding_fingerprint'],'fixture-not-semantic-model')
        for cohort in result['cohorts'].values():
            self.assertEqual(set(cohort),{'lexical_baseline','bm25_candidate','dense_baseline','hybrid_baseline','source_aware_candidate'})
