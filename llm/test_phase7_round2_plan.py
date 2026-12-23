import copy
import unittest
from phase7_review_gate import packet, check
from phase7_round2_plan import prepare, TRAINING_COHORTS
from phase7_round2_eval_cases import audited
from phase7_intelligence_cases import strict_load,FIN_FIELDS


def fixtures():
    p={name:packet(name) for name in TRAINING_COHORTS}
    for review in p.values():
        review['reviewer']='Synthetic test fixture'
        review['independence_attested']=True
        for e in review['entries']:
            e['decision']='accept'
            e['review_notes']='Test fixture only; no actual approval.'
    return p


class Round2PlanTests(unittest.TestCase):
    def test_admission_and_replay(self):
        rows,val,sets,r=prepare(fixtures())
        self.assertEqual((len(rows),len(val)),(530,100))
        self.assertEqual(r['reviewed_candidate_rows'],130)
        self.assertEqual(r['replay_rows'],400)
        self.assertEqual(set(r['replay_task_counts'].values()),{40})
        self.assertEqual({k:len(v) for k,v in sets.items()},
                         {'devtest':50,'challenge':25,'prior_same_template_test':100,
                          'prior_review_only':24,'round2_new_development':20})
        self.assertFalse(r['production_approved'])
        self.assertEqual(r,prepare(fixtures())[-1])
        self.assertNotIn('Synthetic test fixture',str(r))
        self.assertEqual(r['settings']['initialization'],'verified_phase7_adapter')

    def test_pending_and_nonindependent_fail_closed(self):
        for field,value in [('independence_attested',False),('reviewer','')]:
            p=fixtures()
            p['contrast_training'][field]=value
            with self.assertRaises(ValueError): prepare(p)
        p=fixtures()
        p['remediation_training']['entries'][0]['decision']='pending'
        with self.assertRaisesRegex(ValueError,'Completed independent'): prepare(p)
        p=fixtures()
        p['review_evaluation']=packet('review_evaluation')
        with self.assertRaisesRegex(ValueError,'forbidden'): prepare(p)

    def test_rejection_excludes_whole_group(self):
        p=fixtures()
        first=p['remediation_training']['entries'][42]
        first['decision']='reject'
        group=first['candidate']['group_id']
        rows,_,_,r=prepare(p)
        self.assertEqual(r['reviewed_candidate_rows'],124)
        self.assertFalse(any(row['group_id']==group for row in rows))

    def test_missing_coverage_fails(self):
        p=fixtures()
        for review in p.values():
            for entry in review['entries']:
                if entry['candidate']['task']=='missing_inputs':
                    entry['decision']='reject'
        with self.assertRaisesRegex(ValueError,'coverage insufficient'): prepare(p)

    def test_fresh_eval_coverage(self):
        rows=audited()
        self.assertEqual(len(rows),20)
        missing={k for row in rows if row['task']=='missing_inputs'
                 for k in strict_load(row['messages'][-1]['content'])['arguments']['missing']}
        self.assertEqual(missing,FIN_FIELDS)
        self.assertTrue(all(row['split']=='review_only' and not row['experimental_sft_eligible'] for row in rows))
        p=packet('round2_evaluation')
        p['reviewer']='Test fixture only'
        p['independence_attested']=True
        for e in p['entries']:
            e['decision']='accept'
            e['review_notes']='Synthetic fixture, not actual review.'
        self.assertEqual(check(p)['experimental_training_candidate_ids'],[])
