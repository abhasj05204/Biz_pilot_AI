import copy
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from phase7_challenge_cases import challenge_cases, audit_challenge
from phase7_gpu_compare import cohorts, normalized_response, report, unpack_verified_adapter
from phase7_retrieval_compare import compare, ROOT
from phase7_intelligence_cases import strict_load, canonical


class ComparisonTests(unittest.TestCase):
    def test_cohorts(self):
        c=cohorts()
        self.assertEqual({k:len(v) for k,v in c.items()},{'devtest':50,'challenge':25})
        self.assertEqual(len({r['id'] for rows in c.values() for r in rows}),75)
        self.assertTrue(all(not r['approved_for_training'] for rows in c.values() for r in rows))

    def test_challenge_duplicate(self):
        rows=challenge_cases()
        with self.assertRaises(ValueError):
            audit_challenge(rows+[rows[0]])

    def test_semantic_decimal(self):
        row=challenge_cases()[0]
        label=row['messages'][-1]['content']
        altered=strict_load(label)
        altered['arguments']['unit_price']='350.00'
        self.assertEqual(normalized_response(label),normalized_response(canonical(altered)))
        altered['arguments']['monthly_units']=True
        self.assertIsNone(normalized_response(canonical(altered)))

    def test_bad_response(self):
        for bad in ('{}','{"tool":"refuse","arguments":{"reason":"private_data"},"tool":"cite"}',
                    '{"tool":"financials/project","arguments":{"x":1e999}}','not json'):
            self.assertIsNone(normalized_response(bad))

    def test_paired_metrics(self):
        rows=challenge_cases()
        before={r['id']:r['messages'][-1]['content'] for r in rows}
        after=dict(before)
        before[rows[0]['id']]='{}'
        after[rows[1]['id']]='{}'
        result=report(rows,before,after)
        self.assertEqual(result['paired_changes'],
                         {'both_correct':23,'regression':1,'improvement':1,'both_incorrect':0})
        self.assertEqual(result['baseline']['overall']['semantic_exact'],24)
        self.assertEqual(result['prior_adapter']['overall']['semantic_exact'],24)

    def test_fails_closed_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/'bad.zip'
            with zipfile.ZipFile(archive,'w') as z:
                z.writestr('../malicious.py','example')
            with self.assertRaisesRegex(ValueError,'exact verified'):
                unpack_verified_adapter(archive,Path(tmp)/'out')
            self.assertFalse((Path(tmp)/'out').exists())


class FakeEmbedder:
    model_id='test-fixture-not-real-model'
    def encode(self,texts):
        return [[1+len(t)%3,1+len(t)%5,1+len(t)%7] for t in texts]


class RetrievalComparisonTests(unittest.TestCase):
    def test_real_corpus_lexical(self):
        r=compare(ROOT/'rag/knowledge/manifest.json')
        self.assertEqual(set(r['modes']),{'lexical'})
        self.assertEqual(set(r['modes']['lexical']),{'1','3','5'})
        self.assertEqual(r['modes']['lexical']['5']['answerable_hit_count'],20)
        self.assertIsNone(r['embedding_model_fingerprint'])

    def test_wiring_all_modes(self):
        # Fixture verifies interfaces, never report its quality as semantic retrieval.
        r=compare(ROOT/'rag/knowledge/manifest.json',FakeEmbedder())
        self.assertEqual(set(r['modes']),{'lexical','dense','hybrid'})
        self.assertEqual(r['embedding_model_fingerprint'],FakeEmbedder.model_id)
        for scores in r['modes'].values():
            for m in scores.values():
                self.assertEqual(m['answerable_cases'],20)
                self.assertEqual(m['unsupported_cases'],10)


if __name__=='__main__':
    unittest.main()
