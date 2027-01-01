"""Replay the unchanged public BIB contract suite, never the held-out split."""
from pathlib import Path
from evaluation.bib1000.benchmark import read_benchmark
from evaluation.bib1000.evaluate import run

def test_public_guarded_regression():
    rows,_ = read_benchmark()
    manifest = Path(__file__).resolve().parents[2]/"rag/knowledge/manifest.json"
    records,_,_ = run(rows, "integrated", manifest)
    failed = [r["id"] for r in records if not r["passed"]]
    assert len(records) == 800 and not failed, failed
