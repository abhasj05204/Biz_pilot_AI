"""Dependency-free tests for original scenario exercise splits and strict scoring."""
import unittest
from phase6_strategy_cases import cases, score_strategy

class TestStrategyCases(unittest.TestCase):
    def test_splits_and_reference_rubric(self):
        rows=cases()
        self.assertEqual(len(rows),104)
        self.assertEqual(len({r['scenario'].casefold() for r in rows}),104)
        self.assertEqual(sum(r['split']=='train' for r in rows),64)
        self.assertEqual(sum(r['split']=='validation' for r in rows),16)
        test=[r for r in rows if r['split']=='test']
        self.assertEqual(len(test),24)
        self.assertTrue(all(r['synthetic_scenario'] for r in rows))
        self.assertTrue(all(score_strategy(r['messages'][-1]['content'],r)['rubric_pass'] for r in test))
    def test_rejects_unstructured_and_fabricated_numerical_claim(self):
        r=next(r for r in cases() if r['split']=='test')
        self.assertFalse(score_strategy('not JSON',r)['schema'])
        import json
        x=json.loads(r['messages'][-1]['content'])
        x['action']+=' Guaranteed ₹123 revenue.'
        self.assertFalse(score_strategy(json.dumps(x),r)['rubric_pass'])
