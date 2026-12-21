"""Strict structured-output evaluation for synthetic financial tasks."""
import json
from collections import defaultdict

def score(rows, predictions):
    if not rows or len(rows)!=len(predictions):
        raise ValueError("Expected one prediction per nonempty evaluation row")
    counts=defaultdict(lambda: dict(total=0, valid_json=0, exact=0))
    for row,pred in zip(rows,predictions):
        expected=json.loads(row['messages'][-1]['content'])
        valid=False
        exact=False
        try:
            def unique(pairs):
                obj={}
                for k,v in pairs:
                    if k in obj:
                        raise ValueError("Duplicate key")
                    obj[k]=v
                return obj
            actual=json.loads(pred,object_pairs_hook=unique)
            valid=isinstance(actual,dict) and actual.keys()==expected.keys() and all(type(actual[k]) is type(v) for k,v in expected.items())
            exact=valid and actual==expected
        except (ValueError,TypeError):
            pass
        for family in ('overall',row['family']):
            c=counts[family]
            c['total']+=1
            c['valid_json']+=int(valid)
            c['exact']+=int(exact)
    return {k:{**v,'schema_rate':v['valid_json']/v['total'],'exact_rate':v['exact']/v['total']} for k,v in counts.items()}
