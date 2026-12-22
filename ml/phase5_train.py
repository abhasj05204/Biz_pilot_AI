"""Private, reproducible Phase 5 industry benchmark. Never publishes inputs or weights."""
import argparse
import collections
import csv
import hashlib
import json
import re
import unicodedata
from pathlib import Path
import joblib
import numpy as np
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import FeatureUnion, make_pipeline
from sklearn.svm import LinearSVC
from sklearn.naive_bayes import ComplementNB

SEED = 42
CONTACT = re.compile(r'\b[\w.+-]+@[\w.-]+\.[a-z]{2,}|https?://|\bwww\.|(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)', re.I)

def normalize(text):
    return ' '.join(re.findall(r'\w+', unicodedata.normalize('NFKC', text).casefold()))

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_jsonl(path):
    with path.open(encoding='utf8') as f:
        return [json.loads(line) for line in f]

def write_jsonl(path, rows):
    with path.open('w', encoding='utf8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n')

def prepare(source, mapping):
    lookup = {}
    for label, names in mapping.items():
        for name in names:
            key = normalize(name)
            if key in lookup and lookup[key] != label:
                raise ValueError(f'Conflicting native taxonomy label: {name}')
            lookup[key] = label
    rejected = collections.Counter()
    candidates = collections.defaultdict(list)
    seen_entities = set()
    for file in ['india_companies.jsonl', 'international_companies.jsonl']:
        for r in read_jsonl(source / file):
            qid = r['company_id']
            if qid in seen_entities:
                raise ValueError('Repeated input company ID')
            seen_entities.add(qid)
            d = r['description']
            key = normalize(d)
            if len(key.split()) < 4 or len(d) > 400 or CONTACT.search(d):
                rejected['short_or_contact_like'] += 1
                continue
            if re.search(r'\b(fictional|imaginary|hypothetical|fake|not a real)\b', key):
                rejected['fictitious_like'] += 1
                continue
            native = [normalize(x['name']) for x in r['industry_labels']]
            labels = {lookup.get(n) for n in native}
            if len(labels) != 1 or None in labels:
                rejected['unmapped_or_ambiguous_industry'] += 1
                continue
            # Company source is CC0. Phase 2 overlaps are excluded from this fresh run.
            if r['same_entity_in_phase2'] or r['same_description_in_phase2']:
                rejected['phase2_overlap'] += 1
                continue
            label = next(iter(labels))
            exact = any(re.search(r'(?<!\w)' + re.escape(n) + r'(?!\w)', key) for n in native if n)
            candidates[key].append({'description': d, 'industry': label, 'company_id': qid,
               'india': 'India' in r['countries'], 'countries': r['countries'],
               'source_url': r['source_url'], 'native_industries': r['industry_labels'],
               'exact_native_label_present': exact, 'description_key': key})
    rows = []
    for key, group in sorted(candidates.items()):
        if len({r['industry'] for r in group}) != 1:
            rejected['conflicting_normalized_description'] += len(group)
            continue
        # Preserve India evidence in exact-duplicate groups, without double counting.
        group.sort(key=lambda x: (not x['india'], x['company_id']))
        rows.append(group[0])
        rejected['exact_normalized_duplicate'] += len(group)-1
    if len(rows) < 100:
        raise ValueError('Insufficient mapped descriptions')
    # Near-duplicate grouping is used ONLY to partition rows, never as a model feature.
    # Connect all pairs at cosine >= .92 via radius neighbors (not top-k truncation).
    vec = TfidfVectorizer(analyzer='char', ngram_range=(3, 5), min_df=2,
                          dtype=np.float32).fit_transform([r['description_key'] for r in rows])
    parent = list(range(len(rows)))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    def union(a,b):
        a,b = find(a),find(b)
        if a != b:
            parent[max(a,b)] = min(a,b)
    nn = NearestNeighbors(metric='cosine', algorithm='brute', n_jobs=2).fit(vec)
    for start in range(0,len(rows),256):
        neighbors = nn.radius_neighbors(vec[start:start+256], radius=.08, return_distance=False)
        for i, near in enumerate(neighbors, start):
            for j in near:
                union(i, int(j))
    clusters = collections.defaultdict(list)
    for i,r in enumerate(rows):
        clusters[find(i)].append(r)
    kept = []
    for members in clusters.values():
        if len({r['industry'] for r in members}) > 1:
            rejected['conflicting_near_duplicate_group'] += len(members)
            continue
        group_id = hashlib.sha256(min(r['description_key'] for r in members).encode()).hexdigest()
        for r in members:
            r['group_id'] = group_id
            kept.append(r)
    return kept,dict(rejected),len(seen_entities)

def partition(rows):
    groups = [r['group_id'] for r in rows]
    y = [r['industry'] for r in rows]
    geo = [r['industry'] + ('|India' if r['india'] else '|other') for r in rows]
    counts = collections.Counter(geo)
    strata = [key if counts[key]>=10 else label for key,label in zip(geo,y)]
    folds = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED).split(rows,strata,groups))
    test = set(folds[0][1]); val = set(folds[1][1])
    split = {'train': [], 'validation': [], 'test': []}
    for i,r in enumerate(rows):
        split['test' if i in test else 'validation' if i in val else 'train'].append(r)
    sets = [{r['group_id'] for r in xs} for xs in split.values()]
    assert all(not a&b for i,a in enumerate(sets) for b in sets[i+1:])
    assert all(set(r['industry'] for r in xs)==set(y) for xs in split.values())
    return split

def evaluate(model, rows, labels):
    if not rows:
        return None
    true = [r['industry'] for r in rows]
    pred = model.predict([r['description'] for r in rows])
    present = sorted(set(true))
    return {'rows':len(rows),'accuracy':float(accuracy_score(true,pred)),
      'macro_f1':float(f1_score(true,pred,labels=present,average='macro',zero_division=0)),
      'represented_labels':present,
      'report':classification_report(true,pred,labels=labels,output_dict=True,zero_division=0),
      'confusion_matrix':confusion_matrix(true,pred,labels=labels).tolist()}

def features():
    return FeatureUnion([
      ('word',TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True,min_df=2,dtype=np.float32)),
      ('char',TfidfVectorizer(analyzer='char',ngram_range=(3,5),sublinear_tf=True,min_df=2,dtype=np.float32))
    ])

def main():
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args(); a.output.mkdir(parents=True,exist_ok=False)
    taxonomy=Path(__file__).with_name('phase5_taxonomy.json')
    mapping=json.loads(taxonomy.read_text())
    rows,rejected,raw_count=prepare(a.source,mapping)
    split=partition(rows)
    labels=sorted(mapping)
    for name,rs in split.items():
        write_jsonl(a.output/f'{name}.jsonl',rs)
    audit={'input_entities':raw_count,'retained_rows':len(rows),'rejected':rejected,
           'labels':labels,'near_duplicate_threshold':.92,'seed':SEED,
           'split':{k:{'rows':len(v),'india':sum(r['india'] for r in v),
                       'groups':len({r['group_id'] for r in v}),
                       'classes':dict(collections.Counter(r['industry'] for r in v)),
                       'sha256':digest(a.output/f'{k}.jsonl')} for k,v in split.items()},
           'source_sha256':{f.name:digest(f) for f in (a.source/'india_companies.jsonl',a.source/'international_companies.jsonl')},
           'taxonomy_sha256':digest(taxonomy),'data_rights':'CC0 Wikidata structured data; private experimental use only',
           'limitations':['Heuristic mapping; no human-verified individual labels; near-duplicate grouping is heuristic.',
                          'US Census and classification indexes excluded from this company model to avoid native label/version and domain mixing.',
                          'No business outcome or GTM quality labels.']}
    (a.output/'dataset_audit.json').write_text(json.dumps(audit,indent=2))
    print('DATA AUDIT',json.dumps(audit['split']),flush=True)
    train, val, test = [split[k] for k in ('train','validation','test')]
    x=[r['description'] for r in train]; y=[r['industry'] for r in train]
    candidates={
      'majority':make_pipeline(TfidfVectorizer(),DummyClassifier(strategy='most_frequent')),
      'word_logistic':make_pipeline(TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True,min_df=2),
               LogisticRegression(max_iter=1000,class_weight='balanced',random_state=SEED)),
      'word_char_svm':make_pipeline(features(), LinearSVC(class_weight='balanced',random_state=SEED)),
      'word_char_nb':make_pipeline(features(),ComplementNB(alpha=.3))
    }
    val_metrics={}
    for name,model in candidates.items():
        model.fit(x,y)
        m=evaluate(model,val,labels)
        i=evaluate(model,[r for r in val if r['india']],labels)
        val_metrics[name]={'macro_f1':m['macro_f1'],'accuracy':m['accuracy'],
                           'india_macro_f1':i['macro_f1'] if i else None}
        print('VALIDATION',name,val_metrics[name],flush=True)
    # select only with validation, with explicit weight for India.
    selected=max((k for k in candidates if k!='majority'),key=lambda k:.75*val_metrics[k]['macro_f1']+.25*(val_metrics[k]['india_macro_f1'] or 0))
    model=candidates[selected]
    metrics={'selected_model':selected,'selection_rule':'0.75 validation macro F1 + 0.25 India validation macro F1',
       'validation':val_metrics,'test':evaluate(model,test,labels),
       'baseline_test':evaluate(candidates['majority'],test,labels),
       'india_test':evaluate(model,[r for r in test if r['india']],labels),
       'international_test':evaluate(model,[r for r in test if not r['india']],labels),
       'no_exact_native_label_test':evaluate(model,[r for r in test if not r['exact_native_label_present']],labels),
       'train_rows':len(train),'test_rows':len(test),'labels':labels,'sklearn_version':sklearn.__version__,
       'artifact_status':'experimental; do not deploy','external_startup_validation':None}
    cases=Path(__file__).with_name('evaluation')/'startup_cases.csv'
    with cases.open(encoding='utf8') as f:
        external=list(csv.DictReader(f))
    assert not set(normalize(r['description']) for r in external)&set(r['description_key'] for r in rows)
    metrics['external_startup_validation']=evaluate(model,external,labels)
    metrics['external_startup_validation']['note']='Small prior assistant-authored challenge set, not independent real founder data; only seven classes represented.'
    m=metrics['test']; gate={'macro_f1':m['macro_f1']>=.75,'baseline_gain':m['macro_f1']-metrics['baseline_test']['macro_f1']>=.10,
        'per_class_f1':all(m['report'][k]['f1-score']>=.5 for k in labels),'per_class_support':all(m['report'][k]['support']>=20 for k in labels)}
    metrics['provisional_gate']={'checks':gate,'passed':all(gate.values()),'production_approved':False}
    joblib.dump(model,a.output/'industry.joblib',compress=3)
    metrics['model_sha256']=digest(a.output/'industry.joblib')
    (a.output/'metrics.json').write_text(json.dumps(metrics,indent=2))
    print('FINAL',json.dumps({k:metrics[k] for k in ['selected_model','provisional_gate']}),flush=True)
    for key in ['test','india_test','international_test','no_exact_native_label_test','external_startup_validation']:
        print(key,{k:metrics[key][k] for k in ['rows','accuracy','macro_f1']},flush=True)
if __name__=='__main__':main()
