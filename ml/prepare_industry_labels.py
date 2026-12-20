"""Prepare exploratory company descriptions using explicit industry label mappings."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
import re

def prepare(source, mapping, output, min_words=4, min_class=100):
    groups=defaultdict(set)
    with source.open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            group=row['company'].rsplit('/',1)[-1]
            label=mapping.get(row['industryLabel'].strip().casefold())
            description=' '.join(row['description'].split())
            if label and re.fullmatch(r'Q[1-9][0-9]*',group) and len(description.split())>=min_words:
                groups[group].add((description,label))
    rows=[(d,l,g) for g,items in sorted(groups.items()) if len(items)==1 for d,l in items]
    counts=Counter(d.casefold() for d,_,_ in rows)
    rows=[r for r in rows if counts[r[0].casefold()]==1]
    counts=Counter(l for _,l,_ in rows)
    rows=[r for r in rows if counts[r[1]]>=min_class]
    if len({r[1] for r in rows})<2:
        raise ValueError('Insufficient mapped classes')
    with output.open('x',encoding='utf-8',newline='') as f:
        w=csv.writer(f)
        w.writerow(['description','industry','group_id'])
        w.writerows(rows)
    return {'rows':len(rows),'class_counts':dict(Counter(r[1] for r in rows)),'ambiguous_groups':sum(len(v)>1 for v in groups.values())}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('mapping',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    print(json.dumps(prepare(a.source,json.loads(a.mapping.read_text(encoding='utf-8')),a.output),indent=2))
