"""Export a private user-authorized dataset for the GPU runner, not publication.

The existing review corpus is NOT generally approved for external providers.
Only the specifically reviewed CC BY 4.0 edition's author-prose text is
exported after an explicit authorization flag, with original attribution.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import zipfile
from phase6_gpu_qlora import sha,load_bundle
from phase6_strategy_cases import cases
import tempfile
import hashlib

BOOK_SHA='7de38bbf286b480a3c5fe36a05c76a7fb6d82d07ec523b39681bc30dc591fb93'
DOI='https://doi.org/10.1007/978-3-030-78935-0'

def export(industry,corpus,output):
    audit=json.loads((industry/'dataset_audit.json').read_text())
    labels=audit['labels']
    data={s:[] for s in ('train','validation','test')}
    for split in data:
        path=industry/(split+'.jsonl')
        if sha(path)!=audit['split'][split]['sha256']:
            raise ValueError('Company source checksum mismatch')
        for line in path.read_text().splitlines():
            r=json.loads(line)
            message='Classify the business into exactly one of these industry categories: '+ '; '.join(labels)+'. Reply with the category only.\nBusiness: '+r['description']
            data[split].append(dict(id=r['company_id'],group_id=r['group_id'],industry=r['industry'],
                india=r['india'],source_url=r['source_url'],split=split,task='industry',
                messages=[{'role':'user','content':message},{'role':'assistant','content':r['industry']}]))
    docs=json.loads((corpus/'manifest.json').read_text())['documents']
    docs=sorted([d for d in docs if d['license']=='CC-BY-4.0' and d['url']==DOI
        and d['source_sha256']==BOOK_SHA and d['approved_for_use']],key=lambda d:d['page'])
    if len(docs)!=72:raise ValueError('Expected exactly the reviewed 72 author-prose pages')
    for i,d in enumerate(docs):
        path=corpus/d['path']
        if sha(path)!=d['sha256']:raise ValueError('Reviewed book page checksum mismatch')
        split='validation' if i//6 in (2,8) else 'test' if i//6 in (5,10) else 'train'
        data[split].append(dict(id=d['source_id'],page=d['page'],sha256=d['sha256'],
            split=split,task='book',text=path.read_text()))
    for r in cases():
        row=dict(r,task='strategy')
        if r['split']!='test':row.pop('rubric',None)
        data[r['split']].append(row)
    manifest={
        'purpose':'user-authorized private GPU fine-tuning; no public release. All author-prose pages from CC BY 4.0 book; all real company descriptions CC0; scenario exercises authored hypothetical.',
        'book_attribution':{
            'title':'Entrepreneurial Strategy: Starting, Managing, and Scaling New Ventures (2021)',
            'authors':'Dean A. Shepherd and Holger Patzelt','publisher':'Palgrave Macmillan','doi':DOI,
            'license':'https://creativecommons.org/licenses/by/4.0/',
            'changes':'Selected author-prose pages and normalized whitespace; no endorsement. No held books, images, references, or interview excerpts.'},
        'company_source':'Wikidata CC0, Phase 5 verified group-disjoint partitions; heuristic industry labels',
        'strategy_source':'Original source-grounded hypothetical exercises, not real founder outcomes.',
        'splits':{}}
    with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for split,rows in data.items():
            blob=''.join(json.dumps(row,ensure_ascii=False,sort_keys=True)+'\n' for row in rows).encode()
            manifest['splits'][split]={'sha256':hashlib.sha256(blob).hexdigest(),'rows':len(rows),
                'tasks':dict(Counter(r['task'] for r in rows))}
            z.writestr(split+'.jsonl',blob)
        z.writestr('manifest.json',json.dumps(manifest,indent=2))
    with tempfile.TemporaryDirectory() as tmp:
        load_bundle(output,Path(tmp)/'inputs')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('industry',type=Path);p.add_argument('corpus',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--authorized-private-gpu',action='store_true',required=True,
        help='Confirm permission for private transfer of this specific reviewed licensed subset.')
    a=p.parse_args()
    export(a.industry,a.corpus,a.output)
