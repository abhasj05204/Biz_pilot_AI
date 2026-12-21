"""Evaluate source-level retrieval on independently labeled queries."""
def evaluate(index, cases, k=5):
    if not cases or k < 1:
        raise ValueError('Nonempty cases and positive k required')
    recalls, reciprocal, precision = [], [], []
    for case in cases:
        relevant = set(case['relevant_source_ids'])
        if not relevant:
            raise ValueError('Each case requires relevant source labels')
        ranked = [chunk.source_id for chunk,score in index.search(case['query'],k)]
        precision.append(len(set(ranked)&relevant)/k)
        recalls.append(len(set(ranked)&relevant)/len(relevant))
        reciprocal.append(next((1/i for i,s in enumerate(ranked,1) if s in relevant),0))
    return {'queries':len(cases),'precision_at_k':sum(precision)/len(cases),'k':k,'recall_at_k':sum(recalls)/len(cases),'mrr_at_k':sum(reciprocal)/len(cases)}
