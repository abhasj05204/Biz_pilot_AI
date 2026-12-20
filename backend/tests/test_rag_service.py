from pathlib import Path
from app.rag_service import load_index

def test_project_seed_corpus():
    manifest = Path(__file__).resolve().parents[2]/'rag'/'knowledge'/'manifest.json'
    hits = load_index(str(manifest)).search('contribution margin pricing')
    assert hits
    assert hits[0][0].source_id == 'bizpilot-unit-economics'
    assert 'contribution margin' in hits[0][0].text.lower()
