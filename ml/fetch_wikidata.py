"""Download candidate records locally; never overwrite existing data."""
import argparse
import csv
import hashlib
import io
import json
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ENDPOINT='https://query.wikidata.org/sparql'
MAX_BYTES=20*1024*1024

def normalize(raw):
    if not raw.lstrip(b'\xef\xbb\xbf \t\r\n').startswith(b'<'):
        return raw
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
        raise ValueError('Unsafe XML declaration')
    ns={'s':'http://www.w3.org/2005/sparql-results#'}
    root=ET.fromstring(raw)
    if root.tag!='{'+ns['s']+'}sparql':
        raise ValueError('Unexpected XML response')
    fields=[v.attrib['name'] for v in root.findall('s:head/s:variable',ns)]
    output=io.StringIO(newline='')
    writer=csv.DictWriter(output,fieldnames=fields)
    writer.writeheader()
    for result in root.findall('s:results/s:result',ns):
        row={}
        for binding in result.findall('s:binding',ns):
            if len(binding):
                row[binding.attrib['name']]=binding[0].text or ''
        writer.writerow(row)
    return output.getvalue().encode('utf-8')

def validate(raw):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if not {'company','description','industry'} <= set(reader.fieldnames or []):
        raise ValueError('Unexpected CSV schema')
    count=sum(1 for _ in reader)
    if not count:
        raise ValueError('Empty query result')
    return count

def fetch(query_path, output, contact):
    if output.exists() or output.with_suffix('.metadata.json').exists():
        raise FileExistsError('Choose a new output path')
    query=query_path.read_text(encoding='utf-8')
    req=Request(ENDPOINT+'?'+urlencode({'query':query,'format':'csv'}),
        headers={'Accept':'text/csv','User-Agent':'BizPilotAcademic/1.0 ('+contact+')'})
    with urlopen(req,timeout=90) as response:
        raw=response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError('Response exceeds size limit')
    response_sha256=hashlib.sha256(raw).hexdigest()
    raw=normalize(raw)
    count=validate(raw)
    metadata={'source':ENDPOINT,'license':'CC0','retrieved_at':datetime.now(timezone.utc).isoformat(),
              'response_sha256':response_sha256,'rows':count,'sha256':hashlib.sha256(raw).hexdigest(),
              'query_sha256':hashlib.sha256(query.encode()).hexdigest(),'reviewed':False}
    with output.open('xb') as f:
        f.write(raw)
    with output.with_suffix('.metadata.json').open('x',encoding='utf-8') as f:
        json.dump(metadata,f,indent=2)
    return metadata

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    p.add_argument('--contact',required=True,help='Valid project contact URL or email')
    p.add_argument('--query',type=Path,default=Path(__file__).with_name('wikidata_companies.rq'))
    a=p.parse_args()
    print(json.dumps(fetch(a.query,a.output,a.contact),indent=2))
