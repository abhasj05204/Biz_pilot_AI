from prepare_wikidata import prepare

def test_prepare(tmp_path):
    source=tmp_path/'raw.csv'
    source.write_text('company,description,industry\nQ1,meal delivery,Q10\nQ2,software maker,Q20\nQ2,software maker,Q10\nQ3,retailer,Q10\nQ4,retailer,Q10\n',encoding='utf-8')
    out=tmp_path/'clean.csv'
    result=prepare(source,{'Q10':'food','Q20':'technology'},out)
    assert result['rows']==1
    assert result['ambiguous_companies']==1
    assert result['duplicate_descriptions_removed']==2
    assert 'meal delivery,food,Q1' in out.read_text()
