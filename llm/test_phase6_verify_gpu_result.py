"""Synthetic receipt fixtures; no claim of actual training or GPU execution."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from phase6_gpu_qlora import MODEL, REVISION, SEED, sha
from phase6_verify_gpu_result import verify


class TestResultVerification(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.bundle = self.root / 'input.zip'
        self.result = self.root / 'result.zip'
        self.manifest = {'splits': {}}
        with zipfile.ZipFile(self.bundle, 'w') as z:
            for split in ('train', 'validation', 'test'):
                rows = [
                    dict(id=split + '-i', split=split, task='industry',
                         group_id=split, industry='Software', india=True),
                    dict(id=split + '-s', split=split, task='strategy',
                         rubric={'action': ['interviews'], 'metric': ['retention'],
                                 'guardrail': ['consent']}),
                    dict(id=split + '-b', split=split, task='book'),
                ]
                blob = ''.join(json.dumps(r) + '\n' for r in rows).encode()
                self.manifest['splits'][split] = {
                    'rows': len(rows), 'sha256': hashlib.sha256(blob).hexdigest()
                }
                z.writestr(split + '.jsonl', blob)
            z.writestr('manifest.json', json.dumps(self.manifest))
        counts = {
            s: {'industry': 1, 'strategy': 1, 'book': 1}
            for s in ('train', 'validation', 'test')
        }
        counts['train'].update(strategy_presentations_per_epoch=5,
                               total_presentations_per_epoch=7, india_company_examples=1)
        generation = {
            'industry': {
                'rows': 1, 'correct': 1, 'accuracy': 1.0, 'india_rows': 1,
                'india_correct': 1, 'predictions': [
                    dict(id='test-i', industry='Software', india=True,
                         response='Software.', correct=True)
                ]
            },
            'strategy': {
                'rows': 1, 'schema_pass': 1, 'rubric_pass': 1, 'rubric_rate': 1.0,
                'field_hits': 3, 'field_total': 3, 'predictions': [
                    dict(id='test-s', response=json.dumps({
                        'action': 'Conduct interviews', 'metric': 'Track retention',
                        'guardrail': 'Seek consent'
                    }), schema=True, hits=3, **{'pass': True})
                ]
            }
        }
        loss = {'test_' + task + '_loss': 1.0 for task in ('book', 'industry', 'strategy')}
        metrics = dict(
            model=MODEL, revision=REVISION, epoch_cap=6, completed_epoch=2,
            global_steps=12, best_checkpoint='checkpoint-12',
            best_validation_strategy_loss=1.0, seconds=60, trainable_parameters=64,
            production_approved=False, counts=counts,
            baseline_generation=copy.deepcopy(generation), adapter_generation=generation,
            baseline_test_loss=loss, adapter_test_loss=loss,
        )
        header = json.dumps({
            'base_model.model.proj.lora_A.weight': {
                'dtype': 'F32', 'shape': [16, 2], 'data_offsets': [0, 128]
            },
            'base_model.model.proj.lora_B.weight': {
                'dtype': 'F32', 'shape': [2, 16], 'data_offsets': [128, 256]
            }
        }).encode()
        weights = len(header).to_bytes(8, 'little') + header + bytes(256)
        self.files = {
            'metrics.json': metrics, 'data_counts.json': counts,
            'bundle_receipt.json': dict(
                bundle_sha256=sha(self.bundle), manifest=self.manifest,
                config=dict(model=MODEL, revision=REVISION, seed=SEED,
                            epochs=6, per_class=100, strategy_repeat=5)
            ),
            'trainer_state.json': dict(epoch=2, global_step=12, best_metric=1.0,
                                       best_model_checkpoint='checkpoint-12'),
            'adapter/adapter_config.json': dict(
                base_model_name_or_path=MODEL, peft_type='LORA', task_type='CAUSAL_LM',
                r=16, lora_alpha=32, target_modules=[
                    'q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj'
                ]
            ),
            'adapter/adapter_model.safetensors': weights,
        }

    def write(self):
        with zipfile.ZipFile(self.result, 'w') as z:
            for name, value in self.files.items():
                z.writestr(name, value if isinstance(value, bytes) else json.dumps(value))
        return self.result

    def reject(self, message):
        with self.assertRaisesRegex(ValueError, message):
            verify(self.bundle, self.write())

    def test_valid_result_is_aggregate_only_and_not_approved(self):
        report = verify(self.bundle, self.write())
        self.assertTrue(report['receipt_consistent'])
        self.assertFalse(report['production_approved'])
        self.assertEqual(report['metrics']['adapter']['strategy']['rubric_pass'], 1)
        self.assertNotIn('predictions', json.dumps(report))
        self.assertEqual(report['adapter']['sha256'],
                         hashlib.sha256(self.files['adapter/adapter_model.safetensors']).hexdigest())

    def test_bundle_hash_must_match(self):
        self.files['bundle_receipt.json']['bundle_sha256'] = 'f' * 64
        self.reject('bundle does not match')

    def test_revision_must_match(self):
        self.files['metrics.json']['revision'] = 'other'
        self.reject('revision or seed')

    def test_reported_score_recounted(self):
        self.files['metrics.json']['adapter_generation']['industry']['accuracy'] = .5
        self.reject('inconsistent aggregate accuracy')

    def test_unsupported_strategy_claim_not_accepted(self):
        prediction = self.files['metrics.json']['adapter_generation']['strategy']['predictions'][0]
        prediction['response'] = prediction['response'].replace('Seek consent', 'Seek consent guaranteed')
        self.reject('Strategy prediction mismatch')

    def test_missing_or_unknown_test_id(self):
        self.files['metrics.json']['baseline_generation']['industry']['predictions'][0]['id'] = 'fake'
        self.reject('unknown test IDs')

    def test_state_must_match(self):
        self.files['trainer_state.json']['global_step'] = 1
        self.reject('trainer state')

    def test_training_presentation_count_must_match(self):
        self.files['data_counts.json']['train']['total_presentations_per_epoch'] = 500
        self.reject('presentation count')

    def test_production_cannot_be_self_approved(self):
        self.files['metrics.json']['production_approved'] = True
        self.reject('cannot approve production')

    def test_nonfinite_loss_rejected(self):
        self.files['metrics.json']['adapter_test_loss']['test_strategy_loss'] = float('nan')
        self.reject('Non-finite')

    def test_missing_adapter_rejected(self):
        del self.files['adapter/adapter_model.safetensors']
        self.reject('Missing required')

    def test_truncated_adapter_rejected(self):
        self.files['adapter/adapter_model.safetensors'] = self.files[
            'adapter/adapter_model.safetensors'][:-1]
        self.reject('byte length mismatch')

    def test_wrong_parameter_count_rejected(self):
        self.files['metrics.json']['trainable_parameters'] += 1
        self.reject('parameter count differs')

    def test_trainer_args_are_opaque_and_never_deserialized(self):
        self.files['adapter/training_args.bin'] = b'not a pickle'
        report = verify(self.bundle, self.write())
        self.assertTrue(report['ignored_opaque_trainer_args'])

    def test_oversized_trainer_args_rejected(self):
        self.files['adapter/training_args.bin'] = bytes(64 * 1024 + 1)
        self.reject('Oversized opaque trainer arguments')

    def test_other_binary_member_rejected(self):
        self.files['adapter/other.bin'] = b'not executed'
        self.reject('Unexpected result archive member')

    def test_unexpected_archive_member_rejected(self):
        self.files['../malicious.py'] = b'not executed'
        self.reject('Unexpected result archive member')
