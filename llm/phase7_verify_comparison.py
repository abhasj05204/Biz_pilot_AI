"""Offline rescore of the owner's new evaluation ZIP; never load model weights.

Results establish internal consistency with frozen development prompts, not
independent inference or GPU attestation. Output only aggregate metrics.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import zipfile

from phase7_gpu_compare import MODEL, REVISION, ZIP_SHA256, WEIGHTS_SHA256, cohorts, report
from phase7_intelligence_cases import canonical, strict_load
from phase7_retrieval_compare import compare, ROOT

MAX_BYTES = 16*1024*1024
MODEL_FILE='phase7_model_comparison.json'
RAG_FILE='phase7_rag_comparison.json'
EMBED_FILE='embedding_revision.json'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha_text(value):
    return isinstance(value,str) and bool(re.fullmatch('[0-9a-f]{64}',value))


def read_json(z,name):
    require(z.getinfo(name).file_size<=MAX_BYTES, 'Oversized result file')
    value=strict_load(z.read(name))
    require(isinstance(value,dict),'Expected JSON object')
    return value


def validate_model(result):
    require(result.get('model')==MODEL and result.get('revision')==REVISION
            and result.get('prior_result_sha256')==ZIP_SHA256
            and result.get('weights_sha256')==WEIGHTS_SHA256,
            'Prior model receipt mismatch')
    require(result.get('production_approved') is False and result.get('training_performed') is False,
            'Unexpected training or release metadata')
    decoding=result.get('decoding',{})
    require(decoding.get('greedy') is True and decoding.get('max_new_tokens')==192
            and type(decoding.get('batch_size')) is int and 1<=decoding['batch_size']<=8,
            'Generation settings do not match')
    expected=cohorts()
    supplied=result['cohorts']
    require(set(supplied)==set(expected),'Cohort mismatch')
    output={}
    for name,rows in expected.items():
        cohort=supplied[name]
        require(cohort['rows']==len(rows) and cohort['sha256']==hashlib.sha256(canonical(rows).encode()).hexdigest(),
                'Frozen prompt cohort mismatch')
        predictions=cohort['predictions']
        require(set(predictions)=={'base','adapter'},'Unexpected comparison variants')
        for variant in predictions.values():
            require(set(variant)=={r['id'] for r in rows} and
                    all(isinstance(v,str) and len(v)<=4000 for v in variant.values()),'Invalid predictions')
        calculated=report(rows,predictions['base'],predictions['adapter'])
        require(all(canonical(cohort.get(k))==canonical(v) for k,v in calculated.items()),
                'Reported comparison counts disagree with raw responses')
        output[name]={'rows':len(rows),**calculated}
    return output


def valid_rate(value):
    return type(value) in (int,float) and math.isfinite(value) and 0<=value<=1


def validate_rag(result, embedding, manifest):
    baseline=compare(manifest)
    for key in ('documents','chunks','corpus_sha256','cases_sha256'):
        require(result.get(key)==baseline[key],'RAG corpus or case mismatch')
    require(sha_text(result.get('embedding_model_fingerprint')),'Missing local model fingerprint')
    require(embedding.get('model')=='sentence-transformers/all-MiniLM-L6-v2'
            and isinstance(embedding.get('revision'),str)
            and re.fullmatch('[0-9a-f]{40}',embedding['revision']) is not None,
            'Missing immutable embedding revision')
    modes=result['modes']
    require(set(modes)=={'lexical','dense','hybrid'},'Incomplete retrieval modes')
    require(canonical(modes['lexical'])==canonical(baseline['modes']['lexical']),
            'Lexical results do not reproduce')
    for mode,values in modes.items():
        require(set(values)=={'1','3','5'},'Incomplete k sweep')
        prior_hits,prior_recall=0,0
        for k in (1,3,5):
            m=values[str(k)]
            require(m['k_chunks']==k and m['answerable_cases']==20 and m['unsupported_cases']==10,
                    'Benchmark row count mismatch')
            for count,rate,total in (('answerable_hit_count','answerable_hit_rate',20),
                ('unsupported_with_positive_retrieval_count','unsupported_with_positive_retrieval_rate',10)):
                require(type(m[count]) is int and 0<=m[count]<=total and valid_rate(m[rate])
                        and m[rate]==round(m[count]/total,6),'Inconsistent retrieval rates')
            require(all(valid_rate(m[key]) for key in
                        ('mean_source_recall','mean_source_precision','mean_reciprocal_rank_unique_sources')),
                    'Invalid retrieval metric')
            require(m['answerable_hit_count']>=prior_hits and m['mean_source_recall']>=prior_recall,
                    'Nonmonotonic retrieval coverage')
            prior_hits,prior_recall=m['answerable_hit_count'],m['mean_source_recall']
            score=m['unsupported_mean_top_score']
            require(type(score) in (int,float) and math.isfinite(score) and -1<=score<=1,
                    'Invalid similarity diagnostic')
    return {'modes':modes,'embedding_revision':embedding['revision'],
            'embedding_model_fingerprint':result['embedding_model_fingerprint'],
            'lexical_reproduced':True,'dense_hybrid_reproduced':False}


def verify(archive,manifest=ROOT/'rag/knowledge/manifest.json'):
    require(archive.is_file() and archive.stat().st_size<=MAX_BYTES,'Invalid result archive')
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        require(len(names)==len(set(names)) and set(names) in
                ({MODEL_FILE},{MODEL_FILE,RAG_FILE,EMBED_FILE}), 'Unexpected archive members; send the evaluation ZIP')
        require(sum(i.file_size for i in z.infolist())<=MAX_BYTES,'Oversized archive contents')
        model=validate_model(read_json(z,MODEL_FILE))
        rag=validate_rag(read_json(z,RAG_FILE),read_json(z,EMBED_FILE),manifest) if RAG_FILE in names else None
    with archive.open('rb') as f:
        receipt=hashlib.file_digest(f,'sha256').hexdigest()
    return {'result_sha256':receipt,'model_comparison_rescored':model,'retrieval_comparison':rag,
            'production_approved':False,
            'limitations':['Consistency verification only, not regenerated inference or GPU attestation.',
                           'Lexical results independently reproduced; dense/hybrid reports sanity checked only.',
                           'Developer-authored development cohorts, not independent general advice accuracy.']}


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('archive',type=Path)
    p.add_argument('--manifest',type=Path,default=ROOT/'rag/knowledge/manifest.json')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    result=verify(a.archive,a.manifest)
    with a.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
    print('Verified response consistency; aggregate output:',a.output)
