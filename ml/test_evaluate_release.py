import pytest
from evaluate_release import evaluate

def fixture():
    return {'macro_f1':.85,'baseline_macro_f1':.3,'labels':['food','software'],'test_rows':50,
            'report':{'food':{'f1-score':.8,'support':25},'software':{'f1-score':.9,'support':25}}}

def test_pass():
    assert evaluate(fixture())['passed']

def test_weak_class():
    m=fixture()
    m['report']['food']['f1-score']=.2
    assert not evaluate(m)['passed']

def test_support():
    m=fixture()
    m['report']['food']['support']=2
    assert not evaluate(m)['passed']

def test_invalid_score():
    m=fixture()
    m['macro_f1']=float('nan')
    with pytest.raises(ValueError): evaluate(m)

def test_baseline_gain():
    m=fixture()
    m['baseline_macro_f1']=.82
    assert not evaluate(m)['passed']
