"""Build a self-contained Colab notebook from tracked Stage 4 code."""
import base64
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAME = "BizPilot_Stage4_V4_Experimental_Training.ipynb"


def build(path=None):
    entries = {"dataset.py":"llm/stage4/dataset.py","runtime.py":"llm/stage4/runtime.py",
               "quality.py":"llm/stage3/quality.py",
               "manifest.json":"backend/evaluation/stage4/results/stage3f_manifest.json"}
    for name in ("__init__","calculators","config","finance","financial_analysis","market_data"):
        entries[f"app/{name}.py"] = f"backend/app/{name}.py"
    paths = {key:(ROOT/source).read_text() for key,source in entries.items()}
    raw = json.dumps(paths,sort_keys=True).encode()
    signature = hashlib.sha256(raw).hexdigest()
    payload = base64.b64encode(gzip.compress(raw,mtime=0)).decode()
    cells = []
    def add(kind, content):
        cell = {"id":f"stage4-{len(cells)}","cell_type":kind,"metadata":{},"source":content.splitlines(True)}
        if kind=="code":
            compile(content,cell["id"],"exec")
            cell.update(execution_count=None,outputs=[])
        cells.append(cell)
    add("markdown","""# BizPilot Stage 4 · Experimental V4
In free Colab, select **Runtime → Change runtime type → T4 GPU**, then **Run all** and authorize Google Drive. Keep the Stage 3F folder and earlier adapters in BizPilot_AI_Central. Run one session at a time. If disconnected, reconnect with a T4 and Run all in this same notebook. A change in runtime software or GPU creates a separate run folder. Keep the printed run ID to identify recovery. Share only the downloaded aggregate results ZIP.
""")
    add("code",'''from pathlib import Path
from google.colab import drive
import torch, sys, subprocess, importlib.metadata as metadata
from packaging.requirements import Requirement
if not torch.cuda.is_available():
    raise RuntimeError("Select a free T4 GPU runtime before Run all.")
drive.mount("/content/drive")
root=Path("/content/drive/MyDrive/BizPilot_AI_Central")
if not (root/"Stage3F_Final_Dataset_Readiness_v1"/"stage3f_manifest.json").is_file():
    raise FileNotFoundError("Stage 3F manifest missing from your mounted Drive")
packages=["transformers>=4.57,<5","peft>=0.18,<1","bitsandbytes>=0.49,<1",
          "accelerate>=1.10,<2","sentence-transformers>=5,<6","fastapi>=0.115,<1",
          "pydantic>=2.10,<3","pydantic-settings>=2.7,<3"]
needed=[]
for package in packages:
    req=Requirement(package)
    try:
        if metadata.version(req.name) in req.specifier:
            continue
    except metadata.PackageNotFoundError:
        pass
    needed.append(package)
if needed:
    subprocess.run([sys.executable,"-m","pip","install","--quiet",*packages],check=True,timeout=600)
''')
    add("code",f'''import json, base64, gzip, hashlib
payload=gzip.decompress(base64.b64decode({payload!r}))
signature=hashlib.sha256(payload).hexdigest()
assert signature == {signature!r}
entries=json.loads(payload)
code=Path("/content")/("bizpilot_stage4_"+signature[:12])
for name, source in entries.items():
    target=code/name
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(source,encoding="utf-8")
sys.path.insert(0,str(code))
import runtime
archive=runtime.run(root,json.loads(entries["manifest.json"]),signature)
print("Results saved to Drive:",archive)
''')
    add("code",'''from google.colab import files
from zipfile import ZipFile
with ZipFile(archive) as zip_file:
    assert zip_file.testzip() is None and zip_file.namelist()==["stage4_report.json"]
files.download(str(archive))
''')
    notebook = {"nbformat":4,"nbformat_minor":5,"metadata":{"accelerator":"GPU","colab":{"provenance":[]},
        "kernelspec":{"display_name":"Python 3","language":"python","name":"python3"}},"cells":cells}
    target = Path(path) if path else ROOT/"llm/notebooks"/NAME
    target.write_text(json.dumps(notebook,ensure_ascii=False,indent=2)+"\n")
    return target


if __name__=="__main__":
    print(build())
