"""Persistent local dense-vector baseline; intended for small reviewed corpora."""
import json
import math
import sqlite3
from pathlib import Path
from typing import Protocol
from .retrieval import Chunk

class Embedder(Protocol):
    model_id: str
    def encode(self, texts: list[str]) -> list[list[float]]: ...

def normalize(values):
    vector = [float(v) for v in values]
    if not vector or not all(math.isfinite(v) for v in vector):
        raise ValueError('Invalid embedding')
    norm = math.sqrt(sum(v*v for v in vector))
    if not norm or not math.isfinite(norm):
        raise ValueError('Invalid embedding norm')
    return [v/norm for v in vector]

class VectorIndex:
    def __init__(self, path: Path, embedder: Embedder):
        self.path = path
        self.embedder = embedder
        with sqlite3.connect(path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS chunks (model TEXT, source TEXT, offset INTEGER, title TEXT, url TEXT, body TEXT, vector TEXT, PRIMARY KEY(model,source,offset))')

    def replace_source(self, source: str, chunks: list[Chunk]):
        if any(c.source_id != source for c in chunks):
            raise ValueError('Source mismatch')
        vectors = self.embedder.encode([c.text for c in chunks]) if chunks else []
        if len(vectors) != len(chunks):
            raise ValueError('Embedding count mismatch')
        vectors = [normalize(v) for v in vectors]
        if len({len(v) for v in vectors}) > 1:
            raise ValueError('Embedding dimension mismatch')
        with sqlite3.connect(self.path) as db:
            db.execute('DELETE FROM chunks WHERE model=? AND source=?',(self.embedder.model_id,source))
            db.executemany('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)',[(self.embedder.model_id,c.source_id,c.offset,c.title,c.url,c.text,json.dumps(v)) for c,v in zip(chunks,vectors)])

    def search(self, query: str, k: int = 5):
        if not 1 <= k <= 50:
            raise ValueError('Invalid k')
        encoded = self.embedder.encode([query])
        if len(encoded) != 1:
            raise ValueError('Invalid query embedding count')
        q = normalize(encoded[0])
        with sqlite3.connect(self.path) as db:
            rows = db.execute('SELECT source,offset,title,url,body,vector FROM chunks WHERE model=?',(self.embedder.model_id,)).fetchall()
        hits = []
        for source,offset,title,url,body,raw in rows:
            v = json.loads(raw)
            if len(v) != len(q):
                raise ValueError('Embedding dimension mismatch; rebuild index')
            score = sum(a*b for a,b in zip(q,v))
            hits.append((Chunk(source,title,url,offset,body),score))
        return sorted(hits,key=lambda h:(-h[1],h[0].source_id,h[0].offset))[:k]
