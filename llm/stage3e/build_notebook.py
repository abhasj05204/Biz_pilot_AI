"""Build self-contained Stage3E notebook from already verified public source code."""
from pathlib import Path
import json,base64,hashlib,gzip,sys
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/"stage3"))
from quality import public_questions,additional_public_questions
def cell(kind,s):
    return {"cell_type":kind,"metadata":{},"source":s.splitlines(keepends=True),**({"execution_count":None,"outputs":[]} if kind=="code" else {})}
def build(path=None):
    payload={}
    for folder,names in {"stage3":("seed.py","quality.py","owner_audit.py","candidate_schema.json"),"stage3b":("recovery.py","refine.py","expand.py"),"stage3c":("admission.py","expansion.py","scenarios.txt","specialized.txt"),"stage3d":("review.py",),"stage3e":("adjudication.py","briefs.txt")}.items():
        for name in names:payload[name]=(HERE.parent/folder/name).read_text()
    payload["public_questions.json"]=json.dumps(public_questions(ROOT/"backend/evaluation/bib1000/data")+additional_public_questions(ROOT/"backend/evaluation"),ensure_ascii=False)
    payload["receipt.json"]=(ROOT/"backend/evaluation/stage3e/results/stage3d_owner_receipt.json").read_text()
    encoded=base64.b64encode(gzip.compress(json.dumps(payload,ensure_ascii=False).encode(),mtime=0)).decode()
    cells=[cell("markdown","""# BizPilot Stage 3E — AI-assisted private dataset review
**Use free Colab T4 GPU runtime, then Run all.** Local Qwen 2.5 3B FP16 inference only; no bitsandbytes, API key, paid services or training. Model weights download from Hugging Face; private examples remain inside your Colab/Drive runtime. Prior Stage 3D receipt is verified, along with original source hashes and cached rows. The judge is not independent. Hard holds remain held. Generated candidates are separate and not admitted to training splits. Default budget: 45 minutes per run; re-run all in the same Drive folder to resume. If interrupted, completed row checkpoints are preserved. Only send the aggregate results ZIP back to ChatGPT. Never upload private review ledgers."""),
    cell("code",'''from google.colab import drive
from pathlib import Path
import sys,json,hashlib,base64,gzip,subprocess,importlib.util
drive.mount("/content/drive")
ROOT=Path("/content/drive/MyDrive/BizPilot_AI_Central")
B=ROOT/"Stage3B_Dataset_Refinement_v1"
C=ROOT/"Stage3C_Dataset_Preparation_v1"
D=ROOT/"Stage3D_Dataset_Quality_v1"
OUT=ROOT/"Stage3E_AI_Adjudication_v1"
assert all(p.is_dir() for p in (B,C,D)), "Prior B/C/D folders missing. Do not delete or rerun them."
OUT.mkdir(exist_ok=True)
BATCH=8
MINUTES=45
MAX_ROWS=0 # 0: all eligible legacy rows, subject to time budget
'''),
    cell("code",f'''PAYLOAD={encoded!r}
assert hashlib.sha256(PAYLOAD.encode()).hexdigest()=={hashlib.sha256(encoded.encode()).hexdigest()!r}
sources=json.loads(gzip.decompress(base64.b64decode(PAYLOAD)))
code=Path("/content/bizpilot_stage3e_code");code.mkdir(exist_ok=True)
for name,content in sources.items():(code/name).write_text(content,encoding="utf-8")
sys.path.insert(0,str(code))
for package,module in [("jsonschema","jsonschema"),("scikit-learn","sklearn"),("transformers","transformers"),("huggingface_hub","huggingface_hub")]:
    if importlib.util.find_spec(module) is None:subprocess.run([sys.executable,"-m","pip","install","-q",package],check=True,timeout=600)
import torch
assert torch.cuda.is_available(), "Runtime > Change runtime type > T4 GPU."
print(torch.cuda.get_device_name(0), "CUDA", torch.version.cuda)
for name in ("seed","quality","recovery","expand","refine","expansion","admission","review","adjudication"):sys.modules.pop(name,None)
import adjudication as e
receipt=json.loads(sources["receipt.json"])
assert json.loads((D/"stage3d_report.json").read_text())==receipt["report"], "Stage3D owner receipt mismatch"
engine=e.LocalJudge()
print("Local judge loaded:",engine.identity)
'''),
    cell("code",'''report=e.review(ROOT,B,C,D,OUT,receipt,engine,json.loads(sources["public_questions.json"]),batch=BATCH,minutes=MINUTES,limit=MAX_ROWS)
print(json.dumps(report,indent=2,ensure_ascii=False))
if report["legacy_pending"] or report["expansion"]["counts"].get("pending",0):
    print("Partial run saved. Re-run all to continue from completed checkpoints.")
else:
    print("Queue processed. Independent review and semantic release gates remain.")
'''),
    cell("code",'''from google.colab import files
from zipfile import ZipFile
archive=OUT/"BizPilot_Stage3E_Results.zip"
with ZipFile(archive) as z:
    assert z.testzip() is None and z.namelist()==["stage3e_report.json"]
files.download(str(archive))
''')]
    nb={"nbformat":4,"nbformat_minor":5,"metadata":{"colab":{"provenance":[]},"accelerator":"GPU","kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},"language_info":{"name":"python"}},"cells":cells}
    for i,c in enumerate(cells):
        c["id"]=f"stage3e-{i}"
        if c["cell_type"]=="code":compile("".join(c["source"]),f"<cell {i}>","exec")
    p=Path(path) if path else ROOT/"llm/notebooks/BizPilot_Stage3E_AI_Adjudication.ipynb"
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(nb,ensure_ascii=False,indent=2)+"\n");return p
if __name__=="__main__":print(build())
