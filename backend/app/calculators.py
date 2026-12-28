"""Explicit inputs only. No model-generated calls or persistent writes."""
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from typing import Annotated, Literal

from fastapi import APIRouter, Body
from pydantic import BaseModel, ConfigDict, Field, StrictInt

router = APIRouter(prefix="/api/v1/guarded", tags=["guarded tools"])
Count = Annotated[StrictInt, Field(ge=0, le=10**9)]
Amount = Annotated[Decimal, Field(ge=0, le=10**12, decimal_places=2, allow_inf_nan=False)]
Percent = Annotated[Decimal, Field(ge=0, le=100, decimal_places=2, allow_inf_nan=False)]


class Inputs(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FinancialInputs(Inputs):
    units: Count
    price: Amount
    variable_cost: Amount
    fixed_cost: Amount
    cash: Amount


class MarketInputs(Inputs):
    buyers: Count
    annual_spend: Amount
    serviceable_pct: Percent
    capture_pct: Percent


class FinancialCall(Inputs):
    tool: Literal["financial_metrics"]
    arguments: FinancialInputs


class MarketCall(Inputs):
    tool: Literal["market_size"]
    arguments: MarketInputs


def display(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")


@router.post("/calculate")
def calculate(payload: Annotated[FinancialCall | MarketCall, Body(discriminator="tool")]):
    if isinstance(payload, MarketCall):
        market = payload.arguments
        tam = market.buyers * market.annual_spend
        sam = tam * market.serviceable_pct / 100
        som = sam * market.capture_pct / 100
        return dict(tam=display(tam), sam=display(sam), som=display(som))

    f = payload.arguments
    margin = f.price - f.variable_cost
    profit = f.units * margin - f.fixed_cost
    # At zero fixed cost, zero sales already breaks even.
    threshold = 0 if not f.fixed_cost else None
    if margin > 0:
        threshold = int((f.fixed_cost / margin).to_integral_value(rounding=ROUND_CEILING))
    return dict(revenue=display(f.units * f.price), profit=display(profit),
                contribution=display(margin), break_even_units=threshold,
                runway_months=display(f.cash / -profit) if profit < 0 else None)
