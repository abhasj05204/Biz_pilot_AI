"""Offline receipt and generation-score checks; never load the returned model.

Pass the original private input ZIP and the completed GPU result ZIP. Output
only aggregate, reproducible counts and receipt hashes. This is consistency
checking, not independent inference, attestation of GPU use or release approval.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import tempfile
import zipfile

from phase6_gpu_qlora import MODEL, REVISION, SEED, load_bundle, select, sha, score_strategy

REQUIRED = {
    'metrics.json', 'data_counts.json', 'bundle_receipt.json', 'trainer_state.json',
    'adapter/adapter_model.safetensors', 'adapter/adapter_config.json',
}
MAX_RESULT_BYTES = 256 * 1024 * 1024
MAX_JSON_BYTES = 8 * 1024 * 1024
# Trainer.save_model includes pickled training arguments; never deserialize.
OPAQUE_TRAINER_ARGS = "adapter/training_args.bin"
MAX_TRAINER_ARGS_BYTES = 64 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(z, name):
    require(z.getinfo(name).file_size <= MAX_JSON_BYTES, 'Oversized JSON: ' + name)

    def unique_pairs(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), 'Duplicate JSON key: ' + name)
        return obj

    def reject_constant(value):
        raise ValueError('Non-finite JSON constant: ' + name)

    value = json.loads(z.read(name), object_pairs_hook=unique_pairs,
                       parse_constant=reject_constant)
    require(isinstance(value, dict), 'Expected JSON object: ' + name)
    return value


def finite_nonnegative(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def verify_summary(task, report, examples):
    predictions = report['predictions']
    require(isinstance(predictions, list), 'Invalid predictions')
    ids = [p['id'] for p in predictions]
    require(len(ids) == len(set(ids)) and set(ids) == set(examples),
            f'{task}: missing, duplicate or unknown test IDs')
    summary = {'rows': len(ids)}
    require(len(ids) > 0, f'{task}: empty test set')
    if task == 'industry':
        correct = india_correct = india_rows = 0
        for p in predictions:
            r = examples[p['id']]
            require(isinstance(p['response'], str), 'Invalid industry response')
            match = p['response'].strip().strip('.').casefold() == r['industry'].casefold()
            require(p['industry'] == r['industry'] and p['india'] is r['india']
                    and p['correct'] is match, 'Industry prediction mismatch')
            correct += match
            india_rows += r['india']
            india_correct += r['india'] and match
        summary.update(correct=correct, accuracy=correct / len(ids),
                       india_rows=india_rows, india_correct=india_correct)
    else:
        schemas = hits = passes = 0
        for p in predictions:
            require(isinstance(p['response'], str), 'Invalid strategy response')
            score = score_strategy(p['response'], examples[p['id']])
            require(type(p['hits']) is int and p['hits'] == score['hits']
                    and p['schema'] is score['schema'] and p['pass'] is score['pass'],
                    'Strategy prediction mismatch')
            schemas += score['schema']
            passes += score['pass']
            hits += score['hits']
        summary.update(schema_pass=schemas, rubric_pass=passes,
                       rubric_rate=passes / len(ids), field_hits=hits,
                       field_total=3 * len(ids))
    for key, value in summary.items():
        reported = report.get(key)
        require(type(reported) in (int, float) and reported == value,
                f'{task}: inconsistent aggregate {key}')
    return summary


def verify_adapter(z):
    config = read_json(z, 'adapter/adapter_config.json')
    require(config.get('base_model_name_or_path') == MODEL
            and config.get('peft_type') == 'LORA'
            and config.get('task_type') == 'CAUSAL_LM'
            and config.get('r') == 16 and config.get('lora_alpha') == 32,
            'Adapter configuration does not match the GPU runner')
    require(set(config.get('target_modules', [])) ==
            {'q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj'},
            'Unexpected adapter target modules')
    # Read only the bounded safe tensor header and stream a checksum. Do not
    # deserialize tensors or import anything contained in the result.
    name = 'adapter/adapter_model.safetensors'
    size = z.getinfo(name).file_size
    with z.open(name) as f:
        first = f.read(8)
        header_size = int.from_bytes(first, 'little')
        require(len(first) == 8 and 0 < header_size <= 1024 * 1024
                and header_size + 8 < size, 'Invalid safe tensor header length')
        header_bytes = f.read(header_size)
        header = json.loads(header_bytes)
        require(isinstance(header, dict), 'Invalid safe tensor header')
        tensors = {k: v for k, v in header.items() if k != '__metadata__'}
        require(bool(tensors), 'Empty adapter')
        ranges = []
        parameter_count = 0
        pairs = {}
        for name, tensor in tensors.items():
            require(isinstance(tensor, dict) and ('lora_A' in name or 'lora_B' in name),
                    'Unexpected adapter tensor')
            shape = tensor.get('shape', [])
            dtype_size = {'F32': 4, 'F16': 2, 'BF16': 2}.get(tensor.get('dtype'))
            require(dtype_size and len(shape) == 2
                    and all(type(n) is int and n > 0 for n in shape),
                    'Unexpected adapter tensor shape/dtype')
            member = 'lora_A' if 'lora_A' in name else 'lora_B'
            rank = shape[0] if member == 'lora_A' else shape[1]
            require(rank == 16, 'Adapter tensor rank mismatch')
            pair = name.replace(member, 'lora_pair')
            pairs.setdefault(pair, set()).add(member)
            parameter_count += math.prod(shape)
            start, stop = tensor['data_offsets']
            require(type(start) is int and type(stop) is int
                    and start >= 0 and stop - start == math.prod(shape) * dtype_size,
                    'Invalid adapter offsets')
            ranges.append((start, stop))
        require(all(members == {'lora_A', 'lora_B'} for members in pairs.values()),
                'Missing paired LoRA tensor')
        end = 0
        for start, stop in sorted(ranges):
            require(start == end, 'Overlapping or missing adapter data')
            end = stop
        require(end == size - 8 - header_size, 'Adapter byte length mismatch')
        digest = hashlib.sha256(first + header_bytes)
        for block in iter(lambda: f.read(1024 * 1024), b''):
            digest.update(block)
    return {'sha256': digest.hexdigest(), 'size_bytes': size, 'tensor_count': len(tensors),
            'parameter_count': parameter_count}


def verify(bundle, result):
    with zipfile.ZipFile(bundle) as original:
        require(len(original.namelist()) == len(set(original.namelist())),
                'Duplicate input archive member')
    with tempfile.TemporaryDirectory() as tmp:
        rows, manifest = load_bundle(bundle, Path(tmp) / 'input')
    test = {
        'industry': {r['id']: r for r in select(
            [r for r in rows['test'] if r['task'] == 'industry'], 3)},
        'strategy': {r['id']: r for r in rows['test'] if r['task'] == 'strategy'},
    }
    bundle_hash = sha(bundle)
    with zipfile.ZipFile(result) as z:
        names = z.namelist()
        require(len(names) == len(set(names)), 'Duplicate result archive member')
        require(REQUIRED <= set(names), 'Missing required result artifact')
        require(len(names) <= 32 and sum(f.file_size for f in z.infolist()) <= MAX_RESULT_BYTES,
                'Oversized result archive')
        for name in names:
            if name == OPAQUE_TRAINER_ARGS:
                require(z.getinfo(name).file_size <= MAX_TRAINER_ARGS_BYTES,
                        'Oversized opaque trainer arguments')
                continue
            path = PurePosixPath(name)
            require(not path.is_absolute() and '..' not in path.parts and '\\' not in name
                    and (name in REQUIRED or (len(path.parts) == 2
                         and path.parts[0] == 'adapter'
                         and path.suffix in {'.json', '.txt', '.md', '.jinja'})),
                    'Unexpected result archive member')
        receipt = read_json(z, 'bundle_receipt.json')
        require(receipt.get('bundle_sha256') == bundle_hash and receipt.get('manifest') == manifest,
                'Original training bundle does not match result receipt')
        config = receipt['config']
        metrics = read_json(z, 'metrics.json')
        counts = read_json(z, 'data_counts.json')
        state = read_json(z, 'trainer_state.json')
        require(config.get('model') == metrics.get('model') == MODEL
                and config.get('revision') == metrics.get('revision') == REVISION
                and config.get('seed') == SEED, 'Model revision or seed mismatch')
        require(metrics.get('production_approved') is False,
                'An experimental receipt cannot approve production')
        require(counts == metrics.get('counts'), 'Data counts mismatch')
        cap, per_class, repeat = (config[k] for k in ('epochs', 'per_class', 'strategy_repeat'))
        require(all(type(v) is int for v in (cap, per_class, repeat))
                and 1 <= cap <= 12 and 10 <= per_class <= 1000 and 1 <= repeat <= 20,
                'Invalid training configuration')
        require(metrics.get('epoch_cap') == cap and
                finite_nonnegative(metrics.get('completed_epoch')) and
                0 < metrics['completed_epoch'] <= cap and
                metrics['completed_epoch'] == state.get('epoch') and
                type(metrics.get('global_steps')) is int and metrics['global_steps'] > 0
                and metrics['global_steps'] == state.get('global_step'),
                'Incomplete or inconsistent trainer state')
        require(finite_nonnegative(metrics.get('best_validation_strategy_loss'))
                and metrics['best_validation_strategy_loss'] == state.get('best_metric')
                and metrics.get('best_checkpoint')
                and metrics['best_checkpoint'] == state.get('best_model_checkpoint'),
                'Best checkpoint receipt mismatch')
        require(finite_nonnegative(metrics.get('seconds')) and metrics['seconds'] > 0
                and type(metrics.get('trainable_parameters')) is int
                and metrics['trainable_parameters'] > 0, 'Missing run metadata')
        # Recompute selection from the frozen input rather than trust counts.
        for split, split_rows in rows.items():
            selected = select([r for r in split_rows if r['task'] == 'industry'],
                              per_class if split == 'train' else 3)
            strategies = [r for r in split_rows if r['task'] == 'strategy']
            c = counts[split]
            require(c.get('industry') == len(selected)
                    and c.get('strategy') == len(strategies),
                    f'{split}: selected row count mismatch')
            if split == 'train':
                require(c.get('india_company_examples') == sum(r['india'] for r in selected)
                        and c.get('strategy_presentations_per_epoch') == len(strategies) * repeat
                        and type(c.get('book')) is int and c['book'] > 0
                        and c.get('total_presentations_per_epoch') ==
                        len(selected) + len(strategies) * repeat + c['book'],
                        'Training presentation count mismatch')
        summaries = {}
        for label in ('baseline', 'adapter'):
            generation = metrics[label + '_generation']
            require(set(generation) == set(test), 'Unexpected evaluation task')
            summaries[label] = {
                task: verify_summary(task, generation[task], test[task]) for task in test
            }
            loss = metrics[label + '_test_loss']
            for task in ('book', 'industry', 'strategy'):
                require(finite_nonnegative(loss.get('test_' + task + '_loss')),
                        f'{label}: missing or invalid {task} test loss')
        adapter = verify_adapter(z)
        require(adapter['parameter_count'] == metrics['trainable_parameters'],
                'Adapter parameter count differs from training receipt')
        require(z.testzip() is None, 'Result archive CRC failure')
    return {
        'model': MODEL, 'revision': REVISION, 'bundle_sha256': bundle_hash,
        'result_sha256': sha(result), 'adapter': adapter, 'metrics': summaries,
        'receipt_consistent': True, 'production_approved': False,
        'ignored_opaque_trainer_args': OPAQUE_TRAINER_ARGS in names,
        'limitations': [
            'Prediction strings rescored against provided frozen test bundle, not regenerated.',
            'Receipts do not attest GPU use or prove weights generated the recorded answers.',
            'Lexical strategy rubric and heuristic industry labels do not establish factuality.',
            'Independent founder, grounding and financial-tool evaluations remain required.',
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('result', type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.bundle, args.result), indent=2, allow_nan=False))
    except (ValueError, KeyError, TypeError, OSError, zipfile.BadZipFile) as exc:
        parser.exit(1, f'Result rejected: {exc}\n')


if __name__ == '__main__':
    main()
