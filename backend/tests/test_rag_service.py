from pathlib import Path
from app.rag_service import load_index

def test_project_seed_corpus():
    manifest = Path(__file__).resolve().parents[2]/'rag'/'knowledge'/'manifest.json'
    hits = load_index(str(manifest)).search('contribution margin pricing')
    assert hits
    assert hits[0][0].source_id == 'bizpilot-unit-economics'
    assert 'contribution margin' in hits[0][0].text.lower()

def test_cached_source_removal(tmp_path):
    import json
    import pytest
    m = tmp_path/'manifest.json'
    d = dict(source_id='s', title='a', url='https://example.org', path='a.txt',
             license='internal', approved_for_use=True)
    m.write_text(json.dumps({'documents':[d]}))
    (tmp_path/'a.txt').write_text('pilot pricing')
    assert load_index(str(m)).search('pricing')
    d['approved_for_use'] = False
    m.write_text(json.dumps({'documents':[d]}))
    with pytest.raises(ValueError):
        load_index(str(m))
