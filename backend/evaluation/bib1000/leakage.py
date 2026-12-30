"""Exact and lexical similarity audit; optional local embeddings, never external judge.

Run with scikit-learn installed (standard library exact audit works without it).
Private historical prompt files may be provided by owner; no raw rows in output.
"""
import argparse,hashlib,json,re
from collections import Counter
from pathlib import Path
from .benchmark import read_benchmark,normalize,DATA

def question(c):
    if c.get('turns'):
        return ' '.join('action '+x['action']+' '+x['query'] for x in c['turns'])
    return c['question']
def text(c,context=False):
    q=question(c)
    return (c['context']+' '+c['industry']+' '+c['geography']+' '+q) if context else q
def prompt_records(obj):
    """Known question fields only. Never treat assistant answers as questions."""
    if isinstance(obj,list):
        for x in obj:yield from prompt_records(x)
    elif isinstance(obj,dict):
        if isinstance(obj.get('messages'),list):
            messages=[x.get('content') for x in obj['messages'] if isinstance(x,dict) and x.get('role')=='user' and isinstance(x.get('content'),str)]
            if messages:yield '\n'.join(messages);return
        for key in ('question','query','prompt','instruction'):
            if isinstance(obj.get(key),str) and obj[key].strip():
                yield obj[key];return
        if 'cases' in obj and isinstance(obj['cases'],list):
            yield from prompt_records(obj['cases']);return
        for key in ('rows','examples','data','records','test','validation','train','paired_examples'):
            if isinstance(obj.get(key),list):yield from prompt_records(obj[key])
def historical(path):
    path=Path(path)
    if path.stat().st_size>128*1024*1024:raise ValueError('size bound')
    if path.suffix=='.jsonl':
        for raw in path.read_text(encoding='utf-8-sig').splitlines():
            if raw.strip():yield from prompt_records(json.loads(raw))
        return
    d=json.loads(path.read_text(encoding='utf-8-sig'))
    if isinstance(d,dict) and isinstance(d.get('metadata'),dict) and isinstance(d['metadata'].get('cases'),list):
        for x in d['metadata']['cases']:
            if isinstance(x,str):yield x.split('|',1)[-1]
        return
    if isinstance(d,dict) and all(k in d for k in ('Base_Qwen','V1','V2','V3')):
        # Equivalent question set repeated under each candidate; read once.
        yield from prompt_records(d['Base_Qwen'].get('examples',[]));return
    if path.name=='f02_cases.json':
        for k,rows in d.items():
            for x in rows:
                if isinstance(x,str):yield x
                elif isinstance(x,list) and x and isinstance(x[0],str):yield x[0]
        return
    if path.name=='f04_guidance.json' and isinstance(d,list):
        for x in d:
            if isinstance(x,list) and x and isinstance(x[0],str):yield x[0]
        return
    yield from prompt_records(d)
def near(rows,old,threshold=.82):
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    # Number masking deliberately detects repeated calculation recipes; a hit is
    # a triage flag, never semantic equivalence or disqualification by itself.
    def masked(s):return re.sub(r'\d+(?:[.,]\d+)*',' <number> ',normalize(s))
    def mask_case(c):
        q=normalize(question(c))
        for phrase in (c['industry'],c['geography']):
            q=q.replace(normalize(phrase),' <entity> ')
        return masked(q)
    prompts=[mask_case(c) for c in rows]; hist=[masked(x) for x in old]
    vec=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),min_df=1,sublinear_tf=True,dtype=np.float32)
    mat=vec.fit_transform(prompts+hist)
    n=len(rows);pairs=Counter();case_flags=set();old_hits=set();examples=[]
    for begin in range(0,n,64):
        sim=cosine_similarity(mat[begin:begin+64],mat)
        for offset,line in enumerate(sim):
            i=begin+offset
            for j in np.flatnonzero(line>=threshold):
                j=int(j)
                if j<n:
                    if j<=i or rows[i]['split']==rows[j]['split']:continue
                    a,b=sorted([rows[i]['split'],rows[j]['split']])
                    pair=a+'__'+b;pairs[pair]+=1;case_flags.update((i,j))
                    # Never publish locked IDs, text, or per-case similarity.
                    if 'locked_final' not in pair and len(examples)<12:
                        examples.append({'left_id':rows[i]['id'],'right_id':rows[j]['id'],'score':round(float(line[j]),4)})
                else:
                    old_hits.add(i)
    return {'method':'Entity/number-masked character 3-5 gram TF-IDF cosine (lexical template similarity, NOT semantic embeddings)',
            'threshold':threshold,'cross_split_flagged_pairs':dict(pairs),'cross_split_flagged_cases':len(case_flags),'historical_overlap_flagged_cases':len(old_hits),'public_examples':examples}
def audit(rows,history,lexical=True):
    old=[];sources=[]
    for p in history:
        p=Path(p)
        try:
            rr=list(historical(p));old.extend(rr);sources.append({'name':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'recognized_user_questions':len(rr)})
        except Exception as exc:sources.append({'name':p.name,'error_type':type(exc).__name__})
    old_hash={normalize(x) for x in old}; qh=[normalize(question(r)) for r in rows]
    contextual=[normalize(text(r,True)) for r in rows]
    pairs=Counter()
    groups={}
    for i,q in enumerate(qh):groups.setdefault(q,[]).append(i)
    for indices in groups.values():
        for k,i in enumerate(indices):
            for j in indices[k+1:]:
                if rows[i]['split']!=rows[j]['split']:pairs['__'.join(sorted([rows[i]['split'],rows[j]['split']]))]+=1
    out={'cases':len(rows),'historical_sources':sources,'historical_recognized_questions':len(old),'historical_unique_normalized_questions':len(old_hash),
         'contextual_exact_duplicate_count':len(rows)-len(set(contextual)), 'question_exact_duplicate_count':len(rows)-len(set(qh)),
         'cross_split_exact_question_pairs':dict(pairs),'historical_exact_question_overlap_cases':sum(q in old_hash for q in qh)}
    if lexical:
        try:out['lexical_near_duplicates']=near(rows,old)
        except ImportError:out['lexical_near_duplicates']={'status':'scikit-learn unavailable'}
    out['semantic_embeddings']={'status':'not executed here','reason':'No local embedding weights or sentence-transformers available. Optional owner-side notebook prepared. Exact/lexical checks do not establish paraphrase independence.'}
    out['private_data_limitation']='Owner Drive training rows inaccessible in repository environment; Stage 1 overlap evidence relates to old benchmarks, not BIB1000.'
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument('--data',default=str(DATA));p.add_argument('--locked');p.add_argument('--history',nargs='*',default=[]);p.add_argument('--output',required=True);p.add_argument('--exact-only',action='store_true');a=p.parse_args()
    rows,m=read_benchmark(a.data,locked=a.locked);d=audit(rows,a.history,not a.exact_only)
    Path(a.output).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(d,indent=2))
if __name__=='__main__':main()
