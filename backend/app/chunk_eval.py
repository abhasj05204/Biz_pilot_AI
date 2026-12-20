"""Chunk-level evaluation, complementary to source-level retrieval metrics."""
from statistics import mean

def evaluate_chunks(index,cases,k=5):
    if not cases or k<1:
        raise ValueError('Nonempty cases and positive k required')
    rows=[]
    for case in cases:
        relevant={tuple(v) for v in case['relevant_chunks']}
        if not relevant or not case['query'].strip():
            raise ValueError('Query and relevant chunk labels required')
        ids=[(c.source_id,c.offset) for c,_ in index.search(case['query'],k)[:k]]
        found=set(ids)&relevant
        rows.append({'query':case['query'],'recall':len(found)/len(relevant),
                     'precision':len(found)/k,
                     'reciprocal_rank':next((1/i for i,v in enumerate(ids,1) if v in relevant),0),
                     'duplicate_hits':len(ids)-len(set(ids))})
    return {'k':k,'queries':len(rows),'recall_at_k':mean(r['recall'] for r in rows),
            'precision_at_k':mean(r['precision'] for r in rows),
            'mrr_at_k':mean(r['reciprocal_rank'] for r in rows),'cases':rows}
