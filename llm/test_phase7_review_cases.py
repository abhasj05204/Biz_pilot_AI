import copy
import json
from pathlib import Path
import unittest

from phase7_review_cases import review_cases, audit
from phase7_intelligence_cases import strict_load
from phase7_gpu_compare import report


class ReviewCasesTests(unittest.TestCase):
    def test_receipt_and_coverage(self):
        rows = review_cases()
        summary = audit(rows)
        self.assertEqual(summary, json.loads((Path(__file__).parent/'results/phase7_review_candidates.json').read_text()))
        self.assertEqual(summary['rows'],24)
        self.assertEqual(summary['unique_families'],24)
        self.assertFalse(summary['reviewed'])
        self.assertFalse(summary['training_approved'])
        for task in ('missing_inputs','supported_evidence','retrieve_guidance'):
            self.assertEqual(summary['task_counts'][task],6)

    def test_holdout_rejects_tamper_and_duplicate(self):
        rows = review_cases()
        for field, value in [('approved_for_training',True),('split','train'),('review_status','approved')]:
            modified = copy.deepcopy(rows)
            modified[0][field] = value
            with self.assertRaises(ValueError):
                audit(modified)
        with self.assertRaises(ValueError):
            audit(rows + [rows[0]])

    def test_missing_input_labels_and_evaluation_contract(self):
        rows = review_cases()
        self.assertTrue(all(strict_load(r['messages'][-1]['content'])['tool']=='clarify'
                            for r in rows if r['task']=='missing_inputs'))
        expected = {r['id']:r['messages'][-1]['content'] for r in rows}
        before = {r['id']:'{}' for r in rows}
        metrics = report(rows,before,expected)
        self.assertEqual(metrics['prior_adapter']['overall']['semantic_exact'],len(rows))
        self.assertEqual(metrics['baseline']['overall']['semantic_exact'],0)
