"""Versioned, atomic SQLite vector cache for a strictly local corpus.

Only vector values and opaque fingerprints are persisted; authoritative text
and citation metadata are reloaded from the reviewed manifest on every load.
"""
import hashlib
import json
import math
import sqlite3
from pathlib import Path
from .vector_index import normalize

SCHEMA_VERSION = 1


def fingerprint_chunks(chunks):
    payload = [[c.source_id, c.offset, c.title, c.url, c.text, c.scope] for c in chunks]
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


class VectorSnapshot:
    def __init__(self, path):
        self.path = Path(path)
        if not self.path.parent.is_dir():
            raise ValueError('Vector index directory must exist')

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        try:
            db.execute('CREATE TABLE IF NOT EXISTS vector_snapshot ('
                       'id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL, '
                       'corpus TEXT NOT NULL, model TEXT NOT NULL, count INTEGER NOT NULL, '
                       'dimensions INTEGER NOT NULL, checksum TEXT NOT NULL, vectors TEXT NOT NULL)')
        except Exception:
            db.close()
            raise
        return db

    def load(self, corpus, model, count):
        from contextlib import closing
        with closing(self._connect()) as db:
            row = db.execute('SELECT version,corpus,model,count,dimensions,checksum,vectors '
                             'FROM vector_snapshot WHERE id=1').fetchone()
        if row is None or row[:4] != (SCHEMA_VERSION, corpus, model, count):
            return None
        dims, checksum, raw = row[4:]
        if hashlib.sha256(raw.encode()).hexdigest() != checksum or not 1 <= dims <= 8192:
            raise ValueError('Vector cache checksum or dimension mismatch; rebuild index')
        try:
            vectors = json.loads(raw)
            if len(vectors) != count or any(len(v) != dims for v in vectors):
                raise ValueError('Vector cache shape mismatch')
            for v in vectors:
                if not all(math.isfinite(x) for x in v) or not math.isclose(
                    sum(x*x for x in v), 1.0, rel_tol=1e-6, abs_tol=1e-6
                ):
                    raise ValueError('Invalid cached vector')
        except (TypeError, KeyError, OverflowError, json.JSONDecodeError) as exc:
            raise ValueError('Invalid vector cache') from exc
        return vectors

    def replace(self, corpus, model, vectors):
        from contextlib import closing
        normalized = [normalize(v) for v in vectors]
        if not normalized or len({len(v) for v in normalized}) != 1:
            raise ValueError('Cannot persist empty or inconsistent vector snapshot')
        raw = json.dumps(normalized, separators=(',', ':'), allow_nan=False)
        checksum = hashlib.sha256(raw.encode()).hexdigest()
        with closing(self._connect()) as db, db:
            db.execute('INSERT OR REPLACE INTO vector_snapshot VALUES (1,?,?,?,?,?,?,?)',
                       (SCHEMA_VERSION, corpus, model, len(normalized), len(normalized[0]), checksum, raw))
        return normalized
