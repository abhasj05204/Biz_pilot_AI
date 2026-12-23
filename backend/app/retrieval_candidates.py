"""Experimental rankers for offline comparison; not registered in load_index."""
from collections import Counter
import math
from .retrieval import tokens


class BM25Index:
    """Standard positive-IDF BM25 with fixed, untuned parameters."""
    def __init__(self,chunks,k1=1.2,b=.75):
        self.chunks=list(chunks)
        if not self.chunks or not math.isfinite(k1) or k1<=0 or not 0<=b<=1:
            raise ValueError('Invalid BM25 configuration')
        counts=[Counter(tokens(c.text)) for c in self.chunks]
        lengths=[sum(c.values()) for c in counts]
        average=sum(lengths)/len(lengths)
        if not average:
            raise ValueError('Empty token corpus')
        df=Counter(term for c in counts for term in c)
        self.postings={}
        for i,terms in enumerate(counts):
            norm=k1*(1-b+b*lengths[i]/average)
            for term,tf in terms.items():
                idf=math.log1p((len(counts)-df[term]+.5)/(df[term]+.5))
                self.postings.setdefault(term,[]).append((i,idf*tf*(k1+1)/(tf+norm)))

    def search(self,query,k=5):
        if type(k) is not int or k<1:
            raise ValueError('Invalid k')
        scores={}
        for term in sorted(set(tokens(query))):
            for i,weight in self.postings.get(term,()):
                scores[i]=scores.get(i,0.)+weight
        # Stable tie break by source then offset.
        return sorted(((self.chunks[i],s) for i,s in scores.items()),
                      key=lambda x:(-x[1],x[0].source_id,x[0].offset))[:k]


class SourceAwareHybrid:
    """Experimental source-level RRF. Do not interpret its score as confidence.

    Only finite positive hits contribute. Repeated chunks from one source
    cannot vote twice within a modality. Keep one best-ranked excerpt per
    source, rather than returning several near-duplicate passages.
    """
    def __init__(self,lexical,dense):
        self.indices=(lexical,dense)

    def search(self,query,k=5):
        if type(k) is not int or k<1:
            raise ValueError('Invalid k')
        totals={}
        representatives={}
        for index in self.indices:
            seen=set()
            for chunk,score in index.search(query,k=max(20,k)):
                if not math.isfinite(score) or score<=0 or chunk.source_id in seen:
                    continue
                seen.add(chunk.source_id)
                rank=len(seen)
                contribution=1/(60+rank)
                key=chunk.source_id
                totals[key]=totals.get(key,0.)+contribution
                # Use the best-ranked modality's excerpt; ties use its offset.
                previous=representatives.get(key)
                if previous is None or (rank,chunk.offset)<(previous[0],previous[1].offset):
                    representatives[key]=(rank,chunk)
        return sorted(((representatives[key][1],score) for key,score in totals.items()),
                      key=lambda x:(-x[1],x[0].source_id,x[0].offset))[:k]
