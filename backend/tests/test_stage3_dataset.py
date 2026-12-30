import json, sys
from pathlib import Path
import pytest
from app.calculators import FinancialCall, MarketCall
from app.intent_routing import extract, clean
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"llm/stage3"))
from seed import build
from quality import build_candidates, public_questions, additional_public_questions, validate, validate_tool
from owner_audit import collect

def test_seed_contract_and_no_exact_leakage(tmp_path):
    rows=build()
    public=public_questions(ROOT/"backend/evaluation/bib1000/data")+additional_public_questions(ROOT/"backend/evaluation")
    report=build_candidates(rows,public,tmp_path)
    assert report["machine_validated"]>60
    assert report["training_approved"]==0
    assert report["exact_cross_split_overlap"]==0
    assert len(report["categories"])==11
    for row in rows:
        assert validate(row)
        if row["kind"]=="tool":
            spec=row["spec"]
            schema=FinancialCall if spec["tool"]=="financial_metrics" else MarketCall
            actual=schema.model_validate(spec)
            intent="financial" if spec["tool"]=="financial_metrics" else "market_size"
            extracted,_,issues=extract(clean(row["messages"][1]["content"]),intent)
            assert not issues and actual.arguments.model_dump()==extracted
def test_tamper_and_duplicate(tmp_path):
    rows=build();bad=json.loads(json.dumps(rows[0]));bad["id"]="tampered";bad["spec"]["expected"]="1.00"
    with pytest.raises(ValueError):validate(bad)
    duplicate=json.loads(json.dumps(rows[0]));duplicate["id"]="duplicate"
    report=build_candidates([rows[0],duplicate,bad],[],tmp_path)
    assert report["machine_validated"]==1 and report["quarantined"]==2
    with pytest.raises(ValueError):validate_tool("market_size",{"buyers":True,"annual_spend":"5","serviceable_pct":"50","capture_pct":"10"})
def test_owner_checkpoint_and_protected_path(tmp_path):
    root=tmp_path/"central";ds=root/"datasets";ds.mkdir(parents=True)
    (ds/"train.jsonl").write_text(json.dumps({"question":"Unique question","answer":"Answer"})+"\n"+json.dumps({"question":"Unique question","answer":"Other answer"})+"\n")
    locked=root/"BIB1000_locked_final";locked.mkdir();(locked/"train.jsonl").write_text("invalid protected file")
    out=tmp_path/"out"
    a,p,inv=collect(root,out)
    b,q,j=collect(root,out)
    assert a==b and p==q and inv==j
    assert len(a)==1 and len(p)==2
    assert a[0]["stats"]["within_file_duplicate_prompts"]==1 and a[0]["status"].startswith("quarantined")
