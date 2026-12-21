from decimal import Decimal
from pydantic import BaseModel, Field
from .finance import FinancialInputs, Projection, project, money

class ScenarioInput(BaseModel):
    base: FinancialInputs
    downside_sales_factor: Decimal = Field(default=Decimal('0.7'), ge=0, le=1)
    upside_sales_factor: Decimal = Field(default=Decimal('1.3'), ge=1, le=2)

class ScenarioResult(BaseModel):
    name: str
    projection: Projection
    break_even_units: int | None
    first_negative_cash_month: int | None

def compare_scenarios(request: ScenarioInput) -> list[ScenarioResult]:
    from decimal import ROUND_CEILING, ROUND_HALF_UP
    results = []
    for name, factor in [('downside',request.downside_sales_factor),('base',Decimal(1)),('upside',request.upside_sales_factor)]:
        units = int((request.base.monthly_units * factor).to_integral_value(rounding=ROUND_HALF_UP))
        # Derived demand may exceed the cap on user-entered starting units.
        inputs = request.base.model_copy(update={'monthly_units': units})
        p = project(inputs)
        margin = inputs.unit_price - inputs.unit_cost
        threshold = int((inputs.monthly_fixed_cost / margin).to_integral_value(rounding=ROUND_CEILING)) if margin > 0 else None
        first = 0 if p.opening_cash_after_startup < 0 else next((m.month for m in p.months if m.closing_cash < 0),None)
        results.append(ScenarioResult(name=name,projection=p,break_even_units=threshold,first_negative_cash_month=first))
    return results
