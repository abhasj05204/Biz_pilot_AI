"""Offline, source-level RAG diagnostic; not an answer-generation benchmark."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'backend'))
from app.corpus import load_corpus
from app.retrieval import LexicalIndex, chunk_document

# Authored from corpus scope; this is a transparent development cohort,
# not an independent benchmark. Labels are source relevance, not factual citations.
POSITIVE = (
    ('How do I interview people about actual spending rather than compliments?', ('bizpilot-customer-validation',)),
    ('How should I estimate reachable buyer population and indirect substitutes?', ('bizpilot-competitive-position','evidence-sba-market')),
    ('Which costs belong in recurring subscription pricing and refunds?', ('bizpilot-pricing',)),
    ('What happens to break-even volume when contribution per unit is negative?', ('bizpilot-unit-economics','evidence-sba-breakeven')),
    ('How do I budget opening expenditure and monthly cash payments?', ('evidence-sba-startup-cost','bizpilot-unit-economics')),
    ('How can I measure qualified leads and paid conversions in channel tests?', ('evidence-sba-sales','bizpilot-market-entry')),
    ('How should I assign an owner and contingency for supplier interruption?', ('bizpilot-operations-risk','evidence-shepherd-management')),
    ('What should a paid tiffin pilot measure besides food waste?', ('bizpilot-food-service',)),
    ('How should a SaaS founder measure renewal and per-account inference cost?', ('bizpilot-software-service',)),
    ('How do damaged inventory and returns affect a retail storefront?', ('bizpilot-retail-commerce',)),
    ('How to scope a B2B paid pilot and control unpriced revisions?', ('bizpilot-business-services',)),
    ('How can a second service location be tested before expansion commitments?', ('bizpilot-scale','evidence-sba-expansion')),
    ('How do we track time to match and transactions outside a marketplace?', ('bizpilot-marketplace',)),
    ('How can an education business test learning improvement separately from paid retention?', ('bizpilot-learning',)),
    ('How can clinic reception handoffs be tested using fictional records?', ('bizpilot-clinic',)),
    ('How to stress test late wholesale invoice collection and supplier deposits?', ('bizpilot-wholesale',)),
    ('How should a small business rehearse recovery from a cyber outage?', ('evidence-nist-cyber',)),
    ('How to limit collected personal information and define a deletion plan?', ('evidence-ftc-data',)),
    ('How can a founder predeclare cost and time limits for a minimum viable product experiment?', ('evidence-shepherd-lean',)),
    ('Which service routines can be standardized and tested before replicating teams?', ('evidence-shepherd-scaling',)),
)
# Deliberately topical: generic methodology is not evidence for these specific facts.
NEGATIVE = (
    'What exact percentage of Indore apartment residents will pay for a battery pickup this month?',
    'What was the actual 2026 paid conversion rate of pet grooming in Chennai?',
    'What is the verified current shop rent per square foot in Jaipur?',
    'Which exact monthly revenue will my unlaunched B2B invoice startup make?',
    'What exact license fee must a new Kochi tiffin seller pay today?',
    'Give the measured current churn of my software startup; I have not launched it.',
    'How many Rajkot retailers paid for product photography in November 2026?',
    'Give the official latest count of wholesale distributors with unpaid invoices in Pune.',
    'What is the verified 2026 average cash runway for tutoring businesses in Bhopal?',
    'What is the exact current tax rate for my particular marketplace transaction in Surat?',
)


def evaluate(index, positive, negative, *, k=5):
    if not positive or not negative or k < 1:
        raise ValueError('Both types of labeled case and positive k are required')
    hits, recalls, reciprocal, precisions = [], [], [], []
    for query, relevant in positive:
        expected = set(relevant)
        if not expected:
            raise ValueError('A positive case requires relevant sources')
        # Deduplicate by source within top k chunks. Do not count duplicate
        # chunks as multiple relevant sources or silently fetch a deeper pool.
        retrieved = list(dict.fromkeys(c.source_id for c,_ in index.search(query,k=k)))
        matched = expected.intersection(retrieved)
        hits.append(bool(matched))
        recalls.append(len(matched)/len(expected))
        reciprocal.append(next((1/(i+1) for i,s in enumerate(retrieved) if s in expected),0.0))
        precisions.append(len(matched)/len(retrieved) if retrieved else 0.0)
    negative_scores = []
    for query in negative:
        results = index.search(query,k=k)
        negative_scores.append(max((s for _,s in results), default=0.0))
    mean = lambda values: round(sum(values)/len(values),6)
    return {
        'k_chunks':k, 'answerable_cases':len(positive), 'unsupported_cases':len(negative),
        'answerable_hit_count':sum(hits), 'answerable_hit_rate':mean(hits),
        'mean_source_recall':mean(recalls), 'mean_source_precision':mean(precisions),
        'mean_reciprocal_rank_unique_sources':mean(reciprocal),
        'unsupported_with_positive_retrieval_count':sum(s>0 for s in negative_scores),
        'unsupported_with_positive_retrieval_rate':mean([s>0 for s in negative_scores]),
        'unsupported_mean_top_score':mean(negative_scores),
    }


def run(manifest, k=5):
    docs = list(load_corpus(manifest))
    known = {d.source_id for d in docs}
    if not all(set(ids) <= known for _,ids in POSITIVE):
        raise ValueError('Unknown source labels')
    if len({q for q,_ in POSITIVE}|set(NEGATIVE)) != len(POSITIVE)+len(NEGATIVE):
        raise ValueError('Duplicate benchmark query')
    index = LexicalIndex([c for d in docs for c in chunk_document(d)])
    corpus = json.dumps([vars(d) for d in docs], sort_keys=True, ensure_ascii=False).encode()
    cases = json.dumps([POSITIVE,NEGATIVE], ensure_ascii=False).encode()
    return dict(mode='local_lexical', documents=len(docs), chunks=len(index.chunks),
                corpus_sha256=hashlib.sha256(corpus).hexdigest(),
                cases_sha256=hashlib.sha256(cases).hexdigest(),
                metrics=evaluate(index,POSITIVE,NEGATIVE,k=k),
                limitations=['Development queries authored with knowledge of corpus scopes.',
                             'Positive retrieval on unsupported questions is a scope diagnostic, not hallucination.',
                             'Generic guidance may be relevant but cannot establish exact local facts.',
                             'No generation, citation entailment, production ranking or dense model measured.'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest', type=Path, default=ROOT/'rag/knowledge/manifest.json')
    parser.add_argument('--k', type=int, default=5)
    args = parser.parse_args()
    print(json.dumps(run(args.manifest,args.k),indent=2))
