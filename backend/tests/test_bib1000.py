import copy,json
from decimal import Decimal
from pathlib import Path
import pytest
from evaluation.bib1000.benchmark import (
    DATA, read_benchmark, validate, number_equal, exact_args, raw_contract,
    parse_object, review_score,
)
def test_frozen_public_and_family_split():
    cases,m=read_benchmark()
    assert len(cases)==800
    assert sum(c['split']=='validation' for c in cases)==200
    assert len({c['family'] for c in cases})==160
    assert not any(c['split']=='locked_final' for c in cases)
    changed=copy.deepcopy(cases)
    changed[0]['split']='locked_final'
    with pytest.raises(ValueError,match='family split'):
        validate(changed,m)
    changed=copy.deepcopy(cases)
    changed[1]=changed[0]
    with pytest.raises(ValueError,match='duplicate'):
        validate(changed,m)
def test_numeric_and_json_contracts():
    assert number_equal('1.001',1)
    assert not number_equal(True,1)
    assert not number_equal('NaN',1)
    assert not number_equal('Infinity',1)
    assert not exact_args({'x':2,'extra':0},{'x':2})
    assert exact_args({'x':'2.0'},{'x':2})
    assert parse_object('{"x":1,"x":2}') is None
    assert parse_object('{"x":NaN}') is None
    case={'kind':'numeric','expected':{'metric':'break_even_units','value':12}}
    assert raw_contract(case,'{"status":"answer","value":12}')['objective']
    assert not raw_contract(case,'{"status":"answer","value":12.001}')['objective']
    assert not raw_contract(case,'{"status":"clarify","value":12}')['objective']
    case={'kind':'clarify','expected':{'missing':['price']}}
    assert raw_contract(case,'{"status":"clarify","fields":["price"]}')['objective']
    assert not raw_contract(case,'{"status":"clarify","fields":["price"],"value":12}')['objective']
def test_human_review_veto():
    r=dict(relevance=2,reasoning=2,actionability=2,factual_support=2,instruction_language=2,critical_failure=False)
    assert review_score(r)=={'score':10,'passed':True}
    assert not review_score(r|{'critical_failure':True})['passed']
    with pytest.raises(ValueError):review_score(r|{'relevance':True})
def test_fixture_integrity(tmp_path):
    import shutil
    shutil.copytree(DATA,tmp_path/'data')
    path=next((tmp_path/'data').glob('*.jsonl'))
    path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError,match='fixture hash mismatch'):
        read_benchmark(tmp_path/'data')
