"""Local lexical RAG service using a reviewed manifest; dense index is optional offline."""
from functools import lru_cache
from pathlib import Path
from .corpus import load_corpus
from .retrieval import LexicalIndex, chunk_document

@lru_cache(maxsize=4)
def load_index(manifest: str):
    chunks = [chunk for doc in load_corpus(Path(manifest)) for chunk in chunk_document(doc)]
    if not chunks:
        raise ValueError('No reviewed corpus documents')
    return LexicalIndex(chunks)
