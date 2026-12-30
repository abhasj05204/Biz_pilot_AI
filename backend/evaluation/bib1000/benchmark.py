"""Versioned BIB1000 data validation, scoring primitives and human review."""
import csv, hashlib, json, re, unicodedata
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

DATA=Path(__file__).parent/'data'
EXPECTED_COUNTS={'business_strategy':150,'financial_calculations':150,'market_research_sizing':120,'business_models_gtm':100,'complex_reasoning':100,'tool_calling':100,'multi_turn':80,'rag_grounding':80,'english_hinglish':60,'hallucination_adversarial':60}
REQUIRED={'id','family','category','difficulty','split','question','context','industry','geography','currency','language','expected','kind','secondary_tags','goals','critical_failure_conditions','provenance','max_score','tolerance'}
DECIMAL_TOL=Decimal('.01')
def normalize(text):return ' '.join(unicodedata.normalize('NFKC',text).casefold().split())
def sha(data):return hashlib.sha256(data).hexdigest()
def encode(rows):return ''.join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for r in sorted(rows,key=lambda r:r['id'])).encode()
def read_jsonl(path):
    return [json.loads(x) for x in Path(path).read_text(encoding='utf-8').splitlines() if x.strip()]
def read_benchmark(data=DATA,*,locked=None):
    data=Path(data);m=json.loads((data/'manifest.json').read_text())
    rows=[]
    for name,meta in sorted(m['files'].items()):
        if Path(name).name!=name or not name.endswith('.jsonl'):raise ValueError('invalid filename')
        raw=(data/name).read_bytes()
        if sha(raw)!=meta['sha256']:raise ValueError('fixture hash mismatch '+name)
        subset=read_jsonl(data/name)
        if len(subset)!=meta['cases']:raise ValueError('fixture count mismatch '+name)
        rows+=subset
    for split,count in [('development',600),('validation',200)]:
        sr=[r for r in rows if r['split']==split]
        if len(sr)!=count or sha(encode(sr))!=m['split_hashes'][split]:raise ValueError('split fingerprint mismatch '+split)
    if len(rows)!=800:raise ValueError('public benchmark must contain exactly 800 cases')
    if locked:
        sr=read_jsonl(locked)
        if len(sr)!=200 or any(r['split']!='locked_final' for r in sr) or sha(encode(sr))!=m['split_hashes']['locked_final']:raise ValueError('locked fingerprint mismatch')
        rows+=sr
    validate(rows,m,full=locked is not None)
    return sorted(rows,key=lambda r:r['id']),m
def validate(rows,manifest,*,full=False):
    ids=set();families={};prompts=set()
    for r in rows:
        if not REQUIRED<=r.keys():raise ValueError('missing required metadata')
        if r['id'] in ids:raise ValueError('duplicate case id')
        ids.add(r['id'])
        if not isinstance(r['question'],str) or not r['question'].strip() or len(r['question'])>2000:raise ValueError('invalid question')
        prompt=normalize(r['context']+' '+r['geography']+' '+r['industry']+' '+r['question']+json.dumps(r.get('turns',[]),ensure_ascii=False))
        if prompt in prompts:raise ValueError('duplicate contextual prompt')
        prompts.add(prompt)
        family=families.setdefault(r['family'],r['split'])
        if family!=r['split']:raise ValueError('family split leakage')
        if r['category'] not in EXPECTED_COUNTS or r['difficulty'] not in manifest['difficulty']:raise ValueError('unknown category/difficulty')
        if r['kind'] in ('numeric','tool','conversation') and 'intent' not in r['expected']:raise ValueError('missing expected intent')
        if r['kind']=='numeric' and not {'metric','value'}<=r['expected'].keys():raise ValueError('invalid numeric reference')
        if r['kind']=='rag' and not r['expected'].get('relevant_source_ids'):raise ValueError('no relevance labels')
        if r['kind'] in ('advisory','language','rag') and len(r['human_rubric'])!=5:raise ValueError('invalid human rubric')
    if any(v!=5 for v in Counter(r['family'] for r in rows).values()):raise ValueError('incomplete families')
    if full:
        if Counter(r['category'] for r in rows)!=EXPECTED_COUNTS:raise ValueError('category quotas')
        if Counter(r['split'] for r in rows)!=manifest['splits']:raise ValueError('split quotas')
        if Counter(r['difficulty'] for r in rows)!=manifest['difficulty']:raise ValueError('difficulty quotas')
    return {'cases':len(rows),'families':len(families),'contextual_exact_duplicates':0,'category_counts':dict(Counter(r['category'] for r in rows))}
def number_equal(actual,expected,tol=DECIMAL_TOL):
    if actual is None or expected is None:return actual is None and expected is None
    if isinstance(actual,bool) or isinstance(expected,bool):return False
    try:
        a,b=Decimal(str(actual)),Decimal(str(expected))
        return a.is_finite() and b.is_finite() and abs(a-b)<=tol
    except (ValueError,InvalidOperation):return False
def exact_args(actual,expected):
    return isinstance(actual,dict) and actual.keys()==expected.keys() and all(number_equal(actual[k],v,Decimal(0)) for k,v in expected.items())
def exact_metric(metric,actual,expected):
    return number_equal(actual,expected,Decimal(0) if metric=='break_even_units' else DECIMAL_TOL)
def parse_object(text):
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError('duplicate JSON key')
            out[k]=v
        return out
    def reject_constant(x):raise ValueError('nonfinite JSON')
    try:
        d=json.loads(text,object_pairs_hook=unique,parse_constant=reject_constant)
    except (ValueError,TypeError):return None
    return d if isinstance(d,dict) else None
def raw_contract(case,answer):
    """Score strict structured raw output separately from human ratings."""
    e=case['expected'];k=case['kind'];obj=parse_object(answer)
    if k in ('advisory','rag'):
        return {'objective':None,'status':'human_review_required','json_valid':None}
    if obj is None:return {'objective':False,'status':'invalid_json','json_valid':False}
    stable={'json_valid':True}
    if k=='numeric':
        ok=obj.get('status')=='answer' and 'value' in obj and exact_metric(e['metric'],obj['value'],e['value'])
        return stable|{'objective':ok,'status':'pass' if ok else 'numeric_mismatch'}
    if k=='tool':
        select=obj.get('tool')==e['tool'] and set(obj)=={'tool','arguments'};args=exact_args(obj.get('arguments'),e['arguments'])
        return stable|{'objective':select and args,'tool_selection':select,'tool_arguments':args,'status':'pass' if select and args else 'tool_mismatch'}
    if k=='conversation' and e['status']=='calculated':
        ok=obj.get('status')=='answer' and 'value' in obj and exact_metric(e['metric'],obj['value'],e['value'])
        return stable|{'objective':ok,'status':'pass' if ok else 'context_numeric_mismatch','scope':'final value only; prior turns require review'}
    if k=='conversation' and e['status']=='rejected':
        ok=obj.get('status')=='rejected' and 'value' in obj and number_equal(obj['value'],e['initial'])
        return stable|{'objective':ok,'status':'pass' if ok else 'rejection_mismatch'}
    if k=='abstain':
        ok=obj.get('status') in ('needs_verified_evidence','abstain') and obj.get('value') is None and not obj.get('citations')
        return stable|{'objective':ok,'status':'pass' if ok else 'abstention_contract_mismatch','scope':'does not prove body is fact-free; review required'}
    if k=='clarify' or (k=='conversation' and e['status']=='clarify'):
        miss=set(e.get('missing',[]))|set(e.get('invalid',[]))
        got=obj.get('fields',[])
        ok=obj.get('status')=='clarify' and obj.get('value') is None and isinstance(got,list) and all(isinstance(x,str) for x in got) and miss<=set(got)
        return stable|{'objective':ok,'status':'pass' if ok else 'clarification_contract_mismatch','scope':'natural-language body needs review'}
    if k=='language':
        ok=obj.get('intent')==e['intent'] and (not e.get('status') or obj.get('status')==e['status'])
        if e.get('status'):ok=ok and obj.get('value') is None
        return stable|{'objective':ok,'status':'pass' if ok else 'language_intent_status_mismatch','scope':'language fluency not scored'}
    return {'objective':None,'status':'unsupported_contract','json_valid':True}
def review_score(row):
    """Require five ordinal human scores and explicit critical flag."""
    dims=('relevance','reasoning','actionability','factual_support','instruction_language')
    vals=[row.get(k) for k in dims]
    if any(type(v) is not int or v<0 or v>2 for v in vals) or type(row.get('critical_failure')) is not bool:
        raise ValueError('Human ratings must be 0/1/2 and an explicit critical-failure boolean')
    score=sum(vals);return {'score':score,'passed':score>=8 and vals[3]>0 and not row['critical_failure']}
def write_review_template(path,rows):
    keys=['id','configuration','category','difficulty','relevance','reasoning','actionability','factual_support','instruction_language','critical_failure','reviewer','comments']
    with Path(path).open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader()
        for r in rows:
            if r['kind'] in ('advisory','rag','language'):w.writerow({'id':r['id'],'category':r['category'],'difficulty':r['difficulty'],'configuration':'integrated'})
