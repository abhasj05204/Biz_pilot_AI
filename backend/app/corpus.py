"""Load explicitly reviewed UTF-8 documents from a local manifest."""
import json
import hashlib
from pathlib import Path
from urllib.parse import urlparse
from .retrieval import Document, chunk_document

def load_corpus(manifest: Path, *, allow_private_evaluation: bool = False):
    root = manifest.parent.resolve()
    data = json.loads(manifest.read_text(encoding='utf-8'))
    if data.get('purpose') == 'private_evaluation' and not allow_private_evaluation:
        raise ValueError('Private evaluation corpus is not approved for runtime use')
    seen = set()
    for item in data['documents']:
        if item.get('approved_for_use') is not True or not item.get('license'):
            raise ValueError('Document must have reviewed permission')
        if not allow_private_evaluation and (item.get('release_approved') is False or item.get('approved_for_external_provider') is False):
            raise ValueError('Source is not approved for runtime use')
        source = item['source_id']
        if not source or source in seen:
            raise ValueError('Missing or duplicate source ID')
        seen.add(source)
        url = urlparse(item['url'])
        if url.scheme not in ('http','https') or not url.netloc:
            raise ValueError('Invalid provenance URL')
        path = (root/item['path']).resolve()
        if not path.is_relative_to(root) or path.suffix.lower() != '.txt':
            raise ValueError('Only local corpus text files permitted')
        if path.stat().st_size > 2_000_000:
            raise ValueError('Document too large')
        data_bytes = path.read_bytes().replace(b'\r\n', b'\n')
        if 'sha256' in item and hashlib.sha256(data_bytes).hexdigest() != item['sha256']:
            raise ValueError('Corpus hash mismatch')
        body = data_bytes.decode('utf-8')
        if not body.strip():
            raise ValueError('Empty document')
        scope = item.get('scope','')
        if not isinstance(scope,str) or len(scope)>2000:
            raise ValueError('Invalid source scope')
        yield Document(source,item['title'],item['url'],body,scope)

def ingest(manifest, index):
    documents = list(load_corpus(manifest))
    for doc in documents:
        index.replace_source(doc.source_id,chunk_document(doc))
    return len(documents)
