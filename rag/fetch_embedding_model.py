"""Acquire the exact reviewed public model into a new local, non-repo directory."""
import argparse
import hashlib
import json
from pathlib import Path

REGISTRY = Path(__file__).with_name('embedding_model_registry.json')


def verify_model(path):
    receipt = json.loads(REGISTRY.read_text(encoding='utf-8'))
    for name, entry in receipt['files'].items():
        file = path / name
        if file.stat().st_size != entry['bytes']:
            raise ValueError(f'Model file size mismatch: {name}')
        with file.open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != entry['sha256']:
                raise ValueError(f'Model file hash mismatch: {name}')
    actual = {f.relative_to(path).as_posix() for f in path.rglob('*') if f.is_file()
              and not any(part.startswith('.') for part in f.relative_to(path).parts)}
    if actual != set(receipt['files']):
        raise ValueError('Unexpected model files')
    return receipt


def fetch(path):
    from huggingface_hub import snapshot_download

    path = path.resolve()
    if path.is_relative_to(REGISTRY.resolve().parents[1]) or path.exists():
        raise ValueError('Choose a new model directory outside the repository')
    receipt = json.loads(REGISTRY.read_text(encoding='utf-8'))
    snapshot_download(repo_id=receipt['repository'], revision=receipt['revision'],
                      allow_patterns=list(receipt['files']), local_dir=path)
    return verify_model(path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    receipt = verify_model(args.directory) if args.verify_only else fetch(args.directory)
    print(f"Verified {receipt['repository']} at {receipt['revision']}")
