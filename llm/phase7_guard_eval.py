"""Measure an explicit-intent scope policy on real corpus retrieval.

The supplied intents are task metadata, not a learned classifier or a free-text
answerability test. This is a policy regression, not a model accuracy score.
"""
import argparse
import json
from pathlib import Path

from phase7_rag_eval import ROOT, POSITIVE, NEGATIVE
from app.corpus import load_corpus
from app.rag_service import build_index
from app.intelligence_guard import scoped_retrieval


def evaluate(index):
    positive_hits = 0
    positive_guidance = 0
    blocked = 0
    raw_unsupported_hits = 0
    for query, sources in POSITIVE:
        result = scoped_retrieval(index, query, intent='general_guidance')
        positive_guidance += result.status == 'guidance_only'
        positive_hits += bool(set(sources) & {e['source_id'] for e in result.evidence})
    for query in NEGATIVE:
        raw_unsupported_hits += any(s > 0 for _, s in index.search(query,k=3))
        result = scoped_retrieval(index, query, intent='specific_fact')
        blocked += result.status == 'needs_verified_evidence' and not result.evidence
    return {'general_guidance_cases':len(POSITIVE), 'guidance_returned':positive_guidance,
            'relevant_source_hits':positive_hits, 'specific_fact_cases':len(NEGATIVE),
            'specific_facts_with_positive_raw_retrieval':raw_unsupported_hits,
            'specific_facts_blocked':blocked, 'intent_source':'explicit benchmark metadata',
            'production_approved':False,
            'limitations':['Not an intent classifier or generation test.',
                           'All reviewed corpus notes are treated as general guidance.',
                           'No exact local fact verification or free-text entailment.']}


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--manifest', type=Path, default=ROOT/'rag/knowledge/manifest.json')
    p.add_argument('--local-model')
    p.add_argument('--mode', choices=('lexical','dense','hybrid'), default='lexical')
    a = p.parse_args()
    docs = list(load_corpus(a.manifest))
    embedder = None
    if a.mode != 'lexical':
        if not a.local_model:
            p.error('Supply explicit local embedding model')
        from app.dense_retrieval import LocalEmbedder
        embedder = LocalEmbedder(a.local_model)
    print(json.dumps({'mode':a.mode, **evaluate(build_index(docs,a.mode,embedder))}, indent=2))
