import copy
import unittest
from pathlib import Path
import tempfile

from phase7_round2_plan import prepare
from phase7_round2_train import summarize,validation_summary,run
from phase7_round2_verify import verify_metrics
from phase7_review_gate import packet
from test_phase7_round2_plan import fixtures


class Round2TrainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _,_,cls.evals,cls.receipt=prepare(fixtures())
        # Synthetic scoring test, not a measured model improvement.
        predictions={name:{'round1':{r['id']:'{}' for r in rows},
                           'round2':{r['id']:r['messages'][-1]['content'] for r in rows}}
                     for name,rows in cls.evals.items()}
        history=[{'step':34,'epoch':1,'eval_loss':1.2},{'step':68,'epoch':2,'eval_loss':1.1}]
        cls.metrics={'config':cls.receipt,'production_approved':False,'training_performed':True,
                     'trainable_parameters':18464768,'epochs_completed':2,'history':history,
                     'validation':validation_summary(history),
                     'predictions':predictions,'cohorts':summarize(cls.evals,predictions)}

    def test_scores_and_checkpoint(self):
        m=verify_metrics(self.metrics,self.receipt,self.evals)
        self.assertEqual(m['validation']['best_checkpoint'],'checkpoint-68')
        self.assertEqual(m['cohorts']['round2_new_development']['round2']['overall']['semantic_exact'],20)
        self.assertNotIn('predictions',m)

    def test_metrics_tampering(self):
        for mutate in (lambda d:d['cohorts']['devtest']['round1']['overall'].update(semantic_exact=100),
                       lambda d:d['validation'].update(best_checkpoint='checkpoint-34'),
                       lambda d:d.update(epochs_completed=1),
                       lambda d:d['config'].update(reviewed_candidate_rows=0)):
            bad=copy.deepcopy(self.metrics)
            mutate(bad)
            with self.assertRaises(ValueError): verify_metrics(bad,self.receipt,self.evals)

    def test_no_gpu_or_archive_read_before_review(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            c=root/'contrast.json'; r=root/'remediation.json'
            c.write_text(json.dumps(packet('contrast_training')))
            r.write_text(json.dumps(packet('remediation_training')))
            out=root/'must_not_exist'
            with self.assertRaisesRegex(ValueError,'Completed independent review'):
                run(root/'nonexistent.zip',c,r,out)
            self.assertFalse(out.exists())

    def test_invalid_loss_schedule(self):
        for h in ([{'step':1,'epoch':1,'eval_loss':1}],
                  [{'step':1,'epoch':1,'eval_loss':1},{'step':2,'epoch':2,'eval_loss':float('nan')}],
                  [{'step':1,'epoch':1,'eval_loss':1},{'step':1,'epoch':2,'eval_loss':.9}]):
            with self.assertRaises(ValueError): validation_summary(h)
