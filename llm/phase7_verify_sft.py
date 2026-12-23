"""Offline consistency checks for the targeted SFT archive, without inference."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import zipfile

from phase6_verify_gpu_result import read_json, verify_adapter, require
from phase7_gpu_compare import cohorts, report, canonical, digest, WEIGHTS_SIZE
from phase7_sft_data import build
from phase7_sft_train import receipt

NAMES = {'adapter/adapter_config.json', 'adapter/adapter_model.safetensors',
         'metrics.json', 'run_receipt.json'}


def verify(path):
    require(path.stat().st_size <= 128 * 1024**2, 'Oversized archive')
    rows = list(build())
    with zipfile.ZipFile(path) as z:
        require(len(z.infolist()) == len(NAMES) and set(z.namelist()) == NAMES,
                'Unexpected or duplicate archive members')
        require(z.getinfo('adapter/adapter_model.safetensors').file_size == WEIGHTS_SIZE,
                'Unexpected adapter size')
        config = read_json(z, 'run_receipt.json')
        metrics = read_json(z, 'metrics.json')
        require(config == receipt(rows, 2, 2) == metrics['config'],
                'Unexpected dataset or run settings')
        require(metrics['production_approved'] is False, 'Unexpected approval')
        adapter = verify_adapter(z)
        require(adapter['parameter_count'] == metrics['trainable_parameters'] == 18464768,
                'Wrong parameter count')
        require(metrics['epochs_completed'] == 2 and metrics['global_steps'] == 250,
                'Incomplete planned run')
        history = [entry for entry in metrics['history'] if 'eval_loss' in entry]
        require([h['step'] for h in history] == [50, 100, 150, 200, 250],
                'Unexpected evaluation schedule')
        require(all(type(h['eval_loss']) in (float, int) and math.isfinite(h['eval_loss'])
                    and h['eval_loss'] >= 0 for h in history), 'Invalid validation loss')
        best = min(history, key=lambda h: h['eval_loss'])
        require(metrics['best_validation_loss'] == best['eval_loss']
                and metrics['best_checkpoint'] == f"checkpoint-{best['step']}",
                'Incorrect checkpoint selection')
        groups = {**cohorts(), 'new_test': [r for r in rows if r['split'] == 'test']}
        require(set(metrics['cohorts']) == set(groups), 'Unexpected cohorts')
        verified = {}
        for name, group in groups.items():
            c = metrics['cohorts'][name]
            label_hash = hashlib.sha256(canonical(group).encode()).hexdigest()
            require(c['rows'] == len(group) and c['sha256'] == label_hash,
                    'Cohort mismatch: ' + name)
            predictions = c['predictions']
            require(set(predictions) == {'base', 'adapter'}, 'Unexpected prediction roles')
            require(all(isinstance(p, str) for d in predictions.values() for p in d.values()),
                    'Non-text prediction')
            computed = report(group, predictions['base'], predictions['adapter'])
            computed['fresh_adapter'] = computed.pop('prior_adapter')
            require(all(c[k] == v for k, v in computed.items()), 'Score mismatch: ' + name)
            verified[name] = {'rows': len(group), 'sha256': label_hash, **computed}
        require(z.testzip() is None, 'Archive CRC failure')
    return {'result_sha256': digest(path), 'adapter': adapter, 'config': config,
            'reported_runtime': {k: metrics[k] for k in ('gpu', 'dtype', 'torch', 'transformers',
                                 'peft', 'seconds', 'epochs_completed', 'global_steps',
                                 'best_validation_loss', 'best_checkpoint')},
            'validation_history': [{'step': h['step'], 'loss': h['eval_loss']} for h in history],
            'cohorts': verified, 'production_approved': False,
            'limitations': ['Offline consistency check; no independent GPU inference or attestation.',
                            'New test shares training templates; frozen cohorts are developer-authored.',
                            'Scores measure structured action contracts, not business advice quality.']}


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('archive', type=Path)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    result = verify(args.archive)
    with args.output.open('x') as f:
        json.dump(result, f, indent=2, allow_nan=False)
