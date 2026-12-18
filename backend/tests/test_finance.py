from decimal import Decimal
import pytest
from pydantic import ValidationError
from app.finance import FinancialInputs, project


def inputs(**overrides):
    return FinancialInputs(**({'monthly_units':100,'unit_price':'10','unit_cost':'4','monthly_fixed_cost':'200','initial_cash':'1000','startup_cost':'500'} | overrides))


def test_constant_sales_reconciliation():
    p = project(inputs())
    assert len(p.months) == 12
    assert p.total_revenue == Decimal('12000')
    assert p.total_operating_cash_flow == Decimal('4800')
    assert p.closing_cash == Decimal('5300')


def test_zero_sales_and_negative_cash():
    p = project(inputs(monthly_units=0))
    assert p.total_revenue == 0
    assert p.closing_cash == Decimal('-1900')


def test_growth_and_rounding():
    p = project(inputs(monthly_growth='0.1'))
    assert [m.units for m in p.months[:3]] == [100,110,121]


def test_invalid_inputs():
    with pytest.raises(ValidationError):
        inputs(unit_price='-1')


def test_full_demand_loss():
    p = project(inputs(monthly_growth='-1'))
    assert p.months[0].units == 100
    assert all(m.units == 0 for m in p.months[1:])
