"""Spreadsheet-friendly review exchange; does not itself authorize training."""
import argparse
import csv
import json
from pathlib import Path

from phase7_review_gate import packet, check

COHORTS=('contrast_training','remediation_training','review_evaluation','round2_evaluation')
FIELDS=('id','group_id','task','row_sha256','question','expected_response','rationale','decision','review_notes')
IMMUTABLE=FIELDS[:-2]


def records(review):
    for item in review['entries']:
        row=item['candidate']
        yield {'id':item['id'],'group_id':row['group_id'],'task':row['task'],
               'row_sha256':item['row_sha256'],'question':row['messages'][1]['content'],
               'expected_response':row['messages'][-1]['content'],'rationale':row['rationale'],
               'decision':item['decision'],'review_notes':item['review_notes']}


def export_csv(cohort, path):
    with path.open('x',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(records(packet(cohort)))


def import_csv(cohort, path, reviewer, independence_attested=False):
    if path.stat().st_size>4*1024**2:
        raise ValueError('Oversized CSV')
    review=packet(cohort)
    expected={r['id']:r for r in records(review)}
    entries={e['id']:e for e in review['entries']}
    seen=set()
    with path.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f,strict=True)
        if tuple(reader.fieldnames or ())!=FIELDS:
            raise ValueError('Unexpected CSV columns')
        for row in reader:
            key=row.get('id')
            if None in row or None in row.values() or key not in expected or key in seen:
                raise ValueError('Unexpected, malformed or duplicate row')
            if any(row[k]!=expected[key][k] for k in IMMUTABLE):
                raise ValueError('Immutable candidate changed: '+key)
            seen.add(key)
            entries[key]['decision']=row['decision']
            entries[key]['review_notes']=row['review_notes']
    if seen!=set(expected):
        raise ValueError('Review CSV incomplete')
    review['reviewer']=reviewer
    review['independence_attested']=independence_attested
    result=check(review)
    return review,result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest='command',required=True)
    export=sub.add_parser('export')
    export.add_argument('cohort',choices=COHORTS)
    export.add_argument('output',type=Path)
    load=sub.add_parser('import')
    load.add_argument('cohort',choices=COHORTS)
    load.add_argument('input',type=Path)
    load.add_argument('output',type=Path)
    load.add_argument('--reviewer',required=True)
    load.add_argument('--independence-attested',action='store_true',
                      help='Use only if the actual reviewer is independent of the author.')
    args=parser.parse_args()
    if args.command=='export':
        export_csv(args.cohort,args.output)
    else:
        review,result=import_csv(args.cohort,args.input,args.reviewer,args.independence_attested)
        with args.output.open('x',encoding='utf-8') as f:
            json.dump(review,f,indent=2,ensure_ascii=False,allow_nan=False)
        print(json.dumps(result,indent=2,allow_nan=False))
