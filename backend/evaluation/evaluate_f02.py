"""Score the frozen F02 intent fixture with exact set matching."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.intent_routing import sections


def evaluate():
    cases = json.loads(Path(__file__).with_name("f02_cases.json").read_text())
    scored = [(question, {intent}) for intent, questions in cases.items() if intent != "multi"
              for question in questions]
    scored.extend((question, set(intents)) for question, intents in cases["multi"])
    failures = []
    for question, expected in scored:
        actual = {intent for intent, _ in sections(question)}
        if actual != expected:
            failures.append(dict(question=question, expected=sorted(expected), actual=sorted(actual)))
    return dict(total=len(scored), correct=len(scored) - len(failures), failures=failures)


if __name__ == "__main__":
    result = evaluate()
    print(json.dumps(result, indent=2))
    sys.exit(not (result["total"] >= 100 and result["correct"] / result["total"] >= 0.90))
