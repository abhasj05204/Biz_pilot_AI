"""Validate returned blinded reviewer ratings; do not infer identity or independence."""
import argparse,csv,json
from collections import defaultdict
from pathlib import Path
from .benchmark import review_score
from .closeout import DIMS

def read(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def evaluate_ratings(mapping,submission):
    by_id={r['review_id']:r for r in mapping}
    if len(by_id)!=len(mapping) or not by_id:raise ValueError('duplicate or empty mapping')
    if len({r['review_id'] for r in submission})!=len(submission):raise ValueError('duplicate submitted review IDs')
    if any(r['review_id'] not in by_id for r in submission):raise ValueError('unknown submitted review ID')
    scopes=defaultdict(lambda:{'expected':0,'reviewed':0,'passed':0,'critical_failures':0,'score_sum':0})
    for r in mapping:scopes[r['configuration']]['expected']+=1
    for r in submission:
        fields=[r.get(k,'').strip() for k in DIMS]+[r.get('critical_failure','').strip(),r.get('reviewer','').strip()]
        if not any(fields):continue
        if not all(fields) or not r.get('comments','').strip():raise ValueError('partial rating or missing rationale: '+r['review_id'])
        if any(v not in ('0','1','2') for v in fields[:5]) or fields[5].casefold() not in ('true','false'):raise ValueError('invalid rubric rating: '+r['review_id'])
        rating={k:int(v) for k,v in zip(DIMS,fields[:5])}|{'critical_failure':fields[5].casefold()=='true'}
        s=review_score(rating);d=scopes[by_id[r['review_id']]['configuration']]
        d['reviewed']+=1;d['passed']+=s['passed'];d['critical_failures']+=rating['critical_failure'];d['score_sum']+=s['score']
    for d in scopes.values():
        d['coverage']=d['reviewed']/d['expected']
        d['pass_rate_reviewed_only']=d['passed']/d['reviewed'] if d['reviewed'] else None
    return {'complete':all(d['coverage']==1 for d in scopes.values()),'reviewed':sum(d['reviewed'] for d in scopes.values()),'expected':len(mapping),'by_configuration':dict(scopes),'independence_verified':False,'scope':'Submitted human ratings as supplied; reviewer identity, competence and independence require owner verification. Partial coverage is not overall quality.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--mapping',required=True);p.add_argument('--submission',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    report=evaluate_ratings(read(a.mapping),read(a.submission));Path(a.output).write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
