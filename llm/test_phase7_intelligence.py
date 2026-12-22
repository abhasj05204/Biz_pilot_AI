import copy
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import sys
import tempfile
import unittest

from phase7_intelligence_cases import (audit, canonical, cases, computed_summary,
    export, finance_args, interpretation, score, strict_load, valid_contract)
from phase7_profiles import PROFILES
from phase7_rag_eval import evaluate, run, ROOT
from app.retrieval import Document, LexicalIndex, chunk_document
try:
    from app.finance import FinancialInputs, project
    from app.scenarios import ScenarioInput, compare_scenarios
    from app.strategy import StrategyInput, recommend
    HAS_BACKEND = True
except ImportError:
    HAS_BACKEND = False


class DatasetTests(unittest.TestCase):
    def setUp(self):
        self.rows = list(cases())

    def test_distribution(self):
        r = audit(self.rows)
        self.assertEqual(r['rows'], 300)
        self.assertEqual(r['unique_prompt_hashes'], 300)
        self.assertEqual(r['groups'], 30)
        self.assertEqual([r['split_counts'][s]['rows'] for s in ('train','validation','devtest')],[200,50,50])
        self.assertFalse(r['training_approved'])

    def test_determinism(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/'a',Path(tmp)/'b'
            self.assertEqual(export(a),export(b))
            for file in a.iterdir():
                self.assertEqual(file.read_bytes(),(b/file.name).read_bytes())

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            audit(self.rows+[self.rows[0]])

    def test_leakage(self):
        self.rows[0]['split']='validation'
        with self.assertRaisesRegex(ValueError,'leakage'):
            audit(self.rows)

    def test_incomplete(self):
        with self.assertRaisesRegex(ValueError,'Incomplete'):
            audit(self.rows[1:])

    def test_unreviewed_approval(self):
        self.rows[0]['approved_for_training']=True
        with self.assertRaises(ValueError):
            audit(self.rows)

    def test_contract(self):
        for row in self.rows:
            self.assertTrue(valid_contract(strict_load(row['messages'][-1]['content'])))
        f = strict_load(self.rows[0]['messages'][-1]['content'])
        for bad in (True, -1, '10', 1.2):
            altered=copy.deepcopy(f)
            altered['arguments']['monthly_units']=bad
            self.assertFalse(valid_contract(altered))

    def test_score(self):
        pred={r['id']:r['messages'][-1]['content'] for r in self.rows}
        self.assertEqual(score(self.rows,pred)['overall']['exact'],300)
        pred[self.rows[0]['id']]='{"tool":"financials/project","arguments":{}}'
        pred[self.rows[1]['id']]='{"tool":"financials/project","arguments":{"x":1e999}}'
        result=score(self.rows,pred)['overall']
        self.assertEqual((result['parse'],result['envelope'],result['contract'],result['routing'],result['exact']),(299,299,298,299,298))
        pred.pop(self.rows[0]['id'])
        with self.assertRaises(ValueError):
            score(self.rows,pred)

    def test_malformed(self):
        for raw in ('{"x": 1,"x": 2}','{"x":NaN}','{"x":1e999}','{"x":Infinity}','{} trailing'):
            with self.assertRaises(ValueError):
                strict_load(raw)

    def test_interpretation_branches(self):
        priorities={interpretation(computed_summary(finance_args(p)))['priority'] for p in PROFILES}
        self.assertEqual(priorities,{'repair_unit_contribution','cash_shortfall','validate_demand'})


@unittest.skipUnless(HAS_BACKEND, 'Pydantic backend required for engine cross-check')
class BackendTests(unittest.TestCase):
    def test_reference_projection(self):
        for p in PROFILES:
            with self.subTest(profile=p.family):
                raw=finance_args(p)
                actual=project(FinancialInputs(**raw))
                expected=computed_summary(raw)
                self.assertEqual(actual.opening_cash_after_startup,Decimal(expected['opening_cash']))
                self.assertEqual(actual.closing_cash,Decimal(expected['closing_cash']))
                first=0 if actual.opening_cash_after_startup<0 else next((m.month for m in actual.months if m.closing_cash<0),None)
                self.assertEqual(first,expected['first_negative_cash_month'])

    def test_scenarios(self):
        for row in cases():
            if row['task'] != 'scenarios':
                continue
            args=strict_load(row['messages'][-1]['content'])['arguments']
            results=compare_scenarios(ScenarioInput(**args))
            for result,factor in zip(results,(args['downside_sales_factor'],'1',args['upside_sales_factor'])):
                f=dict(args['base'])
                f['monthly_units']=int((Decimal(f['monthly_units'])*Decimal(factor)).to_integral_value(rounding=ROUND_HALF_UP))
                expected=computed_summary(f)
                self.assertEqual(result.projection.closing_cash,Decimal(expected['closing_cash']))
                self.assertEqual(result.first_negative_cash_month,expected['first_negative_cash_month'])

    def test_strategy_contract(self):
        for row in cases():
            if row['task']=='strategy_flags':
                args=strict_load(row['messages'][-1]['content'])['arguments']
                self.assertEqual(len(recommend(StrategyInput(**args))),5)


class RagTests(unittest.TestCase):
    def test_metric_semantics(self):
        docs=[Document('a','A','https://example.com/a','pricing contribution'),Document('b','B','https://example.com/b','sourcing supplier')]
        index=LexicalIndex([c for d in docs for c in chunk_document(d)])
        result=evaluate(index,[('pricing',('a',))],['exact pricing today'],k=1)
        self.assertEqual(result['answerable_hit_rate'],1)
        self.assertEqual(result['mean_source_recall'],1)
        self.assertEqual(result['unsupported_with_positive_retrieval_rate'],1)

    def test_runtime_corpus_reproducible(self):
        r=run(ROOT/'rag/knowledge/manifest.json')
        self.assertEqual(r,run(ROOT/'rag/knowledge/manifest.json'))
        self.assertEqual(r['metrics']['answerable_cases'],20)
        self.assertEqual(r['metrics']['unsupported_cases'],10)
        self.assertGreater(r['documents'],0)


if __name__ == '__main__':
    unittest.main()
