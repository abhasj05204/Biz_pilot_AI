import copy
from pathlib import Path
import tempfile
import unittest

from phase7_intelligence_cases import canonical, strict_load
from phase7_round2_auto_audit import inspect, audited_candidates
from phase7_round2_plan import prepare_automated, prepare
from phase7_review_gate import packet
from phase7_central_storage import initialize, check


class AutomatedTests(unittest.TestCase):
    def test_plan_distinct(self):
        train,val,evals,r=prepare_automated()
        self.assertEqual((len(train),len(val),sum(map(len,evals.values()))),(500,100,219))
        self.assertEqual((r['reviewed_candidate_rows'],r['automated_candidate_rows']),(0,100))
        self.assertEqual(r['reviews'],{})
        self.assertFalse(r['independently_reviewed'])
        self.assertFalse(r['production_approved'])
        self.assertEqual(r,prepare_automated()[-1])
        self.assertFalse(any(x['group_id'].startswith('contrast:') for x in train))
        with self.assertRaises(ValueError):
            prepare({name:packet(name) for name in ('contrast_training','remediation_training')})

    def test_wrong_valid_labels(self):
        rows,_=audited_candidates()
        changes={
            'projection': ('unit_cost',999),
            'missing_inputs': ('missing',['unit_price']),
            'supported_evidence': ('claim_id','B'),
            'unsupported_market_size': ('reason','conflicting_evidence'),
            'conflicting_evidence': ('reason','unsupported_statistic'),
            'retrieve_guidance': ('topic','pricing'),
        }
        for task,(key,value) in changes.items():
            row=copy.deepcopy(next(r for r in rows if r['task']==task and
                strict_load(r['messages'][-1]['content'])['arguments'][key]!=value))
            label=strict_load(row['messages'][-1]['content'])
            label['arguments'][key]=value
            row['messages'][-1]['content']=canonical(label)
            with self.subTest(task=task), self.assertRaises(ValueError):
                inspect(row)

    def test_wrong_prompt_value(self):
        rows,_=audited_candidates()
        row=copy.deepcopy(rows[0])
        row['messages'][1]['content']=row['messages'][1]['content'].replace('INR 310.50','INR 999.50')
        with self.assertRaises(ValueError):
            inspect(row)

    def test_storage_rejects_missing_root_and_wrong_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'Central'
            with self.assertRaises(ValueError):
                initialize(root)
            self.assertFalse(root.exists())
            root.mkdir()
            value=initialize(root)
            self.assertEqual(check(root,value),value)
            self.assertFalse(list((root/'training_logs').iterdir()))
            with self.assertRaises(ValueError):
                check(root,value+'x')
            with self.assertRaises(FileExistsError):
                initialize(root)
