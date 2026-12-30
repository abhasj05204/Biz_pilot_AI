"""F10 source audit. Outputs aggregate metadata only; never publishes private rows,
source texts, private path names or credentials.

Run from backend:
  python evaluation/audit_f10_data.py
  python evaluation/audit_f10_data.py --snapshot /private/market.sqlite3
The snapshot option uses the owner's reviewed F04 receipt in the same directory.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
from app.corpus import load_corpus
from app.retrieval import chunk_document
from app.rag_service import load_index
from evaluation.verify_f04_runtime import verify

def audit(root=ROOT, snapshot=None):
    root = Path(root)
    manifest = root / 'rag/knowledge/manifest.json'
    items = json.loads(manifest.read_text(encoding='utf-8'))['documents']
    docs = list(load_corpus(manifest))
    if len(docs) != len(items):
        raise ValueError('Corpus count mismatch')
    if len({item['path'] for item in items}) != len(items):
        raise ValueError('Duplicate paths in corpus')
    for item in items:
        # Explicitly require the recorded digest, not just optional runtime validation.
        expected = item.get('sha256')
        data = (manifest.parent / item['path']).read_bytes().replace(b'\r\n', b'\n')
        if not expected or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('Missing or incorrect reviewed corpus digest')
    index = load_index(str(manifest), 'lexical')
    probes = ['cash flow and runway', 'customer validation', 'pricing experiments',
              'market entry and distribution', 'competitive advantage']
    # Purpose: ensure the loaded index returns valid references, not to score answer quality.
    known_ids = {d.source_id for d in docs}
    hits = 0
    for query in probes:
        result = index.search(query, k=3)
        if not result or any(c.source_id not in known_ids for c, _ in result):
            raise ValueError('Runtime index source reference invalid')
        hits += len(result)
    sources = json.loads((root / 'data/source_registry.json').read_text(encoding='utf-8'))['sources']
    if len({s['id'] for s in sources}) != len(sources):
        raise ValueError('Duplicate source registry IDs')
    return {
        'knowledge': {
            'documents': len(docs), 'hashes_verified': len(items),
            'chunks': sum(len(chunk_document(d)) for d in docs),
            'words': sum(len(d.text.split()) for d in docs),
            'runtime_index': 'lexical', 'runtime_probe_count': len(probes),
            'runtime_hits_with_valid_source_ids': hits,
            'approved_for_training': sum(s.get('approved_for_training') is True for s in items),
            'explicit_release_approved': sum(s.get('release_approved') is True for s in items),
        },
        'registry': {
            'entries': len(sources),
            'status_counts': dict(Counter(s['status'] for s in sources)),
            'approved_for_training': sum(s.get('approved_for_training') is True for s in sources),
            'approved_for_rag': sum(s.get('approved_for_rag') is True for s in sources),
            'explicit_release_approved': sum(s.get('release_approved') is True for s in sources),
        },
        'historical_market_snapshot': verify(snapshot) if snapshot else {
            'status': 'not provided', 'runtime': 'abstain until owner configures reviewed snapshot'
        },
        'scope': 'Developer-side audit only. No private data exported; no public deployment permission inferred.'
    }

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--snapshot', help='Owner-reviewed SQLite path; optional')
    args = parser.parse_args()
    print(json.dumps(audit(snapshot=args.snapshot), indent=2))
