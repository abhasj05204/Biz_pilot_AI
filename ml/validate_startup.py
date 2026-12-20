"""Evaluate a trusted locally trained classifier on separately labeled startup ideas."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import joblib
from sklearn.metrics import classification_report, confusion_matrix, f1_score, accuracy_score

def evaluate(model, cases, training):
    labels=list(model.classes_)
    normalize=lambda s:' '.join(s.casefold().split())
    seen={normalize(r['description']) for r in training}
    if not cases:
        raise ValueError('Empty validation set')
    texts=[]; expected=[]
    for row in cases:
        text=row['description'].strip()
        label=row['industry'].strip()
        key=normalize(text)
        if not key or key in seen or label not in labels:
            raise ValueError('Duplicate, training overlap, empty description or unknown label')
        seen.add(key)
        texts.append(text); expected.append(label)
    if set(expected)!=set(labels):
        raise ValueError('Validation must cover all trained classes')
    predictions=model.predict(texts)
    return {'rows':len(texts),'labels':labels,'accuracy':accuracy_score(expected,predictions),
            'macro_f1':f1_score(expected,predictions,labels=labels,average='macro',zero_division=0),
            'report':classification_report(expected,predictions,labels=labels,output_dict=True,zero_division=0),
            'confusion_matrix':confusion_matrix(expected,predictions,labels=labels).tolist()}

def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('model',type=Path)
    p.add_argument('training_csv',type=Path)
    p.add_argument('validation_csv',type=Path)
    p.add_argument('--trusted-local-model',action='store_true',required=True)
    a=p.parse_args()
    result=evaluate(joblib.load(a.model),read(a.validation_csv),read(a.training_csv))
    result['sha256']={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in [('model',a.model),('training',a.training_csv),('validation',a.validation_csv)]}
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    main()
