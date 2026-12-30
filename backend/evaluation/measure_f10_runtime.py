"""Small, disposable local API load smoke. Never run against production.
Requires an isolated unauthenticated development API and disposable PostgreSQL.
Reports measured latency and errors, not a production capacity claim."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json, math, sys
from time import perf_counter
from urllib.parse import urlparse
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'tests'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_plans import payload

def measure(base):
    if urlparse(base).hostname not in ('127.0.0.1','localhost','::1'):
        raise ValueError('Loopback API only')
    base=base.rstrip('/')
    with httpx.Client(base_url=base, timeout=30) as client:
        ready=client.get('/ready')
        ready.raise_for_status()
        mode=client.get('/api/v1/auth/mode')
        mode.raise_for_status()
        if mode.json()['required']:
            raise ValueError('Use an isolated development API, not account mode.')
        saved=client.post('/api/v1/saved-plans',json=payload())
        saved.raise_for_status()
        snap=saved.json()
        path='/api/v1/saved-plans/'+snap['id']
        try:
            preview=client.post(path+'/report',json={'report_type':'financial'})
            preview.raise_for_status()
            expected_id=preview.json()['report_id']
            def finance(i):
                n=100+i
                result=client.post('/api/v1/guarded/calculate',json={'tool':'financial_metrics','arguments':{'units':n,'price':'100','variable_cost':'30','fixed_cost':'1000','cash':'10000'}})
                return result.status_code==200 and result.json()['profit']==f'{n*70-1000}.00'
            def report(i):
                result=client.post(path+'/report/pdf',json={'report_type':'financial'})
                return result.status_code==200 and result.headers.get('x-bizpilot-report-id')==expected_id and result.content.startswith(b'%PDF')
            def invalid(i):
                result=client.post('/api/v1/guarded/calculate',json={'tool':'financial_metrics','arguments':{'units':-i-1,'price':'100','variable_cost':'30','fixed_cost':'1000','cash':'10000'}})
                return result.status_code==422
            def batch(name,n,workers,fn):
                def run(i):
                    t=perf_counter()
                    try: ok=bool(fn(i))
                    except (httpx.HTTPError,ValueError,KeyError): ok=False
                    return (ok,(perf_counter()-t)*1000)
                start=perf_counter()
                with ThreadPoolExecutor(workers) as pool: results=list(pool.map(run,range(n)))
                wall=perf_counter()-start
                lat=sorted(t for _,t in results)
                return {'name':name,'requests':n,'workers':workers,'passed':sum(ok for ok,_ in results),
                        'p50_ms':round(lat[math.ceil(n*.5)-1],2),'p95_ms':round(lat[math.ceil(n*.95)-1],2),
                        'max_ms':round(lat[-1],2),'wall_seconds':round(wall,3)}
            batches=[batch('calculator',80,8,finance),batch('saved PDF',8,4,report),batch('invalid input',12,4,invalid)]
            return {'scope':'Local loopback HTTP, disposable database, no LLM', 'batches':batches,
                    'requests':sum(b['requests'] for b in batches),'passed':sum(b['passed'] for b in batches)}
        finally:
            client.delete(path).raise_for_status()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--base',default='http://127.0.0.1:8000')
    args=parser.parse_args()
    result=measure(args.base)
    print(json.dumps(result,indent=2))
    if result['passed']!=result['requests']: sys.exit(1)
