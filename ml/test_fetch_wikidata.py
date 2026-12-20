import pytest
from fetch_wikidata import validate

def test_csv():
    assert validate(b'company,description,industry\nQ1,meal delivery,Q2\n')==1

@pytest.mark.parametrize('raw',[b'<html>error</html>',b'company,description,industry\n'])
def test_invalid(raw):
    with pytest.raises(ValueError): validate(raw)

from fetch_wikidata import normalize

def test_xml_response():
    raw=b"""<?xml version='1.0'?><sparql xmlns='http://www.w3.org/2005/sparql-results#'><head><variable name='company'/><variable name='description'/><variable name='industry'/></head><results><result><binding name='company'><uri>http://www.wikidata.org/entity/Q1</uri></binding><binding name='description'><literal>Meal, delivery</literal></binding><binding name='industry'><uri>http://www.wikidata.org/entity/Q2</uri></binding></result></results></sparql>"""
    converted=normalize(raw)
    assert validate(converted)==1
    assert b'"Meal, delivery"' in converted

def test_unsafe_xml():
    with pytest.raises(ValueError): normalize(b'<!DOCTYPE sparql><sparql/>')
