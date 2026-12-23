"""Verify private candidate evaluation ZIP and export aggregate-only diagnostics."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import zipfile

from phase7_candidate_gpu_eval import evaluation_sets, verify_report
from phase7_gpu_compare import semantic_matches
from phase7_intelligence_cases import canonical, strict_load, TOOLS
from phase7_ranking_eval import run, ROOT

MEMBERS = {'phase7_candidate_model_comparison.json', 'phase7_candidate_verified_aggregates.json',
           'phase7_candidate_ranking.json', 'embedding_revision.json'}
EMBED_SHA = '1110a243fdf4706b3f48f1d95db1a4f5529b4d41'
FINGERPRINT = '3c28bf45824d009a2fb67065a6f3fca72290d8c16847a42117f738ba8b6ce488'
COMMIT = 'e4fcdcef43e57bf6ba1537b8920d5935e890cc36'
MODES = {'lexical_baseline', 'bm25_candidate', 'dense_baseline', 'hybrid_baseline', 'source_aware_candidate'}


def audit(path):
    if path.stat().st_size > 4*1024**2:
        raise ValueError('Oversized result archive')
    with zipfile.ZipFile(path) as z:
        if len(z.infolist()) != len(MEMBERS) or set(z.namelist()) != MEMBERS:
            raise ValueError('Unexpected or duplicate members')
        if any(i.file_size > 4*1024**2 for i in z.infolist()) or z.testzip() is not None:
            raise ValueError('Oversized or corrupt members')
        raw, reported, rank, receipt = (strict_load(z.read(n).decode()) for n in (
            'phase7_candidate_model_comparison.json', 'phase7_candidate_verified_aggregates.json',
            'phase7_candidate_ranking.json', 'embedding_revision.json'))
    checked = verify_report(raw)
    if canonical(checked) != canonical(reported):
        raise ValueError('Aggregate report mismatch')
    expected_receipt = {'model':'sentence-transformers/all-MiniLM-L6-v2', 'revision':EMBED_SHA,
                        'fingerprint':FINGERPRINT, 'project_commit':COMMIT}
    if receipt != expected_receipt or rank['embedding_fingerprint'] != FINGERPRINT or rank['production_approved'] is not False:
        raise ValueError('Embedding receipt or approval mismatch')
    local = run(ROOT/'rag/knowledge/manifest.json')
    for key in ('documents','chunks','corpus_sha256','cases_sha256'):
        if rank[key] != local[key]:
            raise ValueError('Ranking corpus or benchmark mismatch')
    if set(rank['cohorts']) != set(local['cohorts']):
        raise ValueError('Ranking cohort mismatch')
    for name, modes in local['cohorts'].items():
        supplied = rank['cohorts'][name]
        if set(supplied) != MODES:
            raise ValueError('Ranking modes mismatch')
        for mode, values in modes.items():
            if canonical(supplied[mode]) != canonical(values):
                raise ValueError('Local retrieval reproduction mismatch')
        for values in supplied.values():
            if set(values) != {'1','3','5'}:
                raise ValueError('Unexpected retrieval cutoffs')
            for k, v in values.items():
                reference = modes['lexical_baseline'][k]
                for key in ('k_chunks','answerable_cases','unsupported_cases'):
                    if v[key] != reference[key]:
                        raise ValueError('Ranking cohort/cutoff counts mismatch')
                for count, total, rate in [('answerable_hit_count','answerable_cases','answerable_hit_rate'),
                            ('unsupported_with_positive_retrieval_count','unsupported_cases','unsupported_with_positive_retrieval_rate')]:
                    if type(v[count]) is not int or not 0 <= v[count] <= v[total] or abs(v[count]/v[total]-v[rate]) > 1e-6:
                        raise ValueError('Ranking count/rate mismatch')
    errors = Counter()
    for name, rows in evaluation_sets().items():
        pred = raw['predictions'][name]['adapter']
        matches = semantic_matches(rows,pred)
        for row in rows:
            if matches[row['id']]:
                continue
            expected = json.loads(row['messages'][-1]['content'])['tool']
            try:
                output = strict_load(pred[row['id']])
            except (ValueError,TypeError):
                output = None
            tool = output.get('tool') if isinstance(output,dict) else None
            label = ('wrong_arguments' if tool == expected else 'wrong_tool:'+tool
                     if isinstance(tool,str) and tool in TOOLS else 'invalid_or_unknown_tool')
            errors[(row['task'],label)] += 1
    return {'archive_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
            'model_aggregates':checked,
            'adapter_error_counts':[{'task':task,'error':error,'count':count}
                                   for (task,error),count in sorted(errors.items())],
            'ranking':rank, 'embedding_receipt':receipt,
            'verification':{'model_scores_recomputed':True,'lexical_and_bm25_recomputed':True,
                            'dense_and_hybrid_recomputed':False,'gpu_attested':False},
            'training_performed':False,'production_approved':False}


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    result=audit(args.archive)
    with args.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
