"""Production tool schema, extraction, and execution vs independent references."""
import sys
from pathlib import Path
from decimal import Decimal
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"llm/stage3d"))
from expand_d import build_batches
from app.calculators import FinancialCall,MarketCall,calculate
from app.intent_routing import clean,extract

def test_stage3d_tool_extraction_and_calculation():
    for r in build_batches()["tools"]:
        s=r["spec"];name=s["tool"]
        schema,intent=(FinancialCall,"financial") if name=="financial_metrics" else (MarketCall,"market_size")
        actual=schema.model_validate(s);parsed,_,issues=extract(clean(r["messages"][1]["content"]),intent)
        assert not issues and parsed==actual.arguments.model_dump(),r["id"]
        result=calculate(actual);x=actual.arguments
        if name=="financial_metrics":
            assert Decimal(result["revenue"])==x.units*x.price
            assert Decimal(result["contribution"])==x.price-x.variable_cost
            assert Decimal(result["profit"])==x.units*(x.price-x.variable_cost)-x.fixed_cost
        else:
            tam=x.buyers*x.annual_spend
            assert Decimal(result["tam"])==tam
            assert Decimal(result["sam"])==tam*x.serviceable_pct/100
            assert Decimal(result["som"])==tam*x.serviceable_pct*x.capture_pct/10000
