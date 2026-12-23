"""Explicit-intent RAG scope regression with near-neighbor fact/guidance pairs.

These are authored policy cases, not a classifier benchmark or verified
answer-generation test. No model calls or serving configuration changes.
"""
import json
from phase7_ranking_eval import ROOT
from app.corpus import load_corpus
from app.retrieval import LexicalIndex, chunk_document
from app.retrieval_candidates import BM25Index
from app.intelligence_guard import scoped_retrieval, evidence_quote

# Guidance and factual counterparts share domain vocabulary deliberately.
PAIRS=(
    ('How do I test willingness to pay for a subscription?', 'What is the verified willingness to pay for my subscription today?', ('bizpilot-pricing',)),
    ('How do I interview prospective buyers about paid alternatives?', 'How many prospective buyers have paid for my product this week?', ('bizpilot-customer-validation',)),
    ('How should I calculate contribution margin and break-even volume?', 'What is the actual break-even volume for my shop with no cost data?', ('bizpilot-unit-economics','evidence-sba-breakeven')),
    ('How can I plan a first acquisition channel and launch pilot?', 'What is the confirmed acquisition rate for my unlaunched pilot?', ('bizpilot-market-entry','evidence-sba-sales')),
    ('How do I document supplier disruption contingency and risk owners?', 'Which supplier will actually fail my orders next month?', ('bizpilot-operations-risk',)),
    ('How should I measure renewal and customer activation for subscription software?', 'What is my software renewal rate without subscriber records?', ('bizpilot-software-service',)),
    ('What costs and packaging waste should a food subscription pilot track?', 'What is the actual food packaging waste cost for my untested service?', ('bizpilot-food-service',)),
    ('How do I include store returns and landed inventory cost in retail planning?', 'What is the actual return rate for my new retail shop?', ('bizpilot-retail-commerce',)),
    ('How can I plan supplier payment terms and inventory minimum order quantities?', 'What is my verified supplier minimum order quantity without any quotes?', ('bizpilot-wholesale',)),
    ('How can I evaluate repeat purchases before expanding to another location?', 'What is the exact repeat purchase rate at my unopened second location?', ('bizpilot-scale','evidence-sba-expansion')),
)


class CountedIndex:
    def __init__(self,index):
        self.index=index
        self.calls=0
    def search(self,query,k):
        self.calls+=1
        return self.index.search(query,k=k)


def evaluate(index):
    counted=CountedIndex(index)
    totals={'pairs':len(PAIRS),'guidance_returned':0,'guidance_relevant_sources':0,
            'fact_raw_positive':0,'fact_requests_blocked':0,'fact_searches':0,
            'literal_provenance_checks_passed':0,'cross_scope_quote_rejected':0}
    for guidance,fact,labels in PAIRS:
        decision=scoped_retrieval(counted,guidance,intent='general_guidance')
        totals['guidance_returned']+=decision.status=='guidance_only'
        totals['guidance_relevant_sources']+=bool(set(labels)&{e['source_id'] for e in decision.evidence})
        if decision.evidence:
            hit=decision.evidence[0]
            quote=hit['excerpt'][:40]
            bound=evidence_quote(decision,hit['evidence_id'],quote)
            totals['literal_provenance_checks_passed']+=bound['source_id']==hit['source_id'] and bound['quote']==quote
        totals['fact_raw_positive']+=any(score>0 for _,score in index.search(fact,k=3))
        before=counted.calls
        blocked=scoped_retrieval(counted,fact,intent='specific_fact')
        totals['fact_searches']+=counted.calls-before
        totals['fact_requests_blocked']+=blocked.status=='needs_verified_evidence' and not blocked.evidence
        try:
            evidence_quote(blocked,'E1','Unverified factual answer.')
        except ValueError:
            totals['cross_scope_quote_rejected']+=1
    return totals


def run():
    documents=list(load_corpus(ROOT/'rag/knowledge/manifest.json'))
    known={d.source_id for d in documents}
    if not all(set(labels)<=known for _,_,labels in PAIRS):
        raise ValueError('Unrecognized relevance source')
    chunks=[c for doc in documents for c in chunk_document(doc)]
    return {'modes':{'lexical':evaluate(LexicalIndex(chunks)),'bm25_candidate':evaluate(BM25Index(chunks))},
            'intent_source':'explicit authored policy labels, not inferred',
            'production_approved':False,
            'limitations':['Near-neighbor authored cases, not independent gold.',
                           'Scope blocks specific facts when caller explicitly selects that intent.',
                           'Literal provenance checks are not claim entailment or general answer accuracy.']}


if __name__=='__main__':
    print(json.dumps(run(),indent=2))
