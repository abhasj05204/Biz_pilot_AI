"""Keep the exact frozen F10 benchmark and challenge executable in CI."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
EVALUATION = ROOT / "evaluation"

@pytest.mark.parametrize(("fixture","total","enforce"),[
    ("f10_cases.json",400,True),
    ("f10_challenge.json",32,False),
])
def test_f10_frozen_runtime_contracts(tmp_path,fixture,total,enforce):
    target = tmp_path / "report.json"
    args=[sys.executable,str(EVALUATION/"evaluate_f10.py"),
          "--fixture",fixture,"--output",str(target)]
    if enforce:
        args.append("--enforce")
    proc=subprocess.run(args,cwd=ROOT,text=True,capture_output=True,timeout=120)
    assert proc.returncode==0,proc.stdout+proc.stderr
    result=json.loads(target.read_text())
    assert result["total_cases"]==total
    assert result["passed"]==total,result["failures"]
    assert result["fixture_sha256"]==(EVALUATION/fixture).with_suffix(".sha256").read_text().split()[0]
