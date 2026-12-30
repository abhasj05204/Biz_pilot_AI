from fractions import Fraction
import pytest
from evaluation.bib1000.benchmark import read_benchmark
from evaluation.bib1000.closeout import reference,ref_equal,masked,screening,review_id

def test_all_public_reference_values_independent():
    rows,_=read_benchmark()
    seen=0
    for c in rows:
        for metric,actual,expected in reference(c):
            assert ref_equal(actual,expected,metric),c['id']
            seen+=1
    assert seen==409

def test_reference_rounding_and_undefined():
    assert ref_equal(Fraction(100,3),'33.33','profit')
    assert not ref_equal(Fraction(100,3),'33.30','profit')
    assert not ref_equal(Fraction(11),'11.01','break_even_units')
    assert ref_equal(None,None,'runway_months')
    assert not ref_equal(None,0,'runway_months')

def test_review_flags_are_not_scores():
    assert screening('A pilot costs ₹100 and may convert 5% of users.',True)=='output_limit_reached;quantitative_claim_review'
    assert screening('Consider running a small pilot.',False)==''
    assert review_id('V1','example')!=review_id('V2','example')

def test_family_mask_preserves_task_shape():
    c={'question':'For a clinic in Delhi sell 20 units for ₹400','industry':'clinic','geography':'Delhi'}
    assert masked(c)=='for a <entity> in <entity> sell <number> units for ₹ <number>'
