import copy
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from phase7_candidate_gpu_eval import (evaluation_sets, summarize, verify_report,
    MODEL, REVISION, ZIP_SHA256, WEIGHTS_SHA256)
from phase7_candidate_result_audit import audit, run, ROOT, COMMIT, EMBED_SHA, FINGERPRINT


class CandidateResultAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sets = evaluation_sets()
        predictions = {name:{variant:{r['id']:r['messages'][-1]['content'] for r in rows}
                                for variant in ('base','adapter')} for name,rows in sets.items()}
        raw = {'model':MODEL,'revision':REVISION,'result_sha256':ZIP_SHA256,'weights_sha256':WEIGHTS_SHA256,
               'training_performed':False,'production_approved':False,'independently_reviewed':False,
               'decoding':{'batch_size':4,'greedy':True,'max_new_tokens':192},
               'predictions':predictions,'cohorts':summarize(sets,predictions)}
        rank = run(ROOT/'rag/knowledge/manifest.json')
        rank['embedding_fingerprint'] = FINGERPRINT
        # Synthetic wiring fixture, not a dense measurement.
        for modes in rank['cohorts'].values():
            for name in ('dense_baseline','hybrid_baseline','source_aware_candidate'):
                modes[name] = copy.deepcopy(modes['lexical_baseline'])
        cls.members = {'phase7_candidate_model_comparison.json':raw,
                       'phase7_candidate_verified_aggregates.json':verify_report(raw),
                       'phase7_candidate_ranking.json':rank,
                       'embedding_revision.json':{'model':'sentence-transformers/all-MiniLM-L6-v2',
                         'revision':EMBED_SHA,'fingerprint':FINGERPRINT,'project_commit':COMMIT}}

    def check(self, members):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'result.zip'
            with zipfile.ZipFile(p,'w') as z:
                for name,value in members.items():
                    z.writestr(name,json.dumps(value))
            return audit(p)

    def test_aggregate_only(self):
        result = self.check(self.members)
        self.assertFalse(result['verification']['dense_and_hybrid_recomputed'])
        self.assertEqual(result['adapter_error_counts'],[])
        self.assertNotIn('predictions',json.dumps(result))
        self.assertFalse(result['production_approved'])

    def test_tampered_local_ranking(self):
        bad = copy.deepcopy(self.members)
        bad['phase7_candidate_ranking.json']['cohorts']['prior_development']['bm25_candidate']['1']['answerable_hit_count'] = 0
        with self.assertRaisesRegex(ValueError,'reproduction mismatch'):
            self.check(bad)

    def test_tampered_aggregate(self):
        bad = copy.deepcopy(self.members)
        bad['phase7_candidate_verified_aggregates.json']['cohorts']['review_candidates']['rows'] = 0
        with self.assertRaisesRegex(ValueError,'Aggregate report mismatch'):
            self.check(bad)

    def test_unexpected_file(self):
        with self.assertRaisesRegex(ValueError,'Unexpected'):
            self.check({**self.members,'extra.txt':{}})
