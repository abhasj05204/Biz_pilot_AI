"""Evaluate a training metrics report; never load untrusted serialized models."""
import argparse
import json
import math
from pathlib import Path

def evaluate(metrics, min_f1=.75, min_gain=.10, min_class_f1=.50, min_support=20):
    checks = {}
    def score(value):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not 0<=value<=1:
            raise ValueError('Invalid score')
        return value
    f1=score(metrics['macro_f1'])
    baseline=score(metrics['baseline_macro_f1'])
    labels=metrics['labels']
    if not isinstance(labels,list) or len(labels)<2 or len(set(labels))!=len(labels):
        raise ValueError('Invalid labels')
    checks['macro_f1']=f1>=min_f1
    checks['baseline_gain']=f1-baseline>=min_gain
    classes={}
    for label in labels:
        row=metrics['report'][label]
        support=row['support']
        if isinstance(support,bool) or not isinstance(support,(int,float)) or not math.isfinite(support) or support<0 or int(support)!=support:
            raise ValueError('Invalid support')
        classes[label]={'f1':score(row['f1-score']),'support':support}
    checks['class_f1']=all(r['f1']>=min_class_f1 for r in classes.values())
    checks['class_support']=all(r['support']>=min_support for r in classes.values())
    checks['support_reconciles']=sum(r['support'] for r in classes.values())==metrics['test_rows']
    return {'passed':all(checks.values()),'checks':checks,'classes':classes,
            'thresholds':{'macro_f1':min_f1,'baseline_gain':min_gain,'class_f1':min_class_f1,'class_support':min_support},
            'limitations':['Provisional project thresholds, not proof of production readiness.',
                           'Dataset rights, provenance, leakage and external validation require separate review.']}

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('metrics',type=Path)
    args=parser.parse_args()
    result=evaluate(json.loads(args.metrics.read_text(encoding='utf-8')))
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['passed'] else 1)
