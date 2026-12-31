"""Build one verified, CPU-only Stage 3C notebook with embedded code/data."""
import base64,gzip,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/"stage3"))
from quality import public_questions,additional_public_questions

def cell(kind,s):
    return {"cell_type":kind,"metadata":{},"source":s.splitlines(keepends=True),**({"execution_count":None,"outputs":[]} if kind=="code" else {})}

def build(path=None):
    payload={p:(HERE/p).read_text() for p in ("admission.py","pipeline.py","expansion.py","scenarios.txt","specialized.txt")}
    for p in ("recovery.py","refine.py","expand.py"):payload[p]=(HERE.parent/"stage3b"/p).read_text()
    for p in ("seed.py","quality.py","owner_audit.py","candidate_schema.json"):payload[p]=(HERE.parent/"stage3"/p).read_text()
    payload["public_questions.json"]=json.dumps(public_questions(ROOT/"backend/evaluation/bib1000/data")+additional_public_questions(ROOT/"backend/evaluation"),ensure_ascii=False)
    receipt=json.loads((ROOT/"backend/evaluation/stage3b/results/owner_receipt.json").read_text())["owner_report"]
    payload["expected_prior_receipt.json"]=json.dumps({k:receipt[k] for k in ("version","source_entries","normalized_legacy","batch_receipts","candidate_splits","dispositions","similarity","tokenizer_lengths")},ensure_ascii=False)
    encoded=base64.b64encode(gzip.compress(json.dumps(payload,ensure_ascii=False).encode(),mtime=0)).decode()
    sha=hashlib.sha256(encoded.encode()).hexdigest()
    cells=[
    cell("markdown","""# BizPilot Stage 3C — Private dataset preparation
**CPU runtime → Run all.** No training, paid APIs or GPU. Uses the existing Stage 3B report/source registry/full-response caches, not a repeat scan. Source identity and prior split/batch hashes are verified; originals untouched. All objective checks, proposals, separate corrected copies where explicitly bound, incremental MiniLM matching, real Qwen token counts and private review packets stay on Drive. A successful run does NOT certify subjective quality, independent review or training readiness. Only aggregate results ZIP downloads. If interrupted, Run all in the same directory. This notebook fails closed if previous artifacts changed/missing. Do not delete the prior output folder.

Private review templates stay under Stage3C folder. If a reviewer is available, put the completed CSV at Stage3C_Dataset_Preparation_v1/private_review_submission.csv and Run all; it binds row hashes and records declared reviews but cannot certify independence. Sample reviews cannot approve the whole corpus.
"""),
    cell("code",'''from google.colab import drive
from pathlib import Path
import sys,json,hashlib,base64,gzip,subprocess,importlib.util
drive.mount("/content/drive")
ROOT=Path("/content/drive/MyDrive/BizPilot_AI_Central")
PREVIOUS=ROOT/"Stage3B_Dataset_Refinement_v1"
OUT=ROOT/"Stage3C_Dataset_Preparation_v1"
assert PREVIOUS.is_dir(), "Stage 3B private work folder is missing; don't rerun training."
OUT.mkdir(exist_ok=True,parents=True)
print("Prior:",PREVIOUS,"New:",OUT)
'''),
    cell("code",f'''PAYLOAD={encoded!r}
assert hashlib.sha256(PAYLOAD.encode()).hexdigest()=={sha!r}
sources=json.loads(gzip.decompress(base64.b64decode(PAYLOAD)))
code=Path("/content/bizpilot_stage3c_code");code.mkdir(exist_ok=True,parents=True)
for name,content in sources.items():(code/name).write_text(content,encoding="utf-8")
if str(code) not in sys.path:sys.path.insert(0,str(code))
for package,module in [("jsonschema","jsonschema"),("scikit-learn","sklearn"),("sentence-transformers","sentence_transformers"),("transformers","transformers")]:
    if importlib.util.find_spec(module) is None:subprocess.run([sys.executable,"-m","pip","install","-q",package],check=True,timeout=600)
for name in ("seed","quality","owner_audit","recovery","expand","refine","expansion","admission","pipeline"):sys.modules.pop(name,None)
expected=json.loads(sources["expected_prior_receipt.json"])
prior=json.loads((PREVIOUS/"stage3b_report.json").read_text())
assert all(prior.get(k)==v for k,v in expected.items()), "Prior Stage 3B report differs from the verified owner receipt. Stop and send the mismatch."
print("Source payload and prior receipt verified.")
'''),
    cell("code",'''import pipeline
report=pipeline.run(OUT,json.loads(sources["public_questions.json"]),ROOT,PREVIOUS,semantic=True,tokenize=True)
print("Legacy checks:",report["legacy_objective_checked"])
print("Legacy disposition:",report["legacy_disposition_after"])
print("New/total machine-validated:",report["new_machine_validated"],report["machine_validated_candidates"])
print("Similarity:",report["similarity"])
print("Tokenizer:",report["tokenizer_lengths"])
print("Release gate:",report["release_gate"])
'''),
    cell("code",'''from google.colab import files
from zipfile import ZipFile
archive=OUT/"BizPilot_Stage3C_Results.zip"
with ZipFile(archive) as z:
    assert z.testzip() is None
    assert set(z.namelist())=={"stage3c_report.json","candidate_quality_manifest.json"}
    print("Aggregate export:",list(z.namelist()))
files.download(str(archive))
''')]
    nb={"nbformat":4,"nbformat_minor":5,"metadata":{"colab":{"provenance":[]},"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},"language_info":{"name":"python"}},"cells":cells}
    for i,c in enumerate(cells):
        c["id"]=f"stage3c-{i:02d}"
        if c["cell_type"]=="code":compile("".join(c["source"]),f"<cell {i}>","exec")
    p=Path(path) if path else ROOT/"llm/notebooks/BizPilot_Stage3C_Final_Dataset_Preparation.ipynb"
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(nb,ensure_ascii=False,indent=2)+"\n")
    print(p,p.stat().st_size);return p
if __name__=="__main__":build()
