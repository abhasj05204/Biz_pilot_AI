import copy
import json
from pathlib import Path
import unittest
from phase7_contrast_candidates import candidates, audit


class ContrastCandidateTests(unittest.TestCase):
    def test_receipt_and_pairs(self):
        rows=list(candidates())
        result=audit(rows)
        self.assertEqual(result,json.loads((Path(__file__).parent/'results/phase7_contrast_candidates.json').read_text()))
        self.assertEqual(result['rows'],30)
        self.assertEqual(result['pairs'],15)
        self.assertEqual(result['boundary_counts'],{'financial_completeness':10,'evidence_binding':10,'retrieval_intent':10})
        self.assertFalse(result['training_approved'])

    def test_reject_approval_and_broken_pairs(self):
        rows=list(candidates())
        for field,value in [('approved_for_training',True),('experimental_sft_eligible',True),('split','train')]:
            modified=copy.deepcopy(rows); modified[0][field]=value
            with self.assertRaises(ValueError):
                audit(modified)
        with self.assertRaisesRegex(ValueError,'Incomplete contrast pair'):
            audit(rows[1:])

    def test_reject_same_decision(self):
        rows=list(candidates())
        rows[11]['messages'][-1]=copy.deepcopy(rows[10]['messages'][-1])
        with self.assertRaisesRegex(ValueError,'Expected changed decision'):
            audit(rows)
