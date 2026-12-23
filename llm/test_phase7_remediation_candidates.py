import copy
from collections import Counter, defaultdict
from decimal import Decimal
import unittest

from phase7_intelligence_cases import strict_load, FIN_FIELDS
from phase7_remediation_candidates import candidates, audit, finance_inputs, missing_fields, finance_prompt, FIELDS
from phase7_review_gate import packet, check


class RemediationTests(unittest.TestCase):
    def setUp(self):
        self.rows=list(candidates())

    def test_coverage_and_exact_overlap(self):
        result=audit(self.rows)
        self.assertEqual(result['rows'],100)
        self.assertEqual(result['families'],34)
        self.assertEqual(result['missing_field_counts'],dict.fromkeys(FIN_FIELDS,4))
        self.assertFalse(result['training_approved'])
        changed=copy.deepcopy(self.rows)
        changed[0]['approved_for_training']=True
        with self.assertRaises(ValueError): audit(changed)

    def test_finance_omission_and_zero(self):
        for i in range(21):
            completed, incomplete=self.rows[i*2:i*2+2]
            expected=finance_inputs(i)
            missing=missing_fields(i)
            a,b=[strict_load(r['messages'][-1]['content']) for r in (completed,incomplete)]
            self.assertEqual(a,{'tool':'financials/project','arguments':expected})
            self.assertEqual(b,{'tool':'clarify','arguments':{'missing':sorted(missing)}})
            self.assertEqual(completed['messages'][1]['content'],finance_prompt(i,expected,set()))
            self.assertEqual(incomplete['messages'][1]['content'],finance_prompt(i,expected,missing))
            self.assertIn(str(format(Decimal(expected['monthly_growth'])*100,'f'))+'%',completed['messages'][1]['content'].replace(' percent','%'))
        # Zero confirmed demand, cash, growth, costs, setup must not be treated as missing.
        first=strict_load(self.rows[0]['messages'][-1]['content'])['arguments']
        self.assertEqual(first['monthly_units'],0)
        for k in ('unit_cost','monthly_fixed_cost','initial_cash','startup_cost','monthly_growth'):
            self.assertEqual(first[k],'0')

    def test_evidence_permutations_and_abstention(self):
        groups=defaultdict(list)
        for r in self.rows:
            if r['boundary']=='evidence_binding':
                groups[r['group_id']].append(strict_load(r['messages'][-1]['content']))
        self.assertEqual(len(groups),8)
        for labels in groups.values():
            self.assertEqual(Counter(a['tool'] for a in labels),{'cite':4,'abstain':2})
            self.assertEqual({(a['arguments']['claim_id'],a['arguments']['evidence_id'])
                              for a in labels if a['tool']=='cite'},
                             {(c,e) for c in ('A','B') for e in ('E1','E2')})
            self.assertEqual({a['arguments']['reason'] for a in labels if a['tool']=='abstain'},
                             {'unsupported_statistic','conflicting_evidence'})

    def test_review_gate_requires_complete_group(self):
        p=packet('remediation_training')
        self.assertEqual(check(p)['experimental_training_candidate_ids'],[])
        p['reviewer']='Synthetic test fixture only'
        p['independence_attested']=True
        for e in p['entries']:
            e['decision']='accept'
            e['review_notes']='Synthetic fixture, not real approval.'
        self.assertEqual(len(check(p)['experimental_training_candidate_ids']),100)
        # First evidence family has six members; one rejection excludes all six.
        p['entries'][42]['decision']='reject'
        result=check(p)
        self.assertEqual(len(result['experimental_training_candidate_ids']),94)
        self.assertFalse(any(e['id'] in result['experimental_training_candidate_ids'] for e in p['entries'][42:48]))
        p['entries'][43]['decision']='pending'
        self.assertEqual(check(p)['experimental_training_candidate_ids'],[])
