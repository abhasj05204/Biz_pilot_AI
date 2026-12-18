from decimal import Decimal, ROUND_HALF_UP
from pydantic import BaseModel, Field

CENT = Decimal('0.01')

def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)

class FinancialInputs(BaseModel):
    monthly_units: int = Field(ge=0, le=100000000)
    unit_price: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    unit_cost: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    monthly_fixed_cost: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    initial_cash: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    startup_cost: Decimal = Field(default=Decimal(0), ge=0, max_digits=14, decimal_places=2)
    monthly_growth: Decimal = Field(default=Decimal(0), ge=-1, le=1, decimal_places=4)

class Month(BaseModel):
    month: int
    units: int
    revenue: Decimal
    variable_cost: Decimal
    fixed_cost: Decimal
    operating_cash_flow: Decimal
    closing_cash: Decimal

class Projection(BaseModel):
    opening_cash_after_startup: Decimal
    months: list[Month]
    total_revenue: Decimal
    total_operating_cash_flow: Decimal
    closing_cash: Decimal


def project(inputs: FinancialInputs) -> Projection:
    opening = money(inputs.initial_cash - inputs.startup_cost)
    cash = opening
    demand = Decimal(inputs.monthly_units)
    months = []
    for month in range(1, 13):
        units = int(demand.to_integral_value(rounding=ROUND_HALF_UP))
        revenue = money(units * inputs.unit_price)
        variable = money(units * inputs.unit_cost)
        fixed = money(inputs.monthly_fixed_cost)
        flow = revenue - variable - fixed
        cash += flow
        months.append(Month(month=month, units=units, revenue=revenue, variable_cost=variable, fixed_cost=fixed, operating_cash_flow=flow, closing_cash=cash))
        demand *= 1 + inputs.monthly_growth
    return Projection(opening_cash_after_startup=opening, months=months, total_revenue=sum((m.revenue for m in months), Decimal(0)), total_operating_cash_flow=sum((m.operating_cash_flow for m in months), Decimal(0)), closing_cash=cash)
