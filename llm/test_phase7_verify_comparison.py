import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from phase7_gpu_compare import MODEL, REVISION, ZIP_SHA256, WEIGHTS_SHA256, cohorts, report
from phase7_intelligence_cases import canonical
from phase7_verify_comparison import validate_model, validate_rag, verify, MODEL_FILE
from phase7_retrieval_compare import compare, ROOT


def fake_report():
    out={'model':MODEL,'revision':REVISION,'prior_result_sha256':ZIP_SHA256,
         'weights_sha256':WEIGHTS_SHA256,'production_approved':False,'training_performed':False,
         'decoding':{'greedy':True,'max_new_tokens':192,'batch_size':4},'cohorts':{}}
    for name,rows in cohorts().items():
        # Gold self-scores are a fixture only, not actual model measurements.
        p={r['id']:r['messages'][-1]['content'] for r in rows}
        out['cohorts'][name]={'rows':len(rows),'sha256':hashlib.sha256(canonical(rows).encode()).hexdigest(),
                              'predictions':{'base':p,'adapter':dict(p)},**report(rows,p,p)}
    return out


class VerifierTests(unittest.TestCase):
    def test_model_rescore(self):
        r=validate_model(fake_report())
        self.assertEqual(r['challenge']['rows'],25)
        self.assertEqual(r['devtest']['prior_adapter']['overall']['exact'],50)

    def test_tampered_metric(self):
        r=fake_report()
        r['cohorts']['devtest']['baseline']['overall']['exact']=0
        with self.assertRaisesRegex(ValueError,'disagree'):
            validate_model(r)

    def test_tampered_cohort(self):
        r=fake_report()
        r['cohorts']['challenge']['sha256']='a'*64
        with self.assertRaisesRegex(ValueError,'cohort'):
            validate_model(r)

    def test_partial_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'eval.zip'
            with zipfile.ZipFile(p,'w') as z:
                z.writestr(MODEL_FILE,json.dumps(fake_report()))
            r=verify(p)
            self.assertIsNone(r['retrieval_comparison'])
            self.assertFalse(r['production_approved'])
            self.assertNotIn('predictions',r['model_comparison_rescored']['devtest'])

    def test_archive_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'eval.zip'
            with zipfile.ZipFile(p,'w') as z:
                z.writestr('../bad.json','{}')
            with self.assertRaisesRegex(ValueError,'Unexpected'):
                verify(p)

    def test_rag_fixture_consistency(self):
        class FakeEmbedder:
            model_id='a'*64
            def encode(self,texts):
                return [[1+len(t)%3,1+len(t)%5,1+len(t)%7] for t in texts]
        manifest=ROOT/'rag/knowledge/manifest.json'
        r=compare(manifest,FakeEmbedder())
        meta={'model':'sentence-transformers/all-MiniLM-L6-v2','revision':'a'*40}
        validated=validate_rag(r,meta,manifest)
        self.assertTrue(validated['lexical_reproduced'])
        self.assertFalse(validated['dense_hybrid_reproduced'])
        r['modes']['hybrid']['5']['answerable_hit_rate']=-0.5
        with self.assertRaisesRegex(ValueError,'rates'):
            validate_rag(r,meta,manifest)

    def test_reject_missing_rag(self):
        r=compare(ROOT/'rag/knowledge/manifest.json')
        r['embedding_model_fingerprint']='a'*64
        with self.assertRaisesRegex(ValueError,'Incomplete'):
            validate_rag(r,{'model':'sentence-transformers/all-MiniLM-L6-v2','revision':'a'*40},ROOT/'rag/knowledge/manifest.json')


if __name__=='__main__':
    unittest.main()
