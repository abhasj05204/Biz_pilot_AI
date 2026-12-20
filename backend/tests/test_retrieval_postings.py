import math
import pytest
from collections import Counter
from app.retrieval import Chunk, LexicalIndex, tokens

def test_indexed_cosine_matches_reference():
    chunks=[Chunk(str(i),'title','https://example.test',0,t) for i,t in enumerate(['meal meal delivery','software delivery','cash margin meal','']) ]
    index=LexicalIndex(chunks)
    for query in ['meal delivery','cash cash margin','unseen','']:
        q={t:n*index.idf[t] for t,n in Counter(tokens(query)).items() if t in index.idf}
        expected={}
        for c in chunks:
            w={t:n*index.idf[t] for t,n in Counter(tokens(c.text)).items()}
            dot=sum(v*w.get(t,0) for t,v in q.items())
            if dot:
                expected[c.source_id]=dot/math.sqrt(sum(v*v for v in q.values())*sum(v*v for v in w.values()))
        actual={c.source_id:s for c,s in index.search(query,k=10)}
        assert actual==pytest.approx(expected)
