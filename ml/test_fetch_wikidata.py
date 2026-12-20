import pytest
from fetch_wikidata import validate

def test_csv():
    assert validate(b'company,description,industry\nQ1,meal delivery,Q2\n')==1

@pytest.mark.parametrize('raw',[b'<html>error</html>',b'company,description,industry\n'])
def test_invalid(raw):
    with pytest.raises(ValueError): validate(raw)
