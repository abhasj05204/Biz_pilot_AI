from app.finance import FinancialInputs
from app.scenarios import ScenarioInput, compare_scenarios

def test_scenario_order_and_break_even():
    base = FinancialInputs(monthly_units=100,unit_price=10,unit_cost=4,monthly_fixed_cost=200,initial_cash=1000)
    result = compare_scenarios(ScenarioInput(base=base))
    assert [r.name for r in result] == ['downside','base','upside']
    assert [r.projection.months[0].units for r in result] == [70,100,130]
    assert all(r.break_even_units == 34 for r in result)
    assert result[0].projection.total_revenue < result[2].projection.total_revenue

def test_nonpositive_margin_and_startup_shortfall():
    base = FinancialInputs(monthly_units=10,unit_price=4,unit_cost=4,monthly_fixed_cost=20,initial_cash=0,startup_cost=10)
    result = compare_scenarios(ScenarioInput(base=base))
    assert all(r.break_even_units is None and r.first_negative_cash_month == 0 for r in result)
