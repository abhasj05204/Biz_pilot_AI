import importlib.util
import json
from pathlib import Path
import unittest

@unittest.skipUnless(importlib.util.find_spec("pydantic"), "Dedicated Phase 7 CI installs Pydantic")
class ScopePairTests(unittest.TestCase):
    def test_real_corpus_policy_regression(self):
        from phase7_scope_pair_eval import run
        report=run()
        self.assertEqual(report,json.loads((Path(__file__).parent/'results/phase7_scope_pairs.json').read_text()))
        for result in report['modes'].values():
            self.assertEqual(result['fact_requests_blocked'],result['pairs'])
            self.assertEqual(result['fact_searches'],0)
            self.assertEqual(result['cross_scope_quote_rejected'],result['pairs'])
            self.assertEqual(result['literal_provenance_checks_passed'],result['guidance_returned'])
        self.assertFalse(report['production_approved'])
