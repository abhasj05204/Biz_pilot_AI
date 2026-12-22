import json
import sqlite3
from pathlib import Path

import pytest

from app.corpus import load_corpus
from app.dense_retrieval import DenseIndex, model_fingerprint
from app.phase4_benchmark import evaluate_rankings
from app.rag_context import build_context, retrieve_plan_hits
from app.retrieval import Chunk, Document, LexicalIndex, chunk_document
from app.vector_snapshot import VectorSnapshot, fingerprint_chunks


class FakeEmbedder:
    model_id = 'test-model'

    def __init__(self):
        self.encoded = []

    def encode(self, texts):
        self.encoded += texts
        return [[1., 0.] if 'pricing' in t else [0., 1.] for t in texts]


def sample():
    return [Chunk('a','Pricing','https://example.org/a',0,'pricing trial','General guidance'),
            Chunk('b','Risk','https://example.org/b',0,'risk inventory')]


def test_vector_snapshot_reopen_and_full_replacement(tmp_path):
    embedder = FakeEmbedder()
    path = tmp_path/'index.sqlite3'
    cache = VectorSnapshot(path)
    original = DenseIndex(sample(), embedder, cache)
    assert not original.cache_hit
    n = len(embedder.encoded)
    reopened = DenseIndex(sample(), embedder, cache)
    assert reopened.cache_hit
    assert len(embedder.encoded) == n
    assert reopened.search('pricing',1) == original.search('pricing',1)
    # Removed source cannot be recovered from stale disk vectors.
    changed = DenseIndex(sample()[1:], embedder, cache)
    assert not changed.cache_hit
    assert [c.source_id for c,_ in changed.search('pricing')] == ['b']
    assert cache.load(fingerprint_chunks(sample()),embedder.model_id,2) is None


def test_model_and_chunk_content_invalidate_cache(tmp_path):
    cache = VectorSnapshot(tmp_path/'index.sqlite3')
    embedder = FakeEmbedder()
    DenseIndex(sample(),embedder,cache)
    embedder.model_id = 'another-model'
    assert not DenseIndex(sample(),embedder,cache).cache_hit
    other = [Chunk('a','Pricing','https://example.org/a',0,'pricing changed'),sample()[1]]
    assert not DenseIndex(other,embedder,cache).cache_hit


def test_corruption_rejected(tmp_path):
    cache = VectorSnapshot(tmp_path/'index.sqlite3')
    embedder = FakeEmbedder()
    DenseIndex(sample(),embedder,cache)
    with sqlite3.connect(cache.path) as db:
        db.execute("UPDATE vector_snapshot SET vectors='[]'")
    with pytest.raises(ValueError,match='checksum'):
        DenseIndex(sample(),embedder,cache)


def test_model_file_fingerprint_changes(tmp_path):
    p=tmp_path/'model.safetensors'
    p.write_bytes(b'abc')
    before=model_fingerprint(tmp_path)
    p.write_bytes(b'defg')
    assert model_fingerprint(tmp_path)!=before


def test_private_flags_block_runtime_even_without_private_manifest(tmp_path):
    p=tmp_path/'manifest.json'
    (tmp_path/'note.txt').write_text('private content')
    row=dict(source_id='x',title='X',url='https://example.org',path='note.txt',
             license='review only',approved_for_use=True,release_approved=False)
    p.write_text(json.dumps({'documents':[row]}))
    with pytest.raises(ValueError,match='runtime'):
        list(load_corpus(p))
    assert len(list(load_corpus(p,allow_private_evaluation=True)))==1
    row.pop('release_approved')
    row['approved_for_external_provider']=False
    p.write_text(json.dumps({'documents':[row]}))
    with pytest.raises(ValueError,match='runtime'):
        list(load_corpus(p))


def test_context_dedup_scope_and_budget():
    a,b=sample()
    evidence=build_context([(a,1),(a,1),(b,1)],max_chars=40)
    assert len({e['source_id'] for e in evidence})==len(evidence)
    assert sum(len(e['scope'])+len(e['excerpt']) for e in evidence)<=40
    assert evidence[0]['scope']=='General guidance'
    assert chunk_document(Document('a','A','https://example.org','words','Scope'))[0].scope=='Scope'


def test_multifacet_retrieval_diversifies_and_bounds():
    index=LexicalIndex(sample())
    hits=retrieve_plan_hits(index,'pricing risk',limit=2)
    assert len(hits)==2
    assert len({c.source_id for c,_ in hits})==2
    assert retrieve_plan_hits(index,'')==[]


def test_metrics_separate_unanswerable_from_relevance():
    result=evaluate_rankings(LexicalIndex(sample()),[
        {'id':'Q1','query':'pricing','relevant_source_ids':['a']},
        {'id':'U1','query':'astronomy','relevant_source_ids':[]},
    ])
    assert result['metrics']['5']['hit_rate']==1
    assert result['answerable']==1 and result['unanswerable']==1
    assert result['unanswerable_with_any_candidate']==0
