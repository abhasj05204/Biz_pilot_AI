"""Build self-contained owner notebook from the reviewed source and public fixtures."""
import base64, gzip, json, hashlib
from pathlib import Path
from quality import public_questions, additional_public_questions
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def cell(kind,source):
    return {"cell_type":kind,"metadata":{},"source":source.splitlines(keepends=True),
            **({"execution_count":None,"outputs":[]} if kind=="code" else {})}
def build_notebook(path):
    data=public_questions(ROOT/"backend/evaluation/bib1000/data")+additional_public_questions(ROOT/"backend/evaluation")
    payload={p:(HERE/p).read_text() for p in ("seed.py","quality.py","owner_audit.py")}
    payload["public_questions.json"]=json.dumps(data,ensure_ascii=False)
    encoded=base64.b64encode(gzip.compress(json.dumps(payload,ensure_ascii=False).encode(),mtime=0)).decode()
    checksum=hashlib.sha256(encoded.encode()).hexdigest()
    cells=[
      cell("markdown","# BizPilot AI — Stage 3 owner dataset audit\n\n**CPU runtime. Run all. No training, no GPU or paid API required.** This notebook only audits the existing central Drive and generates a small original, machine-validated candidate seed. It preserves originals; protected BIB-1000/locked/holdout paths are skipped. Legacy data stays quarantined until provenance, independent validation and review. No automatic admission of legacy labels.\n\nOne ZIP with aggregate audit reports will appear in the Stage3 audit directory and download at the end. Candidate JSONL files and private resume checkpoints remain in your Drive. The ZIP does not contain legacy raw text. If interrupted, run all again; completed source-file scans are content-hash checkpointed. Semantic/tokenizer packages may download small public models on CPU; if unavailable the report explicitly marks those checks incomplete.\n"),
      cell("code",'''from google.colab import drive
from pathlib import Path
import sys, json, hashlib, gzip, base64, subprocess, importlib.util
drive.mount("/content/drive")
ROOT = Path("/content/drive/MyDrive/BizPilot_AI_Central")
assert ROOT.is_dir(), f"Central folder not found: {ROOT}"
OUT = ROOT / "Stage3_Dataset_Audit_v1"
OUT.mkdir(parents=True, exist_ok=True)
# Set False only if public model downloads are unavailable. No paid API calls.
RUN_SEMANTIC = True
MEASURE_TOKENIZER = True
print("Output:", OUT)
'''),
      cell("code",f'''# Embedded versioned scripts; no GitHub credentials or private data required.
PAYLOAD = {encoded!r}
assert hashlib.sha256(PAYLOAD.encode()).hexdigest() == {checksum!r}
sources = json.loads(gzip.decompress(base64.b64decode(PAYLOAD)))
code_dir = Path("/content/bizpilot_stage3_code")
code_dir.mkdir(parents=True, exist_ok=True)
for name, content in sources.items():
    (code_dir / name).write_text(content, encoding="utf-8")
if str(code_dir) not in sys.path:
    sys.path.insert(0, str(code_dir))
# Install only missing optional audit dependencies, not CUDA or training libraries.
for package, module, needed in [
    ("scikit-learn", "sklearn", True),
    ("sentence-transformers", "sentence_transformers", RUN_SEMANTIC),
    ("transformers", "transformers", MEASURE_TOKENIZER),
]:
    if needed and importlib.util.find_spec(module) is None:
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", package], check=True, timeout=600)
        except Exception as exc:
            print("Optional audit dependency unavailable:", package, type(exc).__name__)
print("Stage 3 audit code ready. Public regression questions embedded:", len(json.loads(sources["public_questions.json"])))
'''),
      cell("code",'''import owner_audit
public = json.loads((code_dir / "public_questions.json").read_text(encoding="utf-8"))
report = owner_audit.run(ROOT, OUT, public, semantic=RUN_SEMANTIC, tokenize=MEASURE_TOKENIZER)
print("Legacy rows recognized:", report["stats"].get("recognized_pairs", 0))
print("Exact cross-split overlaps:", report["similarity"]["exact_cross_split_prompt_groups"])
print("Semantic screening:", report["similarity"].get("semantic"))
print("New candidates:", report["new_candidates"]["machine_validated"])
print("Training approved:", report["new_candidates"]["training_approved"])
print("No training was started; independent review required.")
'''),
      cell("code",'''from google.colab import files
from zipfile import ZipFile
archive = OUT / "BizPilot_Stage3_Results.zip"
assert archive.is_file()
with ZipFile(archive) as z:
    assert z.testzip() is None
    print("Aggregate files:", z.namelist())
files.download(str(archive))
''')]
    notebook={"nbformat":4,"nbformat_minor":5,"metadata":{"colab":{"provenance":[]},"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},"language_info":{"name":"python"}},"cells":cells}
    for i,c in enumerate(cells):
        c["id"]=f"stage3-{i:02d}"
        if c["cell_type"]=="code":compile("".join(c["source"]),f"<cell {i}>","exec")
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(notebook,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(path,len(data),path.stat().st_size)
if __name__=="__main__":
    build_notebook(ROOT/"llm/notebooks/BizPilot_Stage3_Dataset_Engineering.ipynb")
