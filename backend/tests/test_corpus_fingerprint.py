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
