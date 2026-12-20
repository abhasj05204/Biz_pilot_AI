"""Local lexical RAG service using a reviewed manifest; dense index is optional offline."""
from functools import lru_cache
from pathlib import Path
from .corpus import load_corpus
from .retrieval import LexicalIndex, chunk_document

@lru_cache(maxsize=4)
def load_index(manifest: str, mode: str = 'lexical', model_path: str | None = None):
    chunks = [chunk for doc in load_corpus(Path(manifest)) for chunk in chunk_document(doc)]
    if not chunks:
        raise ValueError('No reviewed corpus documents')
    if mode == 'lexical':
        return LexicalIndex(chunks)
    if mode not in ('dense','hybrid') or not model_path:
        raise ValueError('Local embedding model required')
    from .dense_retrieval import LocalEmbedder, DenseIndex, HybridIndex
    dense = DenseIndex(chunks, LocalEmbedder(model_path))
    return dense if mode == 'dense' else HybridIndex(LexicalIndex(chunks), dense)
