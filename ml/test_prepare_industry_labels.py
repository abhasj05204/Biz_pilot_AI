import csv
from prepare_industry_labels import prepare

def test_filtering(tmp_path):
    src=tmp_path/'raw.csv'
    with src.open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['company','industryLabel','description'])
        w.writerows([('Q1','software','builds tools for teams'),('Q2','retail','sells shoes to customers'),('Q3','software','duplicate text for testing'),('Q4','retail','duplicate text for testing'),('Q5','retail','another valid retail description'),('Q5','software','another valid retail description')])
    out=tmp_path/'clean.csv'
    result=prepare(src,{'software':'tech','retail':'retail'},out,min_class=1)
    assert result['rows']==2
    assert result['ambiguous_groups']==1
