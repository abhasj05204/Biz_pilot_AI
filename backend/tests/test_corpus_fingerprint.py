import json
from app.evaluate_retrieval import corpus_fingerprint

def test_content_change_changes_fingerprint(tmp_path):
    manifest=tmp_path/'manifest.json'
    manifest.write_text(json.dumps({'documents':[{'source_id':'a','title':'A','url':'https://example.org','path':'a.txt','license':'original','approved_for_use':True}]}))
    doc=tmp_path/'a.txt'
    doc.write_text('First version')
    first=corpus_fingerprint(manifest)
    assert first==corpus_fingerprint(manifest)
    doc.write_text('Second version')
    assert first!=corpus_fingerprint(manifest)


def test_review_corpus_cannot_enter_runtime(tmp_path):
    from app.corpus import load_corpus
    import pytest
    manifest = tmp_path / "manifest.json"
    (tmp_path / "a.txt").write_text("Reference material")
    manifest.write_text(json.dumps({"purpose": "private_evaluation", "documents": [
        {"source_id": "a", "title": "A", "url": "https://example.org", "path": "a.txt",
         "license": "CC-BY-4.0", "approved_for_use": True}]}))
    with pytest.raises(ValueError, match="not approved"):
        list(load_corpus(manifest))
    assert len(list(load_corpus(manifest, allow_private_evaluation=True))) == 1
