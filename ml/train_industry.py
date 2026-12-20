"""Train only on a reviewed CSV with description, industry and group_id columns."""
import argparse
import csv
import json
from pathlib import Path
import joblib
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold
from audit_dataset import audit
from sklearn.metrics import classification_report, f1_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline

def train(csv_path: Path, output: Path):
    quality = audit(csv_path)
    if any(quality[k] for k in ("missing_rows", "duplicate_rows", "conflicting_labels", "cross_group_duplicates")):
        raise ValueError("Dataset audit failed; resolve missing values and duplicates")
    with csv_path.open(encoding='utf-8-sig',newline='') as f:
        rows = list(csv.DictReader(f))
    if not rows or not {'description','industry','group_id'} <= rows[0].keys():
        raise ValueError('Required columns: description, industry, group_id')
    if any(not all((r.get(k) or '').strip() for k in ('description','industry','group_id')) for r in rows):
        raise ValueError('Missing required values')
    x = [r['description'].strip() for r in rows]
    y = [r['industry'].strip() for r in rows]
    groups = [r['group_id'].strip() for r in rows]
    seen = {}
    for description,group in zip(x,groups):
        normalized = ' '.join(description.casefold().split())
        if normalized in seen and seen[normalized] != group:
            raise ValueError('Duplicate descriptions must share a group')
        seen[normalized] = group
    train_idx,test_idx = next(GroupShuffleSplit(n_splits=1,test_size=.2,random_state=42).split(x,y,groups))
    xt,yt = [x[i] for i in train_idx],[y[i] for i in train_idx]
    xv,yv = [x[i] for i in test_idx],[y[i] for i in test_idx]
    if len(set(yt)) < 2 or set(yt) != set(yv):
        raise ValueError('Both splits must cover all classes; review dataset grouping')
    model = make_pipeline(TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True),LogisticRegression(max_iter=1000,class_weight='balanced',random_state=42))
    baseline = DummyClassifier(strategy='most_frequent')
    baseline.fit([[0]]*len(yt),yt)
    train_groups = [groups[i] for i in train_idx]
    folds = list(StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=42).split(xt, yt, train_groups))
    candidates = {
        "logistic_regression": model,
        "linear_svm": make_pipeline(TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True), LinearSVC(class_weight="balanced",random_state=42)),
    }
    scores = {}
    for name, candidate in candidates.items():
        values = []
        for a,b in folds:
            ya, yb = [yt[i] for i in a], [yt[i] for i in b]
            if set(ya) != set(yt) or set(yb) != set(yt):
                raise ValueError("Insufficient groups per class for validation")
            candidate.fit([xt[i] for i in a], ya)
            values.append(f1_score(yb,candidate.predict([xt[i] for i in b]),average="macro",zero_division=0))
        scores[name] = sum(values)/len(values)
    selected = max(scores, key=scores.get)
    model = candidates[selected]
    model.fit(xt,yt)
    predictions = model.predict(xv)
    metrics = {'train_rows':len(yt),'test_rows':len(yv),'macro_f1':f1_score(yv,predictions,average='macro',zero_division=0),'baseline_macro_f1':f1_score(yv,baseline.predict([[0]]*len(yv)),average='macro',zero_division=0),'report':classification_report(yv,predictions,output_dict=True,zero_division=0)}
    metrics.update({"selected_model": selected, "validation_macro_f1": scores,
                    "dataset_sha256": quality["sha256"], "labels": sorted(set(y)),
                    "confusion_matrix": confusion_matrix(yv,predictions,labels=sorted(set(y))).tolist()})
    output.mkdir(parents=True,exist_ok=True)
    joblib.dump(model,output/'industry.joblib')
    (output/'metrics.json').write_text(json.dumps(metrics,indent=2),encoding='utf-8')
    return metrics

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('csv',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    print(json.dumps(train(args.csv,args.output),indent=2))
