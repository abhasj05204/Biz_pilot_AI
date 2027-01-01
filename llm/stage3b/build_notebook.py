"""Build a self-contained owner CPU notebook with hash-verified source payload."""
import base64,gzip,json,hashlib,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/"stage3"))
from quality import public_questions,additional_public_questions

def cell(kind,s):
    return {"cell_type":kind,"metadata":{},"source":s.splitlines(keepends=True),**({"execution_count":None,"outputs":[]} if kind=="code" else {})}

def build(path=None):
    payload={p:(HERE/p).read_text() for p in ("recovery.py","refine.py","expand.py")}
    for p in ("seed.py","quality.py","owner_audit.py","candidate_schema.json"):payload[p]=(HERE.parent/"stage3"/p).read_text()
    payload["public_questions.json"]=json.dumps(public_questions(ROOT/"backend/evaluation/bib1000/data")+additional_public_questions(ROOT/"backend/evaluation"),ensure_ascii=False)
    encoded=base64.b64encode(gzip.compress(json.dumps(payload,ensure_ascii=False).encode(),mtime=0)).decode()
    sha=hashlib.sha256(encoded.encode()).hexdigest()
    cells=[
    cell("markdown","""# BizPilot AI — Stage 3B private dataset refinement
**CPU runtime → Run all. No training, no paid API, no GPU.** This notebook preserves the originals and excludes known benchmark/holdout/model/output paths. It recovers normalized full conversations, writes source-hashed resume checkpoints, checks exact duplicates, records contradictions and review-only reference repair proposals, screens lexical/MiniLM overlap, validates original candidates, and measures actual pinned Qwen tokenizer input IDs. Older Stage 3 aggregate evidence is reused; old cache lacks complete answers, so the new recovery pass is required.

All private prompts, review dispositions, checkpoints and candidate JSONL remain in your Drive. Only an aggregate ZIP downloads. Unreviewed legacy labels and all new candidates are **not training-approved**. No hidden upload or transfer of private text to remote model APIs. CPU model downloads are public; inference runs locally. If interrupted run all again (same file hash, same checkpoint).
"""),
    cell("code",'''from google.colab import drive
from pathlib import Path
import sys,json,hashlib,base64,gzip,subprocess,importlib.util
drive.mount("/content/drive")
ROOT=Path("/content/drive/MyDrive/BizPilot_AI_Central")
assert ROOT.is_dir(), f"Central folder not found: {ROOT}"
OUT=ROOT/"Stage3B_Dataset_Refinement_v1"
OUT.mkdir(exist_ok=True,parents=True)
RUN_SEMANTIC=True
MEASURE_TOKENIZER=True
print("Private work folder:",OUT)
'''),
    cell("code",f'''PAYLOAD={encoded!r}
assert hashlib.sha256(PAYLOAD.encode()).hexdigest()=={sha!r}
sources=json.loads(gzip.decompress(base64.b64decode(PAYLOAD)))
code=Path("/content/bizpilot_stage3b_code");code.mkdir(exist_ok=True,parents=True)
for name,content in sources.items():
    (code/name).write_text(content,encoding="utf-8")
if str(code) not in sys.path:sys.path.insert(0,str(code))
# Required audit dependencies. Preserve Colab CUDA/Torch installations.
for package,module,required in [("jsonschema","jsonschema",True),("scikit-learn","sklearn",True),("sentence-transformers","sentence_transformers",RUN_SEMANTIC),("transformers","transformers",MEASURE_TOKENIZER)]:
    if required and importlib.util.find_spec(module) is None:
        try:subprocess.run([sys.executable,"-m","pip","install","-q",package],check=True,timeout=600)
        except Exception as exc:
            print("Dependency unavailable:",package,type(exc).__name__)
            if module in ("jsonschema","sklearn"):raise
# Reimport own modules on reruns in the same notebook runtime.
for name in ("seed","quality","owner_audit","recovery","expand","refine"):sys.modules.pop(name,None)
print("Verified source payload; public fixture prompts:",len(json.loads(sources["public_questions.json"])))
'''),
    cell("code",'''import refine
public=json.loads((code/"public_questions.json").read_text())
report=refine.run(ROOT,OUT,public,semantic=RUN_SEMANTIC,tokenize=MEASURE_TOKENIZER)
print("Completed owner-side screening. Existing source dispositions:",report["dispositions"])
print("Candidate coverage:",report["candidate_distribution"]["category"])
print("Training-approved examples:",report["training_approved"])
print("Token measurement:",report["tokenizer_lengths"])
print("Similarity:",report["similarity"])
print("NO model training was performed.")
'''),
    cell("code",'''from google.colab import files
from zipfile import ZipFile
archive=OUT/"BizPilot_Stage3B_Results.zip"
assert archive.is_file()
with ZipFile(archive) as z:
    assert z.testzip() is None
    assert set(z.namelist())=={"stage3b_report.json","source_audit_aggregate.json"}
    print("Aggregate export:",z.namelist())
files.download(str(archive))
''')]
    nb={"nbformat":4,"nbformat_minor":5,"metadata":{"colab":{"provenance":[]},"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},"language_info":{"name":"python"}},"cells":cells}
    for i,c in enumerate(cells):
        c["id"]=f"stage3b-{i:02d}"
        if c["cell_type"]=="code":compile("".join(c["source"]),f"<cell {i}>","exec")
    p=Path(path) if path else ROOT/"llm/notebooks/BizPilot_Stage3B_Dataset_Refinement_Expansion.ipynb"
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(nb,ensure_ascii=False,indent=2)+"\n")
    print(p,p.stat().st_size)
    return p
if __name__=="__main__":build()
