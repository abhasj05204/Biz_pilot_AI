"""Bounded, source-diverse evidence and provenance for grounded planning."""
from .retrieval import Chunk

PLAN_FACETS = (
    'target customer market validation competitive alternatives',
    'revenue model pricing contribution economics',
    'go to market acquisition launch channels sales',
    'operational risk scaling cash readiness',
)


def retrieve_plan_hits(index, idea, model='', *, limit=8):
    """Balance idea relevance with one pass per planning facet.

    A positive retrieval score is not proof of factual answerability.
    Rank each facet separately rather than blending unlike score scales.
    """
    if not 1 <= limit <= 12:
        raise ValueError('Invalid evidence limit')
    anchor = f'{idea} {model}'.strip()
    if not anchor:
        return []
    queries = [anchor, *(f'{anchor} {facet}' for facet in PLAN_FACETS)]
    ranked = [index.search(q, k=5) for q in queries]
    result, sources = [], set()
    for rank in range(5):
        for hits in ranked:
            if rank >= len(hits):
                continue
            chunk, score = hits[rank]
            if chunk.source_id in sources or score <= 0:
                continue
            result.append((chunk, score))
            sources.add(chunk.source_id)
            if len(result) == limit:
                return result
    return result


def build_context(hits: list[tuple[Chunk,float]], max_chars: int = 12000):
    if max_chars < 1:
        raise ValueError('Positive evidence budget required')
    evidence, seen = [], set()
    remaining = max_chars
    for chunk,score in hits:
        key = (chunk.source_id,chunk.offset)
        if score <= 0 or remaining <= 0 or key in seen:
            continue
        # Scope is explicit metadata (not instructions or factual evidence).
        available = remaining - len(chunk.scope)
        if available <= 0:
            continue
        excerpt = chunk.text[:available]
        if not excerpt.strip():
            continue
        evidence.append({'evidence_id':f'E{len(evidence)+1}','source_id':chunk.source_id,
                         'title':chunk.title,'url':chunk.url,'word_offset':chunk.offset,
                         'excerpt':excerpt,'scope':chunk.scope})
        remaining -= len(excerpt)+len(chunk.scope)
        seen.add(key)
    return evidence


def validate_citations(citations: list[str], evidence: list[dict]):
    allowed = {item['evidence_id'] for item in evidence}
    if not set(citations) <= allowed:
        raise ValueError('Unknown evidence reference')
