import copy
from decimal import Decimal
from pathlib import Path
import sys
import tempfile
import unittest
from phase7_sft_data import build, audit
from phase7_sft_train import encode_row, receipt, setup_output
from phase7_intelligence_cases import strict_load, computed_summary
from phase7_error_audit import diagnostic
from phase7_gpu_compare import cohorts
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
try:
    from app.finance import FinancialInputs, project
    from app.scenarios import ScenarioInput, compare_scenarios
    from app.strategy import StrategyInput, recommend
    HAS_BACKEND = True
except ImportError:
    HAS_BACKEND = False

class SFTTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=list(build())

    def test_manifest(self):
        r=audit(self.rows)
        self.assertEqual(r['split_counts'],{'train':2000,'validation':100,'test':100})
        self.assertEqual(r['families'],70)
        self.assertFalse(r['human_reviewed'])
        self.assertFalse(r['production_approved'])
        self.assertEqual(r,audit(list(build())))

    def test_tamper(self):
        bad=copy.deepcopy(self.rows)
        bad[0]['messages'][-1]['content']='{}'
        with self.assertRaises(ValueError): audit(bad)

    @unittest.skipUnless(HAS_BACKEND, "Backend Pydantic required; dedicated Phase 7 CI installs it")
    def test_backends(self):
        for r in self.rows:
            obj=strict_load(r['messages'][-1]['content'])
            a=obj['arguments']; tool=obj['tool']
            if tool=='financials/project':
                x=project(FinancialInputs(**a))
                self.assertEqual(x.closing_cash,Decimal(computed_summary(a)['closing_cash']))
            if tool=='financials/scenarios':
                x=compare_scenarios(ScenarioInput(**a))
                self.assertEqual(len(x),3)
                self.assertEqual(x[1].projection.closing_cash,Decimal(computed_summary(a['base'])['closing_cash']))
            if tool=='strategies/recommend':
                self.assertEqual(len(recommend(StrategyInput(**a))),5)

    def test_masking(self):
        class MockTokenizer:
            eos_token_id=99
            def apply_chat_template(self,messages,tokenize,add_generation_prompt):
                return [1,2,3] if add_generation_prompt else [1,2,3,5,6,99]
        encoded=encode_row(self.rows[0],MockTokenizer())
        self.assertEqual(encoded['labels'],[-100,-100,-100,5,6,99])

    def test_boundary(self):
        class BadTokenizer:
            eos_token_id=99
            def apply_chat_template(self,messages,tokenize,add_generation_prompt):
                return [1,2,3] if add_generation_prompt else [1,2,4,5,99]
        with self.assertRaises(ValueError): encode_row(self.rows[0],BadTokenizer())

    def test_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp)/'fresh'
            cfg=receipt(self.rows,3,2)
            setup_output(run,cfg,None)
            cp=run/'checkpoints'/'checkpoint-50'
            cp.mkdir(parents=True)
            setup_output(run,cfg,str(cp))
            with self.assertRaises(ValueError): setup_output(run,receipt(self.rows,2,2),str(cp))

    def test_fence_diagnostic_not_grade_change(self):
        row=cohorts()['devtest'][0]
        d=diagnostic([row],{row['id']:'```json\n'+row['messages'][-1]['content']+'\n```'})
        self.assertEqual(d['wrapped_in_markdown'],1)
        self.assertEqual(d['semantic_exact_after_unwrap'],1)

if __name__=='__main__': unittest.main()
