"""Compare unchanged Stage 2 public cases to Stage 3 outcomes. Never read locked data."""
import argparse, csv, json
from collections import Counter
from pathlib import Path

def compare(baseline, after, data):
    baseline=Path(baseline);after=Path(after);data=Path(data)
    prev=json.loads((baseline/"baseline_summary.json").read_text())
    new=json.loads((after/"summary.json").read_text())
    assert prev["split_hashes"]==new["split_hashes"]
    with (baseline/"case_results.csv").open() as f:
        old={r["id"]:r for r in csv.DictReader(f) if r["configuration"]=="integrated"}
    current={r["id"]:r for line in (after/"cases.jsonl").open() if (r:=json.loads(line))["configuration"]=="integrated"}
    assert len(old)==len(current)==800 and set(old)==set(current)
    metrics={}
    for path in sorted(data.glob("*.jsonl")):
        if not path.name.startswith(("development_","validation_")):continue
        for line in path.open():
            r=json.loads(line)
            if r["kind"]=="numeric":metrics[r["id"]]=r["expected"]["metric"]
    numerical=[i for i,r in old.items() if "numeric_reference" in r["failed_checks"].split(";") and i in metrics]
    assert len(numerical)==110
    corrected=[i for i in numerical if current[i]["checks"].get("numeric_reference") and current[i]["checks"].get("ready_to_confirm")]
    old_total=prev["configurations"]["integrated"]["total"];new_total=new["configurations"]["integrated"]["total"]
    return {"scope":"Unchanged public BIB-1000 stress benchmark; tuning-exposed public cases, not independent chatbot accuracy.",
            "stage2_baseline":prev["baseline_commit"],"stage3_parent":new["baseline_commit"],"split_hashes":new["split_hashes"],
            "previous":old_total,"after":new_total,
            "previously_failed_numerical":{"total":len(numerical),"corrected":len(corrected),
                "before_by_metric":dict(Counter(metrics[i] for i in numerical)),
                "corrected_by_metric":dict(Counter(metrics[i] for i in corrected)),
                "unresolved_ids":sorted(set(numerical)-set(corrected))},
            "regressed_ids":[i for i,r in old.items() if r["passed"].lower()=="true" and not current[i]["passed"]],
            "remaining_failures":[{"id":i,"checks":[k for k,v in r["checks"].items() if not v]} for i,r in current.items() if not r["passed"]],
            "ablations":{k:{"cases":a["total"]["cases"],"passed":a["total"]["contract_passed"]} for k,a in new["configurations"].items()},
            "retrieval":{k:v["metrics"] for k,v in new["retrieval"]["results"].items()}}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--baseline",required=True);p.add_argument("--after",required=True);p.add_argument("--data",required=True);p.add_argument("--output",required=True)
    a=p.parse_args();result=compare(a.baseline,a.after,a.data);Path(a.output).write_text(json.dumps(result,indent=2)+"\n")
