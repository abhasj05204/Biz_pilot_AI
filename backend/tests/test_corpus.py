import json
import pytest
from app.corpus import load_corpus

def test_reviewed_corpus(tmp_path):
    (tmp_path/'doc.txt').write_text('Business planning notes',encoding='utf-8')
    manifest = tmp_path/'manifest.json'
    item = dict(source_id='a',title='Notes',url='https://example.com/a',path='doc.txt',license='test fixture',approved_for_use=True)
    manifest.write_text(json.dumps({'documents':[item]}))
    assert list(load_corpus(manifest))[0].text == 'Business planning notes'
    item['approved_for_use'] = False
    manifest.write_text(json.dumps({'documents':[item]}))
    with pytest.raises(ValueError):
        list(load_corpus(manifest))
