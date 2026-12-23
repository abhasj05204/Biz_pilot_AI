"""Reproducible public-source acquisition. Save immutable responses in a local raw directory."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import json
from pathlib import Path
import time
from urllib.request import urlopen, Request

CATALOG = json.loads(Path(__file__).with_name('catalog.json').read_text())
UA = 'BizPilot academic dataset collection (contact: https://github.com/abhasj05204/Biz_pilot_AI)'


def jobs():
    countries = ';'.join(CATALOG['countries'])
    base = 'https://api.worldbank.org/v2/'
    for group, indicators in CATALOG['indicators'].items():
        for code in indicators:
            yield ('wdi_'+code+'.json', f'{base}country/{countries}/indicator/{code}?source=2&date={CATALOG["start_year"]}:{CATALOG["end_year"]}&format=json&per_page=1000&footnote=y')
            yield ('meta_'+code+'.json', f'{base}indicator/{code}?format=json&source=2')
    for name,cik in CATALOG['companies'].items():
        yield (name+'.json',f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json')
    for name in ('retail','bank','shoppers','wholesale','msme'):
        yield (name+('.pdf' if name=='msme' else '.zip'),CATALOG[name])


def validate(name,data):
    if name.endswith('.json'):
        parsed=json.loads(data)
        if name.startswith(('meta_','wdi_')):
            if not isinstance(parsed,list) or len(parsed)!=2 or not isinstance(parsed[1],list):
                raise ValueError('Unexpected World Bank response')
        elif 'facts' not in parsed:
            raise ValueError('Unexpected SEC response')
    if name.endswith('.zip') and not data.startswith(b'PK'):
        raise ValueError('Invalid ZIP')
    if name.endswith('.pdf') and not data.startswith(b'%PDF'):
        raise ValueError('Invalid PDF')


def fetch(job, directory):
    name,url=job
    target=directory/name
    for attempt in range(3):
        try:
            if not target.exists():
                with urlopen(Request(url,headers={'User-Agent':UA,'Accept':'*/*'}),timeout=50) as r:
                    data=r.read(100_000_001)
                if len(data)>100_000_000:
                    raise ValueError('Response oversized')
                validate(name,data)
                target.write_bytes(data)
            data=target.read_bytes()
            validate(name,data)
            return {'file':name,'url':url,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'status':'downloaded'}
        except Exception as exc:
            if attempt==2:
                return {'file':name,'url':url,'status':'failed','error':str(exc)}
            time.sleep(2**attempt)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    a=p.parse_args()
    a.directory.mkdir(parents=True,exist_ok=True)
    results=[]
    # Respect SEC request rate. Use separate sequential company downloads.
    all_jobs=list(jobs())
    wb=[x for x in all_jobs if x[0].startswith(('wdi_','meta_'))]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for r in pool.map(lambda j:fetch(j,a.directory),wb):
            results.append(r)
            print(r['file'],r['status'],flush=True)
    for j in all_jobs:
        if j not in wb:
            r=fetch(j,a.directory)
            results.append(r)
            print(r['file'],r['status'],flush=True)
            time.sleep(.25)
    (a.directory/'receipt.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':
    main()
