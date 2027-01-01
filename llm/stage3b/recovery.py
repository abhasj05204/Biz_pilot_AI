"""Private, restartable recovery. No network calls or automatic training admission."""
from __future__ import annotations
import csv, io, json, os, re, unicodedata
from collections import Counter
from hashlib import sha256
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
from owner_audit import PROTECTED, SOURCE_HINT, MAX_BYTES, MAX_ROWS, split_of, file_sha
from quality import dump, digest

VERSION = "stage3b-recovery-v2"
# Exclude all known evaluation, model, and prior generated export folders.
BLOCKED = re.compile(r"evaluation|benchmark|holdout|locked|protected|stage.?[23]|(?:^|[/_.-])(?:checkpoints?|models?|runs?|tokenizers?)(?:[/_.-]|$)", re.I)
ROLES = {"human":"user","gpt":"assistant","bot":"assistant","function":"tool","developer":"system"}
ALLOWED = {"system","user","assistant","tool"}
EXT = {".json",".jsonl",".csv"}

def forbidden(name):
    return bool(PROTECTED.search(name) or BLOCKED.search(name))

def canonical(s):
    # Preserve signs, punctuation, currency, decimal separators and identifier case.
    return " ".join(unicodedata.normalize("NFKC",s).split())

def stable(obj):
    return digest(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode())

def as_text(x):
    if isinstance(x,str):
        return x.strip()
    if isinstance(x,(dict,list)) or type(x) in (int,float):
        return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False)
    return ""

def row_split(name, declared):
    source=split_of(name)
    if declared in ("holdout","locked_final","protected_final"):
        return "protected"
    declared={"devtest":"test","val":"validation","valid":"validation"}.get(declared,declared)
    if declared not in ("train","validation","test"):return source
    return declared if source in ("unknown",declared) else "ambiguous"

def split_messages(row):
    # Support literal ChatML only if fully framed; never interpret arbitrary
    # text as instructions, and never accept unterminated assistant spans.
    serialized=next((row[k] for k in ("text","conversation","chat") if isinstance(row.get(k),str) and "<|im_start|>" in row[k]),None)
    if serialized is not None:
        pattern=re.compile(r"<\|im_start\|>(system|user|assistant|tool)\s*\n(.*?)<\|im_end\|>",re.S)
        out=[];end=0
        for match in pattern.finditer(serialized):
            if serialized[end:match.start()].strip():raise ValueError("invalid_chatml_frame")
            if not match[2].strip():raise ValueError("empty_chatml_message")
            out.append({"role":match[1],"content":match[2].strip()});end=match.end()
        if not out or serialized[end:].strip():raise ValueError("invalid_chatml_frame")
        return out,"chatml"
    raw=next((row[k] for k in ("messages","conversations","dialogue","conversation","chat") if isinstance(row.get(k),list)),None)
    if raw is not None:
        out=[]
        for item in raw:
            if not isinstance(item,dict):raise ValueError("non_object_message")
            original=item.get("role",item.get("from",item.get("speaker")))
            if not isinstance(original,str):raise ValueError("missing_role")
            role=ROLES.get(original.lower(),original.lower())
            if role not in ALLOWED:raise ValueError("unsupported_role")
            content=as_text(item.get("content",item.get("value",item.get("text"))))
            # Preserve structured calls and IDs instead of flattening them as fabricated execution.
            extra={k:item[k] for k in ("tool_calls","function_call","tool_call_id","name") if k in item}
            if role in ("system","user") and extra:raise ValueError("unexpected_structured_fields")
            if role!="assistant" and ("tool_calls" in extra or "function_call" in extra):raise ValueError("unexpected_call_fields")
            if not content and not extra:raise ValueError("empty_message")
            out.append({"role":role,"content":content,**extra})
        return out,"dialogue"
    q=next((as_text(row.get(k)) for k in ("question","instruction","prompt","query","user","input") if as_text(row.get(k))),"")
    a=next((as_text(row.get(k)) for k in ("answer","output","response","completion","assistant","target","label") if as_text(row.get(k))),"")
    if not q or not a:raise ValueError("missing_pair")
    if row.get("instruction") and as_text(row.get("input")) and canonical(as_text(row["input"]))!=canonical(q):
        q=f"{q}\nContext: {as_text(row['input'])}"
    system=as_text(row.get("system",row.get("system_prompt")))
    return ([{"role":"system","content":system}] if system else [])+[{"role":"user","content":q},{"role":"assistant","content":a}],"pair"

def validate_roles(messages):
    if not 2<=len(messages)<=64:raise ValueError("message_count")
    state="user"; users=0; calls=set()
    for i,m in enumerate(messages):
        role=m["role"]
        if role=="system":
            if i!=0:raise ValueError("misplaced_system")
            continue
        if role=="user":
            if state!="user":raise ValueError("unexpected_user")
            users+=1;state="assistant"
        elif role=="assistant":
            if state!="assistant":raise ValueError("unexpected_assistant")
            if m.get("tool_calls") or m.get("function_call"):
                # A structured call must have matching tool responses, or end as a review-only call.
                raw=m.get("tool_calls",[])
                if raw and (not isinstance(raw,list) or any(not isinstance(c,dict) or not c.get("id") for c in raw)):raise ValueError("tool_call_ids")
                calls={c["id"] for c in raw};state="tool"
            else:state="user"
        elif role=="tool":
            if state!="tool":raise ValueError("orphan_tool_output")
            if calls:
                if m.get("tool_call_id") not in calls:raise ValueError("mismatched_tool_id")
                calls.remove(m["tool_call_id"])
            state="tool" if calls else "assistant"
    if not users or messages[-1]["role"]!="assistant" or state=="assistant":raise ValueError("incomplete_dialogue")

def normalize_row(row, logical, source_hash, ordinal, declared_split="unknown"):
    if not isinstance(row,dict):raise ValueError("non_object_row")
    split=row_split(logical,str(row.get("split",declared_split)).lower())
    if split=="protected":raise ValueError("protected_row_not_used")
    messages,kind=split_messages(row)
    validate_roles(messages)
    if sum(len(m["content"]) for m in messages)>48000:raise ValueError("oversize_messages")
    source_id=digest(logical.encode())
    content_hash=stable(messages)
    provenance=row.get("provenance") if isinstance(row.get("provenance"),dict) else {}
    metadata={k:str(row.get(k,"unknown"))[:160] for k in ("industry","region","language","difficulty","category","family","source_group")}
    return {"id":stable([source_id,source_hash,ordinal]),"source_id":source_id,"source_sha256":source_hash,"private_source_path":logical,
            "row_ordinal":ordinal,"source_split":split,"canonical_kind":kind,"messages":messages,
            "content_sha256":content_hash,"metadata":metadata,"provenance":provenance,
            "spec":row.get("spec"),"original_id":str(row.get("id",""))[:200]}

def iter_rows(handle,suffix):
    if suffix==".jsonl":
        for line in handle:
            if line.strip():
                try:yield json.loads(line),"unknown"
                except (ValueError,UnicodeError):yield None,"unknown"
    elif suffix==".csv":
        for row in csv.DictReader(handle):yield row,"unknown"
    else:
        data=json.load(handle)
        if isinstance(data,list):
            for row in data:yield row,"unknown"
        elif isinstance(data,dict):
            # Do not descend into protected split objects.
            found=False
            for key in ("rows","data","examples","records","train","validation","valid","test","devtest"):
                if isinstance(data.get(key),list):
                    found=True
                    for row in data[key]:yield row,key if key in ("train","validation","valid","test","devtest") else "unknown"
            if not found and any(k in data for k in ("question","prompt","instruction","messages","conversations","input","dialogue","conversation","chat","query","text")):yield data,"unknown"
        else:yield None,"unknown"

def recover(root,out, progress=print):
    root=Path(root).resolve();out=Path(out).resolve()
    if not root.is_dir():raise FileNotFoundError("Central dataset directory")
    if root==out:raise ValueError("Output must be separate from input root")
    cache=out/"private_recovery_cache";cache.mkdir(parents=True,exist_ok=True)
    stats=Counter();sources=[];allrows=[];bad=[]
    def scan(logical,source_hash,records):
        key=stable([VERSION,logical,source_hash]);p=cache/(key+".json")
        if p.exists():
            try:
                result=json.loads(p.read_text())
                if result["source_sha256"]!=source_hash or result["version"]!=VERSION:raise ValueError()
                stats["cache_hits"]+=1
            except (OSError,KeyError,ValueError):result=None
        else:result=None
        if result is None:
            rows=[];rejections=[];local=Counter()
            for n,(row,declared) in enumerate(records,1):
                if n>MAX_ROWS:local["row_limit_reached"]+=1;break
                local["rows_examined"]+=1
                try:
                    if isinstance(row,dict) and row_split(logical,str(row.get("split",declared)).lower())=="protected":
                        local["protected_rows_excluded"]+=1;continue
                    rows.append(normalize_row(row,logical,source_hash,n,declared))
                    local["normalized"]+=1
                except (ValueError,TypeError,KeyError,AttributeError) as exc:
                    reason=str(exc) if isinstance(exc,ValueError) else type(exc).__name__
                    local["rejected"]+=1;local["reject_"+reason]+=1
                    rejections.append({"source_id":digest(logical.encode()),"source_sha256":source_hash,"row_ordinal":n,"reason":reason})
            result={"version":VERSION,"source_sha256":source_hash,"source_id":digest(logical.encode()),"rows":rows,"rejected":rejections,"stats":dict(local)}
            dump(p,result)
        stats.update(result["stats"])
        allrows.extend(result["rows"]);bad.extend(result["rejected"])
        sources.append({k:result[k] for k in ("source_sha256","source_id","stats")})
        if len(sources)%20==0:progress(f"Recovery: {len(sources)} sources; {len(allrows)} normalized rows")
    for folder,dirs,files in os.walk(root,followlinks=False):
        rel=Path(folder).relative_to(root).as_posix()
        dirs[:]=[d for d in sorted(dirs) if not forbidden(f"{rel}/{d}") and not (Path(folder)/d).is_symlink() and (Path(folder)/d).resolve()!=out]
        for name in sorted(files):
            p=Path(folder)/name;logical=p.relative_to(root).as_posix();ext=p.suffix.lower()
            if p.is_symlink() or forbidden(logical):stats["protected_or_symlink_paths_skipped"]+=1;continue
            if ext not in EXT|{".zip",".parquet"}:continue
            if ext==".parquet" or not SOURCE_HINT.search(logical):stats["non_instruction_inventory_only"]+=1;continue
            try:
                if p.stat().st_size>MAX_BYTES:stats["size_limit_skipped"]+=1;continue
                h=file_sha(p)
                if ext==".zip":
                    with ZipFile(p) as z:
                        for item in z.infolist():
                            member=item.filename
                            if item.is_dir() or forbidden(member) or PurePosixPath(member).is_absolute() or ".." in PurePosixPath(member).parts:continue
                            sub=PurePosixPath(member).suffix.lower()
                            if sub not in EXT or not SOURCE_HINT.search(member):continue
                            if item.file_size>MAX_BYTES or item.file_size>1000*max(item.compress_size,1):stats["archive_limits_skipped"]+=1;continue
                            with z.open(item) as raw,io.TextIOWrapper(raw,encoding="utf-8-sig") as handle:
                                scan(logical+"!"+member,stable([h,item.CRC,item.file_size,member]),iter_rows(handle,sub))
                else:
                    with p.open(encoding="utf-8-sig",newline="") as handle:scan(logical,h,iter_rows(handle,ext))
            except (OSError,ValueError,UnicodeError,TypeError,RuntimeError,KeyError):
                stats["source_parse_error"]+=1
    return allrows,bad,sources,dict(stats)
