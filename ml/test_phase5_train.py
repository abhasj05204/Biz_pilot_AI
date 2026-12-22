from collections import defaultdict
from pathlib import Path
import json
import pytest
from phase5_train import normalize, partition, prepare

def test_unicode_and_punctuation_normalization():
    assert normalize('ＣＡＦÉ — owner, Inc.') == normalize('café owner inc')

def test_partition_keeps_group_and_covers_labels():
    rows=[]
    for label in ('a','b'):
        for i in range(30):
            for _ in range(2):
                rows.append({'industry':label,'india':i%2==0,'group_id':f'{label}-{i}'})
    result=partition(rows)
    assert sum(map(len,result.values()))==len(rows)
    membership=defaultdict(set)
    for split, group in result.items():
        assert {r['industry'] for r in group}=={'a','b'}
        for r in group:
            membership[r['group_id']].add(split)
    assert all(len(splits)==1 for splits in membership.values())

def test_mapping_rejects_ambiguous_native_term(tmp_path: Path):
    with pytest.raises(ValueError,match='Conflicting native taxonomy'):
        prepare(tmp_path,{'a':['Same label'],'b':['same LABEL']})

def test_current_taxonomy_has_thirteen_unique_labels():
    path=Path(__file__).with_name('phase5_taxonomy.json')
    taxonomy=json.loads(path.read_text())
    all_terms=[normalize(t) for ts in taxonomy.values() for t in ts]
    assert len(taxonomy)==13
    assert len(set(all_terms))==len(all_terms)
