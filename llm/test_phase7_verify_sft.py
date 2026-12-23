import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from phase7_gpu_compare import cohorts, report, canonical
from phase7_sft_data import build
from phase7_sft_train import receipt
from phase7_verify_sft import verify


class SFTVerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = list(build())
        cls.config = receipt(rows, 2, 2)
        cls.groups = {**cohorts(), 'new_test': [r for r in rows if r['split'] == 'test']}

    def fixture(self, path, change=lambda m: None, extra=False):
        result = {}
        for name, group in self.groups.items():
            before = {r['id']: '{}' for r in group}
            after = {r['id']: r['messages'][-1]['content'] for r in group}
            scores = report(group, before, after)
            scores['fresh_adapter'] = scores.pop('prior_adapter')
            result[name] = {'rows': len(group),
                            'sha256': hashlib.sha256(canonical(group).encode()).hexdigest(),
                            **scores, 'predictions': {'base': before, 'adapter': after}}
        metrics = {'config': self.config, 'production_approved': False,
                   'epochs_completed': 2, 'global_steps': 250,
                   'best_validation_loss': .2, 'best_checkpoint': 'checkpoint-250',
                   'trainable_parameters': 18464768, 'cohorts': result, 'gpu': 'test',
                   'dtype': 'test', 'torch': 'test', 'transformers': 'test',
                   'peft': 'test', 'seconds': 1,
                   'history': [{'step': s, 'eval_loss': 50/s} for s in range(50, 251, 50)]}
        change(metrics)
        with zipfile.ZipFile(path, 'w') as z:
            z.writestr('metrics.json', json.dumps(metrics))
            z.writestr('run_receipt.json', json.dumps(self.config))
            z.writestr('adapter/adapter_config.json', '{}')
            z.writestr('adapter/adapter_model.safetensors', b'fake')
            if extra:
                z.writestr('extra.txt', 'unexpected')

    def check(self, change=lambda m: None, extra=False):
        with TemporaryDirectory() as d:
            path = Path(d)/'result.zip'
            self.fixture(path, change, extra)
            with patch('phase7_verify_sft.WEIGHTS_SIZE', 4), patch(
                    'phase7_verify_sft.verify_adapter', return_value={'parameter_count': 18464768}):
                return verify(path)

    def test_rescores_and_omits_predictions(self):
        result = self.check()
        self.assertEqual(result['cohorts']['challenge']['fresh_adapter']['overall']['semantic_exact'], 25)
        self.assertNotIn('predictions', result['cohorts']['challenge'])

    def test_rejects_changed_score(self):
        with self.assertRaisesRegex(ValueError, 'Score mismatch'):
            self.check(lambda m: m['cohorts']['devtest']['fresh_adapter']['overall'].update(semantic_exact=1))

    def test_rejects_wrong_checkpoint(self):
        with self.assertRaisesRegex(ValueError, 'checkpoint'):
            self.check(lambda m: m.update(best_checkpoint='checkpoint-50'))

    def test_rejects_extra_member(self):
        with self.assertRaisesRegex(ValueError, 'archive members'):
            self.check(extra=True)


if __name__ == '__main__':
    unittest.main()
