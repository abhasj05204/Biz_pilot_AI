"""New authored exact tool labels must match production extraction and schemas."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"llm/stage3c"))
from expansion import tool_rows
from app.calculators import FinancialCall,MarketCall
from app.intent_routing import clean,extract

def test_stage3c_tool_schema_and_extraction():
    rows=tool_rows()
    assert len(rows)==10
    for r in rows:
        s=r["spec"]
        schema,intent=(FinancialCall,"financial") if s["tool"]=="financial_metrics" else (MarketCall,"market_size")
        actual=schema.model_validate(s)
        parsed,_,issues=extract(clean(r["messages"][1]["content"]),intent)
        assert not issues and parsed==actual.arguments.model_dump(),r["id"]
