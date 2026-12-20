import json
from pathlib import Path
from app.rag_service import load_index
from app.retrieval_eval import evaluate
from app.corpus import load_corpus

def test_topic_evaluation_contract():
    root=Path(__file__).resolve().parents[2]
    manifest=root/'rag/knowledge/manifest.json'
    cases=json.loads((root/'rag/evaluation/topic_cases.json').read_text())
    sources={d.source_id for d in load_corpus(manifest)}
    assert len(cases)==15
    assert all(set(c['relevant_source_ids'])<=sources for c in cases)
    result=evaluate(load_index(str(manifest)),cases,k=5)
    assert result['queries']==15
    assert 0<=result['recall_at_k']<=1
    assert 0<=result['mrr_at_k']<=1
    print(json.dumps(result))
