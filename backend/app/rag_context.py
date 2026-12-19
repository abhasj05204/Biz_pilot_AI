"""Bounded evidence context for a future generation adapter."""
from .retrieval import Chunk

def build_context(hits: list[tuple[Chunk,float]], max_chars: int = 12000):
    evidence = []
    remaining = max_chars
    for chunk,score in hits:
        if score <= 0 or remaining <= 0:
            continue
        excerpt = chunk.text[:remaining]
        evidence.append({'evidence_id':f'E{len(evidence)+1}','source_id':chunk.source_id,'title':chunk.title,'url':chunk.url,'word_offset':chunk.offset,'excerpt':excerpt})
        remaining -= len(excerpt)
    return evidence

def validate_citations(citations: list[str], evidence: list[dict]):
    allowed = {item['evidence_id'] for item in evidence}
    if not set(citations) <= allowed:
        raise ValueError('Unknown evidence reference')
