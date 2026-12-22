"""Local RAG service with rights-checked corpus and optional persisted vectors."""
from functools import lru_cache
import sqlite3
from pathlib import Path
from .corpus import load_corpus
from .retrieval import LexicalIndex, chunk_document


def load_index(manifest: str, mode: str = 'lexical', model_path: str | None = None,
               index_path: str | None = None):
    # Recheck rights and content before reusing any index, including from disk.
    documents = tuple(load_corpus(Path(manifest)))
    model_id = None
    if mode in ('dense', 'hybrid'):
        if not model_path:
            raise ValueError('Local embedding model required')
        from .dense_retrieval import model_fingerprint
        model_path = str(Path(model_path).resolve())
        model_id = model_fingerprint(model_path)
    return _index(documents, mode, model_path, model_id, index_path)


def build_index(documents, mode='lexical', embedder=None, index_path=None):
    """Construct an index from an explicit, already validated document sequence.

    Offline evaluation calls this separately; serving always calls load_index.
    """
    chunks = [chunk for doc in documents for chunk in chunk_document(doc)]
    if not chunks:
        raise ValueError('No reviewed corpus documents')
    if mode == 'lexical':
        return LexicalIndex(chunks)
    if mode not in ('dense','hybrid') or embedder is None:
        raise ValueError('Local embedding model required')
    from .dense_retrieval import DenseIndex, HybridIndex
    from .vector_snapshot import VectorSnapshot
    try:
        dense = DenseIndex(chunks, embedder, VectorSnapshot(index_path) if index_path else None)
    except sqlite3.Error as exc:
        raise ValueError('Vector cache unavailable; rebuild or select a fresh cache path') from exc
    return dense if mode == 'dense' else HybridIndex(LexicalIndex(chunks), dense)


@lru_cache(maxsize=4)
def _index(documents, mode, model_path, model_id, index_path):
    if mode == 'lexical':
        return build_index(documents)
    if mode not in ('dense', 'hybrid'):
        raise ValueError('Unknown retrieval mode')
    from .dense_retrieval import LocalEmbedder
    return build_index(documents, mode, LocalEmbedder(model_path, model_id), index_path)
