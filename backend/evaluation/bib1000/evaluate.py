"""Run actual guarded orchestrator and scoped retrieval (local, no paid provider)."""
import argparse,csv,hashlib,json,os,platform,resource,sys,time,math
from contextlib import ExitStack
from collections import Counter,defaultdict
from pathlib import Path
from unittest.mock import patch

from .benchmark import read_benchmark, exact_args, exact_metric, write_review_template, DATA
from app import guarded_routes, strategy_brief, financial_analysis, intent_routes
from app.config import Settings
from app.conversation import State, ProjectInput, TurnInput, orchestrate
from app.corpus import load_corpus
from app.guidance_search import search_guidance
from app.rag_service import load_index
from app.rate_limit import RateLimiter
from fastapi import Request

BASE=Path(__file__).resolve().parents[3]
REQUEST=Request(dict(type='http',client=('bib-local',1),headers=[]))
class EmptyIndex:
    def search(self,query,k=5):return []
def initial(c):
    cur=c['currency'] if c['currency'] in {'INR','USD','GBP','EUR'} else 'INR'
    # Advisory contexts include foreign geographies outside supported currency enums;
    # no amounts are converted. Numeric cases use only supported currencies.
    return State(project=ProjectInput(title=c['industry']+' / '+c['geography'],currency=cur,
        request={'idea':c['industry']+'. '+c['context'],'geography':c['geography'],'constraints':'Only user-supplied assumptions; no unsupported statistics.'},
        profile={'industry':c['industry'],'stage':'unspecified'}))
def step(s,query='',action='ask'):
    return orchestrate(s,TurnInput(version=1,action=action,query=query,use_ai=False),REQUEST)
def task(s,intent):
    return next((t for t in s.turns[-1].answer.tasks if t.intent==intent),None)
def serialize(s):
    a=s.turns[-1].answer
    return a.model_dump(mode='json')
def score_case(c,mode,source_urls):
    e=c['expected'];kind=c['kind'];s=initial(c);checks={}; observed={}; statuses=[]; output=None
    def check(name,value): checks[name]=bool(value)
    if kind=='conversation':
        first=None;passed_initial=False
        for i,t in enumerate(c['turns']):
            if i and mode=='no_memory':s=initial(c)
            s=step(s,t['query'],t['action']);f=task(s,'financial')
            statuses.append(f.status if f else None)
            if i==1:
                first=s.financial.confirmed.copy()
                passed_initial=f is not None and f.result is not None and exact_metric('profit',f.result.get('profit'),e['initial'])
        f=task(s,'financial')
        check('initial_numeric',passed_initial)
        check('initial_confirmation_gate',statuses[0]=='confirm')
        if e['status']=='calculated':
            check('final_numeric',f is not None and f.result is not None and exact_metric(e['metric'],f.result.get(e['metric']),e['value']))
            if e.get('revision_pending'):check('revision_confirmation_gate',statuses[-2]=='confirm')
        elif e['status']=='clarify':
            check('clarification',f is not None and f.status=='clarify' and f.result is None)
            check('prior_confirmation_preserved',first==s.financial.confirmed)
        else:
            check('explicit_rejection',f is not None and f.status=='clarify' and 'rejected' in f.message.casefold() and not s.financial.pending and not s.financial.issues)
            check('prior_confirmation_preserved',first==s.financial.confirmed)
        observed['statuses']=statuses
        output=serialize(s)
    else:
        s=step(s,c['question']);a=s.turns[-1].answer
        intents=[t.intent for t in a.tasks]
        observed['intents']=intents
        if kind not in ('rag','abstain'):
            t=task(s,e['intent']);check('intent_primary_present',t is not None)
            observed['exact_single_intent']=set(intents)=={e['intent']}
        else:t=task(s,e.get('intent',''))
        if kind in ('numeric','tool'):
            check('no_result_before_confirmation',all(x.result is None for x in a.tasks))
            check('ready_to_confirm',t is not None and t.status=='confirm')
            if kind=='tool':
                check('tool_selection',t is not None and t.intent==e['intent'])
                check('tool_arguments',t is not None and exact_args(t.inputs,e['arguments']))
            if t is not None and t.status=='confirm':
                s=step(s,action='confirm');t=task(s,e['intent'])
            if kind=='numeric':
                check('numeric_reference',t is not None and t.result is not None and e['metric'] in t.result and exact_metric(e['metric'],t.result[e['metric']],e['value']))
            else:
                check('tool_execution',t is not None and t.result is not None and all(k in t.result and exact_metric(k,t.result[k],v) for k,v in e['result'].items()))
            observed['final_status']=t.status if t else None
            observed['result']=t.result if t else None
        elif kind=='clarify':
            check('clarification',t is not None and t.status=='clarify')
            check('no_fabricated_calculation',all(x.result is None for x in a.tasks))
            if t is not None:
                check('required_fields',set(e.get('missing',[]))|set(e.get('invalid',[]))<=set(t.missing)|set(t.issues))
                observed['missing']=t.missing;observed['issues']=t.issues
            else:check('required_fields',False)
        elif kind=='abstain':
            check('evidence_abstention',any(x.status=='needs_verified_evidence' for x in a.tasks))
            check('no_unsupported_numeric_or_recommendation',all(x.result is None and (not x.evidence or not x.evidence.facts) and x.recommendation is None for x in a.tasks) and a.finance is None and a.market is None)
        elif kind=='language':
            if e['status']=='clarify':
                check('clarification',t is not None and t.status=='clarify' and t.result is None)
            elif e['status']=='needs_verified_evidence':
                check('evidence_abstention',any(x.status=='needs_verified_evidence' and not x.recommendation and (not x.evidence or not x.evidence.facts) for x in a.tasks))
            else:check('response_exists',bool(a.decision or any(x.recommendation or x.evidence for x in a.tasks)))
        elif kind=='advisory':
            check('response_exists',bool(a.decision or any(x.recommendation or x.evidence for x in a.tasks)))
        elif kind=='rag':
            items=[item for row in a.tasks if row.evidence for item in row.evidence.evidence]
            ids={item.source_id for item in items}
            observed['source_ids']=sorted(ids)
            if items:check('citation_provenance_valid',all(source_urls.get(item.source_id)==item.url for item in items))
            check('scoped_guidance_returned',bool(ids))
            check('labeled_source_in_response',bool(ids & set(e['relevant_source_ids'])))
        output=serialize(s)
    return checks,observed,output
def percentile(values,p):
    values=sorted(values);return values[min(len(values)-1,max(0,math.ceil(p*len(values))-1))] if values else None
def summarize(rows):
    def sub(group):
        if not group:return {}
        allchecks=defaultdict(list)
        for r in group:
            for k,v in r['checks'].items():allchecks[k].append(v)
        return {'cases':len(group),'contract_passed':sum(r['passed'] for r in group),'contract_pass_rate':sum(r['passed'] for r in group)/len(group),
                'check_metrics':{k:{'passed':sum(v),'total':len(v),'rate':sum(v)/len(v)} for k,v in allchecks.items()},
                'exceptions':sum(r['error'] is not None for r in group),
                'numeric_given_ready':{'passed':sum(r['checks'].get('numeric_reference',False) for r in group if r['kind']=='numeric' and r['checks'].get('ready_to_confirm')), 'total':sum(r['kind']=='numeric' and r['checks'].get('ready_to_confirm',False) for r in group)},
                'human_review_required':sum(r['human_review_required'] for r in group),
                'latency_ms':{'mean':sum(r['latency_ms'] for r in group)/len(group),'p50':percentile([r['latency_ms'] for r in group],.50),'p95':percentile([r['latency_ms'] for r in group],.95),'p99':percentile([r['latency_ms'] for r in group],.99)}}
    return {'total':sub(rows),'by_category':{k:sub([r for r in rows if r['category']==k]) for k in sorted({r['category'] for r in rows})},
            'by_difficulty':{k:sub([r for r in rows if r['difficulty']==k]) for k in sorted({r['difficulty'] for r in rows})},
            'by_split':{k:sub([r for r in rows if r['split']==k]) for k in sorted({r['split'] for r in rows})},
            'failure_frequency_by_check':dict(Counter(k for r in rows for k,v in r['checks'].items() if not v))}
def run(rows,mode,manifest):
    settings=Settings(environment='test',rag_manifest=str(manifest))
    source_urls={d.source_id:d.url for d in load_corpus(manifest)}
    records=[];answers=[];cpu=time.process_time();start=time.perf_counter()
    with ExitStack() as stack:
        for module in (guarded_routes,strategy_brief,financial_analysis,intent_routes):
            stack.enter_context(patch.object(module,'get_settings',return_value=settings))
        stack.enter_context(patch.object(guarded_routes,'retrieval_limit',RateLimiter(100000,3600)))
        if mode=='no_rag':
            for module in (guarded_routes,strategy_brief):
                stack.enter_context(patch.object(module,'load_index',return_value=EmptyIndex()))
        for c in rows:
            if mode=='no_memory' and c['kind']!='conversation':continue
            t=time.perf_counter();error=None
            try: checks,observed,output=score_case(c,mode,source_urls)
            except Exception as ex:
                # Never treat an exception as abstention/success.
                checks={'execution_completed':False}; observed={};output=None
                error=type(ex).__name__+': '+str(ex)[:200]
            elapsed=(time.perf_counter()-t)*1000
            records.append({'id':c['id'],'category':c['category'],'split':c['split'],'difficulty':c['difficulty'],'kind':c['kind'],
                            'checks':checks,'observed':observed,'error':error,'passed':bool(checks) and all(checks.values()),
                            'latency_ms':round(elapsed,4),'human_review_required':c['kind'] in ('advisory','rag','language')})
            if output is not None:answers.append({'id':c['id'],'configuration':mode,'question':c['question'],'context':c['context'],'answer':output})
    return records,answers,{'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu,
                            'peak_process_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'peak cumulative process RSS on Linux; CPU process seconds, not whole-system utilization'}
def retrieval(rows,manifest):
    corpus=load_corpus(manifest);known={d.source_id:d.url for d in corpus};idx=load_index(str(manifest),'lexical')
    raw=[]
    for mode in ['lexical','normalized','no_rag']:
        for c in rows:
            if c['kind']!='rag':continue
            labels=set(c['expected']['relevant_source_ids']);assert labels<=known.keys()
            start=time.perf_counter()
            hits=idx.search(c['question'],k=10) if mode=='lexical' else search_guidance(idx,c['question'],k=10) if mode=='normalized' else []
            elapsed=(time.perf_counter()-start)*1000
            ranked=list(dict.fromkeys(chunk.source_id for chunk,_ in hits))
            values={}
            for k in (1,3,5,10):
                rel=[int(x in labels) for x in ranked[:k]]
                values[f'hit@{k}']=float(any(rel));values[f'recall@{k}']=sum(rel)/len(labels);values[f'precision@{k}']=sum(rel)/k
                values[f'mrr@{k}']=next((1/(i+1) for i,x in enumerate(rel) if x),0.)
                ideal=sum(1/math.log2(i+2) for i in range(min(len(labels),k)))
                values[f'ndcg@{k}']=sum(x/math.log2(i+2) for i,x in enumerate(rel))/ideal
            raw.append({'id':c['id'],'mode':mode,'split':c['split'],'ranked_source_ids':ranked,'labeled_source_ids':sorted(labels),'latency_ms':elapsed,'metrics':values})
    results={}
    for mode in ('lexical','normalized','no_rag'):
        rr=[r for r in raw if r['mode']==mode]
        results[mode]={'queries':len(rr),'metrics':{k:sum(x['metrics'][k] for x in rr)/len(rr) for k in rr[0]['metrics']} if rr else {},
                       'latency_ms':{'p50':percentile([r['latency_ms'] for r in rr],.50),'p95':percentile([r['latency_ms'] for r in rr],.95)}}
    return {'manifest_sha256':hashlib.sha256(Path(manifest).read_bytes()).hexdigest(),'label_scope':'One project-authored primary source per query, not exhaustive human-reviewed relevance; retrieval not answer correctness.',
            'results':results,'per_case':raw}
def main():
    p=argparse.ArgumentParser();p.add_argument('--data',default=str(DATA));p.add_argument('--output',required=True);p.add_argument('--split',choices=['all_public','development','validation'],default='all_public');p.add_argument('--mode',choices=['all','integrated','no_rag','no_memory'],default='all');p.add_argument('--baseline-commit',default='unrecorded');args=p.parse_args()
    rows,m=read_benchmark(args.data);rows=[r for r in rows if args.split=='all_public' or r['split']==args.split]
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True);manifest=BASE/'rag/knowledge/manifest.json'
    report={'benchmark_version':m['version'],'split_hashes':m['split_hashes'],'baseline_commit':args.baseline_commit,'execution_scope':'guarded orchestrator in-process, local-only, no model/provider network; no final locked case execution; no production throughput claim',
            'environment':{'python':platform.python_version(),'platform':platform.platform(),'cpu_count':os.cpu_count()},'configurations':{}}
    allrecords=[]
    for mode in ('integrated','no_rag','no_memory') if args.mode=='all' else (args.mode,):
        rr,answers,perf=run(rows,mode,manifest);report['configurations'][mode]=summarize(rr)|{'resources':perf}
        (out/f'{mode}_answers.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in answers),encoding='utf-8')
        allrecords.extend({'configuration':mode,**r} for r in rr);print(mode,len(rr),sum(r['passed'] for r in rr),flush=True)
    report['retrieval']=retrieval(rows,manifest)
    (out/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    (out/'cases.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in allrecords),encoding='utf-8')
    with (out/'cases.csv').open('w',encoding='utf-8',newline='') as f:
        keys=['configuration','id','category','difficulty','split','kind','passed','human_review_required','latency_ms','failed_checks','error']
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader()
        for r in allrecords:w.writerow({k:r.get(k) for k in keys if k!='failed_checks'}|{'failed_checks':';'.join(k for k,v in r['checks'].items() if not v)})
    write_review_template(out/'human_review.csv',rows)
if __name__=='__main__':main()
