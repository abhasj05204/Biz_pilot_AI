from pathlib import Path
from app.rag_service import load_index

def test_business_knowledge_topics():
    manifest=Path(__file__).resolve().parents[2]/'rag'/'knowledge'/'manifest.json'
    index=load_index(str(manifest))
    cases=[
        ('tiffin meal spoilage kitchen packaging','bizpilot-food-service'),
        ('subscription churn activation hosting inference','bizpilot-software-service'),
        ('landed inventory returns damaged stock','bizpilot-retail-commerce'),
        ('procurement retainer subcontractor utilization','bizpilot-business-services'),
        ('break-even contribution margin cash shortfall','bizpilot-unit-economics'),
        ('competitors addressable market obtainable share','bizpilot-competitive-position'),
        ('risk register mitigation contingency','bizpilot-operations-risk'),
        ('interview buyer willingness to pay discovery','bizpilot-customer-validation'),
        ('qualified leads channel acquisition funnel','bizpilot-market-entry'),
        ('price points commissions refunds discounts','bizpilot-pricing'),
    ]
    for query,expected in cases:
        assert expected in {c.source_id for c,_ in index.search(query,k=3)},query
