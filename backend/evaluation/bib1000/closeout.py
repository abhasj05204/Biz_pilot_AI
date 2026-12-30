"""Public-only BIB1000 receipt audit; no model calls or holdout access.
Creates a blinded human-review queue, not human scores.
"""
from __future__ import annotations
import argparse,csv,hashlib,io,json,re,zipfile
from collections import Counter,defaultdict
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from .benchmark import read_benchmark,raw_contract,parse_object,exact_metric,review_score,sha
from .leakage import question
DIMS=('relevance','reasoning','actionability','factual_support','instruction_language')
MODELS=('Base_Qwen','V1','V2','V3')
def stable(obj):return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def jsonl(path):return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]
def write_json(p,obj):p.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def write_csv(path,rows):
    if not rows:raise ValueError('empty result '+str(path))
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def reference(case):
    """Read numeric literals from the *public prompt*, not source generator or app calculator.
    Exact rational arithmetic, with cent tolerance on finite non-integer values.
    """
    e=case['expected'];kind=case['kind'];q=case['question'].split('},',1)[-1]
    # Strip the known contextual prefix so Tier 2 city, industry 3D printing etc cannot be mistaken for input.
    prefix=f"For my {case['industry']} in {case['geography']},"
    def amounts(s):
        if s.startswith(prefix):s=s[len(prefix):]
        return [Fraction(t) for t in re.findall(r'(?<![\w.])-?\d+(?:\.\d+)?',s)]
    def financial(u,p,v,f,c):
        profit=u*(p-v)-f
        return {'revenue':u*p,'profit':profit,'contribution':p-v,'break_even_units':0 if f==0 else -(-f//(p-v)) if p>v else None,'runway_months':c/-profit if profit<0 else None}
    def market(b,a,s,t):return {'tam':b*a,'sam':b*a*s/100,'som':b*a*s*t/10000}
    if kind=='numeric':
        n=amounts(q);metric=e['metric']
        if metric in ('revenue','contribution','tam'):
            assert len(n)==2
            x,y=n;out=x*y if metric!='contribution' else x-y
        elif metric=='profit':
            assert len(n)==4
            out=financial(*n,Fraction(0))['profit']
        elif metric=='break_even_units':
            assert len(n)==3
            out=financial(Fraction(0),*n,Fraction(0))['break_even_units']
        elif metric=='runway_months':
            assert len(n)==5
            cash,u,p,v,f=n;out=financial(u,p,v,f,cash)[metric]
        elif metric=='sam':
            assert len(n)==3
            out=market(*n,Fraction(0))[metric]
        elif metric=='som':
            assert len(n)==4
            out=market(*n)[metric]
        else:raise ValueError(metric)
        return [(metric,out,e['value'])]
    if kind=='tool':
        n=amounts(q)
        if e['tool']=='financial_metrics':
            assert len(n)==5;keys=('units','price','variable_cost','fixed_cost','cash');calc=financial(*n)
        else:
            assert len(n)==4;keys=('buyers','annual_spend','serviceable_pct','capture_pct');calc=market(*n)
        assert all(Fraction(e['arguments'][k])==v for k,v in zip(keys,n))
        return [(k,v,e['result'][k]) for k,v in calc.items()]
    if kind=='conversation':
        n=amounts(case['turns'][0]['query']);assert len(n)==5
        out=financial(*n)['profit'];pairs=[('profit_initial',out,e['initial'])]
        if e['status']=='calculated':
            if e.get('revision_pending'):
                s=case['turns'][2]['query'];new=amounts(s);assert len(new)==1
                n[0 if 'monthly units' in s else 1]=new[0]
            pairs.append(('profit_final',financial(*n)['profit'],e['value']))
        return pairs
    return []
def ref_equal(actual,expected,metric):
    if actual is None or expected is None:return actual is None and expected is None
    return abs(Fraction(actual)-Fraction(expected))<=(Fraction(0) if metric=='break_even_units' else Fraction(1,100))
def masked(c):
    q=question(c).casefold()
    for x in (c['industry'],c['geography']):q=q.replace(x.casefold(),' <entity> ')
    return ' '.join(re.sub(r'\d+(?:[.,]\d+)*',' <number> ',q).split())
def template_audit(cases):
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    # A public-only re-fit is a new diagnostic, not a replacement for the original all-split audit.
    prompts=[masked(c) for c in cases]
    mat=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),sublinear_tf=True,dtype=np.float32).fit_transform(prompts)
    flags=set();pairs=0;cats=Counter()
    for start in range(0,len(cases),64):
        for i,line in enumerate(cosine_similarity(mat[start:start+64],mat),start):
            for j in np.flatnonzero(line>=.82):
                j=int(j)
                if j<=i or cases[i]['split']==cases[j]['split']:continue
                pairs+=1;flags.update((i,j));cats[cases[i]['category']+'__'+cases[j]['category']]+=1
    rows=[{'id':cases[i]['id'],'category':cases[i]['category'],'split':cases[i]['split'],'family':cases[i]['family'],'kind':cases[i]['kind'],'action':'quarantine from independent primary score; retain stress-test only pending independent review'} for i in sorted(flags)]
    family_flags={cases[i]['family'] for i in flags}
    eligible=[c for c in cases if c['family'] not in family_flags]
    return {'method':'public-only masked char ngram TFIDF cosine >=.82; flags, not semantic equivalence','public_cases':len(cases),'flagged_cases':len(flags),'flagged_pairs':pairs,'flagged_by_category':dict(Counter(cases[i]['category'] for i in flags)),'flagged_by_split':dict(Counter(cases[i]['split'] for i in flags)),'pair_categories':dict(cats),'flagged_families':len(family_flags),'unflagged_family_cases':len(eligible),'unflagged_family_by_split':dict(Counter(c['split'] for c in eligible)),'not_independent_gold':True},rows
def review_id(model,cid):return sha(('BIB1000-review-v1:'+model+':'+cid).encode())[:20]
def screening(answer,limit):
    # These observable flags are not a subjective evaluator. No unsupported-positive assertion inferred.
    s=answer if isinstance(answer,str) else stable(answer)
    flags=[]
    if not s.strip():flags.append('empty')
    if limit:flags.append('output_limit_reached')
    if re.search(r'https?://|\bdoi:',s,re.I):flags.append('citation_review')
    if re.search(r'\d+(?:\.\d+)?\s*%|[₹$€£]\s*\d',s):flags.append('quantitative_claim_review')
    return ';'.join(flags)
def run(zip_path,baseline,out):
    cases,manifest=read_benchmark();idx={c['id']:c for c in cases};val={k for k,c in idx.items() if c['split']=='validation'}
    assert len(val)==200
    out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        assert z.testzip() is None
        r=json.loads(z.read('BIB1000_raw_results.json'));cfg=json.loads(z.read('run_config.json'));leak=json.loads(z.read('BIB1000_private_leakage.json'))
        csvrows=list(csv.DictReader(io.StringIO(z.read('BIB1000_raw_results.csv').decode())))
    assert cfg==r['metadata'] and cfg['split_sha256']==manifest['split_hashes']['validation']
    assert sha(stable(cfg).encode())==r['run_key'] and set(r['results'])==set(MODELS)
    assert len(csvrows)==len({(x['model'],x['id']) for x in csvrows})==800
    raw={};queue=[];mapping=[];failures=[]
    def add_queue(model,c,answer,limit=False):
        rid=review_id(model,c['id']);mapping.append({'review_id':rid,'configuration':model,'case_id':c['id']})
        queue.append(dict(review_id=rid,category=c['category'],difficulty=c['difficulty'],language=c['language'],question=c['question'],context=c['context'],review_goals=stable(c['expected'].get('review_characteristics',[])),answer=answer if isinstance(answer,str) else stable(answer),flags=screening(answer,limit),**{k:'' for k in DIMS},critical_failure='',reviewer='',comments=''))
    for model,d in r['results'].items():
        answers=d['responses'];assert len(answers)==200 and {a['id'] for a in answers}==val
        stats=Counter();by_kind=defaultdict(Counter)
        for a in answers:
            c=idx[a['id']];assert a['run_key']==r['run_key'] and a['model']==model
            score=raw_contract(c,a['answer']);assert score==a['automated_score']
            kind=c['kind'];by_kind[kind]['total']+=1;stats[score['status']]+=1
            if score['objective'] is None:add_queue(model,c,a['answer'],a.get('limit_reached',False));continue
            by_kind[kind]['passed']+=score['objective'];obj=parse_object(a['answer']);root=score['status']
            if kind=='numeric' and not score['objective'] and obj is not None:
                value_ok='value' in obj and exact_metric(c['expected']['metric'],obj['value'],c['expected']['value'])
                root='numeric_value_correct_status_wrong' if value_ok else 'numeric_value_wrong_or_missing'
            if not score['objective']:failures.append(dict(configuration=model,id=c['id'],category=c['category'],kind=kind,root=root))
        raw[model]={'statuses':dict(stats),'by_kind':dict(by_kind),'objective_passed':stats['pass'],'objective_total':115,'review_only':85,'limit_reached':d['summary']['overall']['limit_reached']}
    receipts=jsonl(baseline/'integrated_answers.jsonl');assert len(receipts)==800 and {a['id'] for a in receipts}==set(idx)
    integ=[x for x in jsonl(baseline/'cases.jsonl') if x['configuration']=='integrated'];assert len(integ)==800
    for a in receipts:
        c=idx[a['id']]
        if c['kind'] in ('advisory','rag','language'):add_queue('integrated',c,a['answer'])
    write_csv(out/'blinded_review.csv',sorted(queue,key=lambda x:x['review_id']))
    write_csv(out/'owner_mapping.csv',mapping)
    write_csv(out/'raw_failure_taxonomy.csv',failures)
    blocks=[];by_metric=Counter();by_missing=Counter();answer_idx={a['id']:a['answer'] for a in receipts}
    for row in integ:
        c=idx[row['id']]
        if row['checks'].get('ready_to_confirm') is not False:continue
        t=next((t for t in answer_idx[row['id']]['tasks'] if t['intent']==c['expected']['intent']),{})
        missing=t.get('missing',[]);issues=t.get('issues',{})
        metric=c['expected'].get('metric','tool');by_metric[metric]+=1;by_missing.update(missing)
        blocks.append({'id':row['id'],'metric':metric,'inputs':stable(t.get('inputs',{})),'missing':stable(missing),'issues':stable(issues),'actual_status':t.get('status','intent_missing')})
    write_csv(out/'integrated_confirmation_failures.csv',blocks)
    refs=[];errors=[]
    for c in cases:
        try:
            for metric,actual,expected in reference(c):
                refs.append({'id':c['id'],'metric':metric,'reference_match':ref_equal(actual,expected,metric)})
        except (ValueError,AssertionError,KeyError,ZeroDivisionError) as exc:errors.append({'id':c['id'],'error':type(exc).__name__})
    write_csv(out/'public_reference_checks.csv',refs)
    div,flags=template_audit(cases);write_csv(out/'public_template_quarantine.csv',flags)
    retrieval=json.loads((baseline/'summary.json').read_text())['retrieval']['per_case']
    # Nonexhaustive original relevance labels must not be treated as all alternatives.
    rel=[]
    for a in retrieval:
        if a['mode']!='normalized':continue
        c=idx[a['id']]
        for rank,sid in enumerate(a['ranked_source_ids'],1):
            rel.append(dict(id=c['id'],question=c['question'],source_id=sid,rank=rank,original_label=sid in a['labeled_source_ids'],relevant='',reviewer='',rationale=''))
    write_csv(out/'retrieval_relevance_review.csv',rel)
    summary={'status':'provisional machine audit; independent human review pending','raw':raw,'raw_score_recomputed':800,'public_integrated_cases':len(integ),'review_queue':{'raw':340,'integrated':len(queue)-340,'total':len(queue),'completed_independent':0,'screen_flags':dict(Counter(f for q in queue for f in q['flags'].split(';') if f))},'confirmation_failures':{'total':len(blocks),'by_metric':dict(by_metric),'missing_field_frequency':dict(by_missing)},'reference_checks':{'cases':len({x['id'] for x in refs}),'values':len(refs),'matched':sum(x['reference_match'] for x in refs),'parse_errors':errors},'diversity':div,'claimed_private_leakage_receipt':leak,'retrieval_pairs_for_review':len(rel),'holdout_read':False,'raw_receipt_sha256':sha(zip_path.read_bytes())}
    write_json(out/'closeout_summary.json',summary)
    return summary
def main():
    p=argparse.ArgumentParser();p.add_argument('--raw-zip',type=Path,required=True);p.add_argument('--baseline',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();print(json.dumps(run(a.raw_zip,a.baseline,a.output),indent=2))
if __name__=='__main__':main()
