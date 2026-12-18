from app.strategy import StrategyInput, recommend

def test_ranked_unique_candidates():
    result = recommend(StrategyInput(delivery='digital',recurring_need=True,has_inventory=False,serves_businesses=False,low_capital=True))
    assert len(result) == len({c.model for c in result}) == 5
    assert result[0].model == 'Subscription'
    assert [c.score for c in result] == sorted([c.score for c in result],reverse=True)
