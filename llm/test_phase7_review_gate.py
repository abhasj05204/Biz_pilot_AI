import copy
import unittest
from phase7_review_gate import packet, check


class ReviewGateTests(unittest.TestCase):
    def test_unreviewed_stays_closed(self):
        for cohort,count in [('contrast_training',30),('review_evaluation',24)]:
            r=check(packet(cohort))
            self.assertEqual(r['decision_counts']['pending'],count)
            self.assertEqual(r['experimental_training_candidate_ids'],[])
            self.assertFalse(r['complete'])

    @staticmethod
    def completed(cohort):
        p=packet(cohort)
        p['reviewer']='Test fixture reviewer'
        p['independence_attested']=True
        for item in p['entries']:
            item['decision']='accept'
            item['review_notes']='Synthetic test attestation only.'
        return p

    def test_pair_atomic_and_eval_never_trains(self):
        p=self.completed('contrast_training')
        p['entries'][0]['decision']='reject'
        r=check(p)
        self.assertEqual(len(r['experimental_training_candidate_ids']),28)
        self.assertNotIn(p['entries'][1]['id'],r['experimental_training_candidate_ids'])
        p['independence_attested']=False
        self.assertEqual(check(p)['experimental_training_candidate_ids'],[])
        p['independence_attested']=True
        p['entries'][2]['decision']='pending'
        self.assertEqual(check(p)['experimental_training_candidate_ids'],[])
        self.assertEqual(check(self.completed('review_evaluation'))['experimental_training_candidate_ids'],[])

    def test_tamper_and_incomplete_rejected(self):
        original=packet('contrast_training')
        for edit in (lambda p:p['entries'][0]['candidate'].update(rationale='tampered'),
                     lambda p:p['entries'].pop(),
                     lambda p:p['entries'].__setitem__(1,copy.deepcopy(p['entries'][0])),
                     lambda p:p.update(dataset_sha256='0'*64),
                     lambda p:p['entries'][0].update(decision='accept')):
            p=copy.deepcopy(original);edit(p)
            with self.assertRaises(ValueError):check(p)
