"""Self-contained Stage3F owner workflow, aggregate export only."""
from pathlib import Path
import json,hashlib,gzip,base64,sys
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/"stage3"))
from quality import public_questions,additional_public_questions
def cell(kind,s):return {"cell_type":kind,"metadata":{},"source":s.splitlines(keepends=True),**({"execution_count":None,"outputs":[]} if kind=="code" else {})}
def build(path=None):
    payload={}
    groups={"stage3":("seed.py","quality.py","owner_audit.py","candidate_schema.json"),"stage3b":("recovery.py","refine.py","expand.py"),"stage3c":("admission.py","pipeline.py","expansion.py","scenarios.txt","specialized.txt"),"stage3d":("review.py","run_d.py","expand_d.py","cases.txt","plan.py"),"stage3e":("adjudication.py",),"stage3f":("remediation.py","runtime_f.py","calibration.py","expansion_f.py")}
    for group,names in groups.items():
        for name in names:payload[name]=(HERE.parent/group/name).read_text()
    payload["public_questions.json"]=json.dumps(public_questions(ROOT/"backend/evaluation/bib1000/data")+additional_public_questions(ROOT/"backend/evaluation"),ensure_ascii=False)
    payload["receipt_d.json"]=(ROOT/"backend/evaluation/stage3e/results/stage3d_owner_receipt.json").read_text()
    payload["receipt_e.json"]=(ROOT/"backend/evaluation/stage3f/results/stage3e_owner_receipt.json").read_text()
    knowledge=ROOT/"rag/knowledge"
    manifest=json.loads((knowledge/"manifest.json").read_text());payload["knowledge/manifest.json"]=(knowledge/"manifest.json").read_text()
    for doc in manifest["documents"]:
        p=knowledge/doc["path"]
        assert p.resolve().is_relative_to(knowledge.resolve()) and hashlib.sha256(p.read_bytes()).hexdigest()==doc["sha256"]
        payload["knowledge/"+doc["path"]]=p.read_text()
    encoded=base64.b64encode(gzip.compress(json.dumps(payload,ensure_ascii=False).encode(),mtime=0)).decode()
    cells=[cell("markdown","""# BizPilot Stage 3F — final dataset readiness
**Free Colab T4 GPU → Run all.** Uses completed Stage3B/C/D/E private artifacts and verifies their receipts. No repeated Stage3E adjudication, no paid services, no V4 training. Targeted retry of invalid outputs and weak-answer rewrite proposals, 32 calibration probes, conservative RAG evidence exclusion, 35 authored expansion scenarios and prior embedding cache reuse. Every result stays review-only unless structurally validated original; zero training-approved. Default 90-minute GPU processing budget starts after receipt and checkpoint loading. Same model, batch and software signature required for resume; unchanged completed batches skipped. On interruption Run all again. Send only aggregate ZIP, never private ledgers or datasets."""),
    cell("code",'''from pathlib import Path
from google.colab import drive
import json,sys,hashlib,gzip,base64,subprocess,importlib.util,os
drive.mount("/content/drive")
ROOT=Path("/content/drive/MyDrive/BizPilot_AI_Central")
B=ROOT/"Stage3B_Dataset_Refinement_v1"
C=ROOT/"Stage3C_Dataset_Preparation_v1"
D=ROOT/"Stage3D_Dataset_Quality_v1"
E=ROOT/"Stage3E_AI_Adjudication_v1"
OUT=ROOT/"Stage3F_Final_Dataset_Readiness_v1"
assert all(p.is_dir() for p in (B,C,D,E)), "Missing prior stage folder; do not recreate or delete caches."
OUT.mkdir(exist_ok=True)
BATCH=8
MINUTES=90
'''),cell("code",f'''PAYLOAD={encoded!r}
assert hashlib.sha256(PAYLOAD.encode()).hexdigest()=={hashlib.sha256(encoded.encode()).hexdigest()!r}
sources=json.loads(gzip.decompress(base64.b64decode(PAYLOAD)))
code=Path("/content/bizpilot_stage3f_code");code.mkdir(exist_ok=True)
for name,content in sources.items():
    p=code/name;assert p.resolve().is_relative_to(code.resolve())
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(content,encoding="utf-8")
sys.path.insert(0,str(code))
for package,module in [("jsonschema","jsonschema"),("scikit-learn","sklearn"),("transformers","transformers"),("huggingface_hub","huggingface_hub"),("sentence-transformers","sentence_transformers")]:
    if importlib.util.find_spec(module) is None:subprocess.run([sys.executable,"-m","pip","install","-q",package],check=True,timeout=600)
import torch
assert torch.cuda.is_available(), "Select T4 GPU via Runtime > Change runtime type."
for name in ("seed","quality","recovery","expand","refine","expansion","admission","pipeline","review","run_d","expand_d","plan","adjudication","calibration","expansion_f","remediation","runtime_f"):sys.modules.pop(name,None)
import remediation as f
from runtime_f import PinnedJudge,hardware_probe
rd=json.loads(sources["receipt_d.json"])
re=json.loads(sources["receipt_e.json"])["report"]
assert json.loads((D/"stage3d_report.json").read_text())==rd["report"], "Stage3D owner receipt mismatch"
assert json.loads((E/"stage3e_report.json").read_text())==re, "Stage3E owner receipt mismatch"
hardware=hardware_probe()
print("GPU and optional NF4 check:",hardware)
engine=PinnedJudge(re["model"]["revision"])
print("Pinned judge:",engine.identity)
'''),cell("code",'''from transformers import AutoTokenizer
from refine import QWEN_MODEL,QWEN_REV
tok=AutoTokenizer.from_pretrained(QWEN_MODEL,revision=QWEN_REV,trust_remote_code=False)
report=f.run(ROOT,B,C,D,E,OUT,rd,re,engine,json.loads(sources["public_questions.json"]),code/"knowledge",tok=tok,batch=BATCH,minutes=MINUTES,hardware=hardware)
print(json.dumps(report,indent=2,ensure_ascii=False))
print("Pending targeted dispositions:",report["pending"])
if report["pending"]:print("Saved partial progress: Run all to resume.")
print("V4 training blocked; no approved rows.")
'''),cell("code",'''from google.colab import files
from zipfile import ZipFile
archive=OUT/"BizPilot_Stage3F_Results.zip"
with ZipFile(archive) as z:
    assert z.testzip() is None and set(z.namelist())=={"stage3f_report.json","stage3f_manifest.json"}
files.download(str(archive))
''')]
    nb={"nbformat":4,"nbformat_minor":5,"metadata":{"colab":{"provenance":[]},"accelerator":"GPU","kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},"language_info":{"name":"python"}},"cells":cells}
    for i,c in enumerate(cells):
        c["id"]=f"stage3f-{i}"
        if c["cell_type"]=="code":compile("".join(c["source"]),f"<cell {i}>","exec")
    p=Path(path) if path else ROOT/"llm/notebooks/BizPilot_Stage3F_Final_Dataset_Readiness.ipynb";p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(nb,ensure_ascii=False,indent=2)+"\n");return p
if __name__=="__main__":print(build())
