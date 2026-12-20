"""Prepare a candidate CSV from a manually exported Wikidata query result."""
import argparse
import csv
import json
import re
from collections import defaultdict, Counter
from pathlib import Path

def prepare(source, mapping, output):
    groups=defaultdict(set)
    with source.open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            company=row['company'].rsplit('/',1)[-1]
            industry=row['industry'].rsplit('/',1)[-1]
            description=' '.join(row['description'].split())
            if re.fullmatch(r'Q[1-9][0-9]*',company) and description and industry in mapping:
                groups[company].add((description,mapping[industry]))
    candidates=[]
    for company,values in sorted(groups.items()):
        if len(values)==1:
            description,label=next(iter(values))
            candidates.append((description,label,company))
    counts=Counter(d.casefold() for d,_,_ in candidates)
    rows=[r for r in candidates if counts[r[0].casefold()]==1]
    with output.open('x',encoding='utf-8',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['description','industry','group_id'])
        writer.writerows(rows)
    return {'mapped_companies':len(groups),'ambiguous_companies':len(groups)-len(candidates),
            'duplicate_descriptions_removed':len(candidates)-len(rows),'rows':len(rows),
            'class_counts':dict(Counter(r[1] for r in rows))}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('mapping',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    print(json.dumps(prepare(a.source,json.loads(a.mapping.read_text(encoding='utf-8')),a.output),indent=2))
