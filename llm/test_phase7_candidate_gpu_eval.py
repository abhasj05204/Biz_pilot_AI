import copy
from pathlib import Path
import tempfile
import unittest
import zipfile
from phase7_candidate_gpu_eval import (evaluation_sets,summarize,verify_report,unpack_verified,
     MODEL,REVISION,ZIP_SHA256,WEIGHTS_SHA256)


class CandidateEvalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sets=evaluation_sets()
        cls.predictions={}
        for name,rows in cls.sets.items():
            cls.predictions[name]={'base':{r['id']:'{}' for r in rows},
                                   'adapter':{r['id']:r['messages'][-1]['content'] for r in rows}}

    def test_pairs_and_review_cohort(self):
        r=summarize(self.sets,self.predictions)
        self.assertEqual(r['review_candidates']['rows'],24)
        self.assertEqual(r['contrast_pretraining_diagnostic']['rows'],30)
        self.assertEqual(r['contrast_pretraining_diagnostic']['pair_scores']['adapter']['both_correct'],15)
        self.assertEqual(r['contrast_pretraining_diagnostic']['pair_scores']['base']['neither_correct'],15)
        self.assertNotIn('pair_scores',r['review_candidates'])
        p=copy.deepcopy(self.predictions)
        del p['review_candidates']['adapter'][self.sets['review_candidates'][0]['id']]
        with self.assertRaises(ValueError): summarize(self.sets,p)

    def test_rescore_and_tamper(self):
        metrics={'model':MODEL,'revision':REVISION,'result_sha256':ZIP_SHA256,'weights_sha256':WEIGHTS_SHA256,
                 'training_performed':False,'production_approved':False,'independently_reviewed':False,
                 'decoding':{'batch_size':4,'greedy':True,'max_new_tokens':192},
                 'predictions':self.predictions,'cohorts':summarize(self.sets,self.predictions)}
        self.assertNotIn('predictions',verify_report(metrics))
        bad=copy.deepcopy(metrics)
        bad['cohorts']['contrast_pretraining_diagnostic']['pair_scores']['adapter']['both_correct']=0
        with self.assertRaisesRegex(ValueError,'Score or cohort mismatch'): verify_report(bad)

    def test_unverified_archive_rejected_before_extraction(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            archive=root/'bad.zip'
            with zipfile.ZipFile(archive,'w') as z:
                z.writestr('../unsafe','test')
            with self.assertRaisesRegex(ValueError,'exact verified'):
                unpack_verified(archive,root/'adapter')
            self.assertFalse((root/'adapter').exists())
