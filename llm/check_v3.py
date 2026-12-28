"""Run from repo root with backend dependencies. Only aggregates go to stdout."""
import json
import sys
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.calculators import router


def check(report):
    app = FastAPI()
    app.include_router(router)
    counts = Counter()
    scores = {name: Counter() for name in ("base", "previous_v2", "new")}
    with TestClient(app) as client:
        for row in report["paired_examples"]:
            if row["kind"] != "tool_call":
                continue
            call = json.loads(row["reference"])
            tool = call["tool"]
            response = client.post("/api/v1/guarded/calculate", json=call)
            response.raise_for_status()
            result = response.json()
            a = {k: Decimal(str(v)) for k, v in call["arguments"].items()}
            if tool == "financial_metrics":
                sales = a["units"] * a["price"]
                profit = sales - a["units"] * a["variable_cost"] - a["fixed_cost"]
                margin = a["price"] - a["variable_cost"]
                n = result["break_even_units"]
                if n is None or n*margin < a["fixed_cost"] or (n > 0 and (n-1)*margin >= a["fixed_cost"]):
                    raise ValueError("Unexpected break-even threshold")
                expected = dict(revenue=sales, profit=profit, contribution=margin,
                                runway_months=a["cash"] / -profit if profit < 0 else None)
            else:
                tam = a["buyers"] * a["annual_spend"]
                expected = dict(tam=tam, sam=tam*a["serviceable_pct"]/100,
                                som=tam*a["serviceable_pct"]*a["capture_pct"]/10000)
            for key, value in expected.items():
                target = None if value is None else str(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
                if result[key] != target:
                    raise ValueError(f"Unexpected {tool} result for {key}")
            counts[tool] += 1
            for model in scores:
                scores[model][tool] += int(row["scores"][model]["exact_call"])
    if counts != {"financial_metrics": 28, "market_size": 32}:
        raise ValueError("Expected the complete V3 regression set")
    training = report["training"]
    return dict(scope="Synthetic regression only. Direct API replay uses reference inputs.",
                reference_api_passed=counts, recorded_exact_calls=scores,
                steps=training["global_step"], epoch=training["epoch"],
                best_checkpoint=Path(training["best_checkpoint"]).name,
                best_validation_loss=training["best_metric"])


if __name__ == "__main__":
    print(json.dumps(check(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))), indent=2))
