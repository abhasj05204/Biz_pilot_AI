"""Local lexical retrieval baseline, not a dense embedding index."""
from dataclasses import dataclass
from collections import Counter
import math
import re

@dataclass(frozen=True)
class Document:
    source_id: str
    title: str
    url: str
    text: str
    scope: str = ""

@dataclass(frozen=True)
class Chunk:
    source_id: str
    title: str
    url: str
    offset: int
    text: str
    scope: str = ""

def chunk_document(doc: Document, size: int = 180, overlap: int = 30) -> list[Chunk]:
    if not 0 <= overlap < size:
        raise ValueError('Require 0 <= overlap < size')
    words = doc.text.split()
    chunks = []
    for start in range(0,len(words),size-overlap):
        chunks.append(Chunk(doc.source_id,doc.title,doc.url,start,' '.join(words[start:start+size]),doc.scope))
        if start+size >= len(words):
            break
    return chunks

def tokens(text: str) -> list[str]:
    return re.findall(r'\w+',text.casefold())

class LexicalIndex:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = list(chunks)
        self.counts = [Counter(tokens(c.text)) for c in chunks]
        df = Counter(term for counts in self.counts for term in counts)
        self.idf = {term: math.log((1+len(chunks))/(1+n))+1 for term,n in df.items()}
        self.postings = {}
        for i, counts in enumerate(self.counts):
            weights = {t:n*self.idf[t] for t,n in counts.items()}
            norm = math.sqrt(sum(v*v for v in weights.values()))
            if norm:
                for term, weight in weights.items():
                    self.postings.setdefault(term, []).append((i, weight/norm))

    def search(self, query: str, k: int = 5) -> list[tuple[Chunk,float]]:
        if k < 1:
            raise ValueError('k must be positive')
        q = {t:n*self.idf[t] for t,n in Counter(tokens(query)).items() if t in self.idf}
        qnorm = math.sqrt(sum(v*v for v in q.values()))
        if not qnorm:
            return []
        scores = {}
        for term, weight in q.items():
            for i, normalized in self.postings[term]:
                scores[i] = scores.get(i, 0.0) + weight*normalized/qnorm
        hits = [(self.chunks[i],score) for i,score in scores.items()]
        return sorted(hits,key=lambda h:(-h[1],h[0].source_id,h[0].offset))[:k]
