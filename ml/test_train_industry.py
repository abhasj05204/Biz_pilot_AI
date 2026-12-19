import csv
from train_industry import train

def test_training_smoke(tmp_path):
    # Synthetic fixture tests code execution only, not real model quality.
    source = tmp_path/'fixture.csv'
    with source.open('w',newline='',encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['description','industry','group_id'])
        for i in range(40):
            writer.writerow([f'bakery bread pastry sample {i}','food',f'food-{i}'])
            writer.writerow([f'software cloud computing sample {i}','technology',f'tech-{i}'])
    metrics = train(source,tmp_path/'output')
    assert metrics['train_rows']+metrics['test_rows']==80
    assert (tmp_path/'output'/'industry.joblib').exists()
