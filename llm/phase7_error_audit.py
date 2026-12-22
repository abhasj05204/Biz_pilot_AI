"""Diagnostic normalization only; production/strict grading remains unchanged."""
from collections import Counter
import json
import re
from pathlib import Path
import zipfile
from phase7_intelligence_cases import strict_load, valid_envelope, valid_contract, canonical
from phase7_gpu_compare import cohorts, normalized_response

def fence_only(raw):
    m=re.fullmatch(r'\s*```(?:json)?\s*\n(.*?)\n```\s*',raw,flags=re.S|re.I)
    return m.group(1) if m else raw

def diagnostic(rows,predictions):
    totals=Counter(total=len(rows))
    for r in rows:
        raw=predictions[r['id']]
        text=fence_only(raw)
        if text!=raw: totals['wrapped_in_markdown']+=1
        expected=strict_load(r['messages'][-1]['content'])
        try: result=strict_load(text)
        except (ValueError,TypeError,RecursionError):
            totals['malformed_after_unwrap']+=1
            continue
        totals['parse_after_unwrap']+=1
        if not valid_envelope(result):
            totals['invalid_envelope_after_unwrap']+=1
            continue
        if result['tool']!=expected['tool']:
            totals['wrong_tool_after_unwrap']+=1
            continue
        totals['correct_route_after_unwrap']+=1
        if not valid_contract(result):
            totals['invalid_argument_contract_after_unwrap']+=1
            continue
        if normalized_response(canonical(result))!=normalized_response(r['messages'][-1]['content']):
            totals['incorrect_values_after_unwrap']+=1
        else: totals['semantic_exact_after_unwrap']+=1
    return dict(totals)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('archive',type=Path)
    args=p.parse_args()
    with zipfile.ZipFile(args.archive) as z:
        m=json.loads(z.read('phase7_model_comparison.json'))
    print(json.dumps({name:{variant:diagnostic(rows,m['cohorts'][name]['predictions'][variant])
        for variant in ('base','adapter')} for name,rows in cohorts().items()},indent=2))
