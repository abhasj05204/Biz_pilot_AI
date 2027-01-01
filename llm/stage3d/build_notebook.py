"""Build a checked, CPU-only notebook containing only public/project code and receipts."""
import base64,gzip,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/"stage3"))
from quality import public_questions,additional_public_questions

def cell(kind,s):
    return {"cell_type":kind,"metadata":{},"source":s.splitlines(keepends=True),**({"execution_count":None,"outputs":[]} if kind=="code" else {})}
def build(path=None):
    payload={}
    groups={"stage3":("seed.py","quality.py","owner_audit.py","candidate_schema.json"),"stage3b":("recovery.py","refine.py","expand.py"),"stage3c":("admission.py","pipeline.py","expansion.py","scenarios.txt","specialized.txt"),"stage3d":("review.py","run_d.py","expand_d.py","cases.txt","plan.py")}
    for folder,names in groups.items():
        for name in names:payload[name]=(HERE.parent/folder/name).read_text()
    payload["public_questions.json"]=json.dumps(public_questions(ROOT/"backend/evaluation/bib1000/data")+additional_public_questions(ROOT/"backend/evaluation"),ensure_ascii=False)
    payload["expected_b.json"]=json.dumps(json.loads((ROOT/"backend/evaluation/stage3b/results/owner_receipt.json").read_text())["owner_report"],ensure_ascii=False)
    payload["expected_c.json"]=json.dumps(json.loads((ROOT/"backend/evaluation/stage3c/results/owner_receipt.json").read_text())["owner_report"],ensure_ascii=False)
    encoded=base64.b64encode(gzip.compress(json.dumps(payload,ensure_ascii=False).encode(),mtime=0)).decode();sha=hashlib.sha256(encoded.encode()).hexdigest()
    cells=[cell("markdown","""# BizPilot Stage 3D — deep private quality review and training readiness
**CPU runtime → Run all.** No training, no paid APIs, no GPU. Reuses Stage3B normalized source caches and Stage3C private review / embedding artifacts. Source hashes and prior reports are verified. Known finance generator and explicitly confirmed JSON contracts are independently checked; no arbitrary facts or numbers inferred. Legacy reference candidates and corrected copies remain private review-only and separate from original provisional SFT exports. Unknown or contaminated examples remain held. No row is training-approved. For interruption, Run all in the same folder; completed review batches and new embeddings are reused. Do not delete Stage3B/C folders or change original sources. Review results and tokenizer measurements are not independent human acceptance. Aggregate ZIP is the only downloadable output.
"""),cell("code",'''from google.colab import drive
from pathlib import Path
import sys,json,hashlib,base64,gzip,subprocess,importlib.util
drive.mount("/content/drive")
ROOT=Path("/content/drive/MyDrive/BizPilot_AI_Central")
B=ROOT/"Stage3B_Dataset_Refinement_v1"
C=ROOT/"Stage3C_Dataset_Preparation_v1"
OUT=ROOT/"Stage3D_Dataset_Quality_v1"
assert B.is_dir() and C.is_dir(), "Prior Stage3B/C folders missing. Do not retrain or delete originals."
OUT.mkdir(parents=True,exist_ok=True)
print("Source caches found. CPU review only.")
'''),cell("code",f'''PAYLOAD={encoded!r}
assert hashlib.sha256(PAYLOAD.encode()).hexdigest()=={sha!r}
sources=json.loads(gzip.decompress(base64.b64decode(PAYLOAD)))
code=Path("/content/bizpilot_stage3d_code");code.mkdir(exist_ok=True,parents=True)
for name,content in sources.items():(code/name).write_text(content,encoding="utf-8")
if str(code) not in sys.path:sys.path.insert(0,str(code))
for package,module in [("jsonschema","jsonschema"),("scikit-learn","sklearn"),("sentence-transformers","sentence_transformers"),("transformers","transformers")]:
    if importlib.util.find_spec(module) is None:subprocess.run([sys.executable,"-m","pip","install","-q",package],check=True,timeout=600)
for name in ("seed","quality","owner_audit","recovery","expand","refine","expansion","admission","pipeline","review","expand_d","plan","run_d"):sys.modules.pop(name,None)
expected_b=json.loads(sources["expected_b.json"])
expected_c=json.loads(sources["expected_c.json"])
assert json.loads((B/"stage3b_report.json").read_text())==expected_b, "Stage3B report differs from verified receipt."
assert json.loads((C/"stage3c_report.json").read_text())==expected_c, "Stage3C report differs from verified receipt."
print("Code and previous owner receipts verified.")
'''),cell("code",'''import run_d
report=run_d.run(OUT,json.loads(sources["public_questions.json"]),ROOT,B,C,expected_c,semantic=True,tokenize=True)
print("Legacy reviewed by machine:",report["legacy_checked"])
print("Disposition:",report["legacy_dispositions"])
print("Reference candidates (not approved):",report["legacy_reference_candidates"])
print("Corrected copies:",report["legacy_corrected_copies"])
print("New/total original candidates:",report["new_originals_retained"],report["provisional_originals"])
print("Semantic:",report["new_similarity"])
print("Tokenizer:",report["tokenizer_lengths"])
print("Training-approved:",report["training_approved"])
print("Release gate:",report["release_gate"])
'''),cell("code",'''from google.colab import files
from zipfile import ZipFile
archive=OUT/"BizPilot_Stage3D_Results.zip"
with ZipFile(archive) as z:
    assert z.testzip() is None
    assert set(z.namelist())=={"stage3d_report.json","stage3d_manifest.json"}
    print("Aggregate export:",list(z.namelist()))
files.download(str(archive))
''')]
    nb={"nbformat":4,"nbformat_minor":5,"metadata":{"colab":{"provenance":[]},"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},"language_info":{"name":"python"}},"cells":cells}
    for i,c in enumerate(cells):
        c["id"]=f"stage3d-{i}"
        if c["cell_type"]=="code":compile("".join(c["source"]),f"<cell {i}>","exec")
    p=Path(path) if path else ROOT/"llm/notebooks/BizPilot_Stage3D_Quality_Recovery_Readiness.ipynb"
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(nb,ensure_ascii=False,indent=2)+"\n")
    print(p,p.stat().st_size);return p
if __name__=="__main__":build()
