import pytest
from app.retrieval import Document, chunk_document, LexicalIndex

def test_chunk_offsets_and_overlap():
    d = Document('a','Test','https://example.com','one two three four five six')
    chunks = chunk_document(d,4,2)
    assert [c.offset for c in chunks] == [0,2]
    assert chunks[1].text == 'three four five six'
    with pytest.raises(ValueError):
        chunk_document(d,4,4)

def test_rank_and_provenance():
    docs = [Document('a','Pricing','https://example.com/a','pricing subscription revenue'),Document('b','Operations','https://example.com/b','inventory warehouse logistics')]
    index = LexicalIndex([c for d in docs for c in chunk_document(d)])
    hits = index.search('subscription pricing')
    assert hits[0][0].source_id == 'a'
    assert hits[0][0].url == 'https://example.com/a'
    assert index.search('unmatchedword') == []

def test_empty_index():
    assert LexicalIndex([]).search('pricing') == []
