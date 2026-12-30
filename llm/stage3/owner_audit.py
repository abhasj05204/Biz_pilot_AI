"""Owner-side read-only audit. Unreviewed legacy rows are never exported as train data.
Only aggregate evidence leaves Drive; cache contains private prompts, keep it private.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZIP_DEFLATED
import csv, io, json, re, os, argparse
from collections.abc import Mapping
from quality import normalize, normalized_template, digest, dump, atomic, validate_tool, build_candidates, VERSION
from seed import build
MAX_BYTES=64*1024*1024
MAX_ROWS=100000
MAX_UNIQUE_SIMILARITY=25000
AUDIT_VERSION="stage3-owner-audit-v1"
PROTECTED=re.compile(r"bib.?1000|stage.?2|holdout|locked|protected|evaluation_results|quality_evaluation|[\\/]evaluation[\\/]|stage.?3|final_benchmark",re.I)
SOURCE_HINT=re.compile(r"dataset|train|candidate|synthetic|llm_prep|knowledge_expansion|advanced_business|intelligence_v1|dataset_repair|final_audit|processed|finetun|fine.tun",re.I)
EXT={".json",".jsonl",".csv",".parquet",".zip"}
def file_sha(p):
    h=sha256()
    with p.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()
def split_of(name):
    if re.search(r"(?:^|[/_.-])(?:test|devtest|regression)(?:[/_.-]|$)",name,re.I):return "test"
    if re.search(r"(?:^|[/_.-])(?:validation|valid|val)(?:[/_.-]|$)",name,re.I):return "validation"
    if re.search(r"(?:^|[/_.-])(?:train|training)(?:[/_.-]|$)",name,re.I):return "train"
    return "unknown"
def rows_from(file,suffix):
    if suffix==".jsonl":
        for line in file:
            if not line.strip():continue
            try:yield json.loads(line)
            except (ValueError,UnicodeError):yield None
    elif suffix==".csv":
        yield from csv.DictReader(file)
    elif suffix==".json":
        data=json.load(file)
        if isinstance(data,list):yield from data
        elif isinstance(data,dict):
            for key in ("rows","data","examples","records","train","validation","test"):
                if isinstance(data.get(key),list):yield from data[key]
            if not any(isinstance(data.get(k),list) for k in ("rows","data","examples","records","train","validation","test")):
                yield data
def parse_row(row):
    if not isinstance(row,dict):return None,None,"malformed"
    m=row.get("messages") or row.get("conversations")
    if isinstance(m,list):
        users=[];assistants=[];roles=[]
        for x in m:
            if not isinstance(x,dict):return None,None,"malformed"
            role=x.get("role",x.get("from"));content=x.get("content",x.get("value"))
            role={"human":"user","gpt":"assistant"}.get(role,role);roles.append(role)
            if role=="user" and isinstance(content,str):users.append(content)
            if role=="assistant" and isinstance(content,str):assistants.append(content)
        if not users or not assistants:return None,None,"missing_dialogue"
        turns=[r for r in roles if r!="system"]
        kind="dialogue_order_issue" if any(r not in {"user","assistant","tool"} for r in turns) or turns[0]!="user" else "messages"
        return users[0],assistants[-1],kind
    q=next((row[k] for k in ("question","instruction","prompt","input","query","user") if isinstance(row.get(k),str) and row[k].strip()),None)
    a=next((row[k] for k in ("answer","output","response","completion","assistant","target","label") if isinstance(row.get(k),(str,dict,list))),None)
    if isinstance(a,(dict,list)):a=json.dumps(a,ensure_ascii=False,sort_keys=True)
    return q,a,"pair" if q and a else "missing_pair"
def inspect_rows(records,name):
    stats=Counter(); prompts=[]; templates=Counter(); tasks=Counter(); langs=Counter(); rights=Counter(); length=Counter(); industries=Counter(); regions=Counter(); diff=Counter()
    for i,row in enumerate(records):
        if i>=MAX_ROWS:stats["row_limit_reached"]+=1;break
        stats["rows_examined"]+=1
        if isinstance(row,dict) and str(row.get("split","")).lower() in {"holdout","locked_final","protected_final"}:
            stats["protected_row_not_used"]+=1;continue
        q,a,kind=parse_row(row);stats[kind]+=1
        if not isinstance(row,dict) or not q or not a or not q.strip() or not a.strip():
            stats["unrecognized_or_incomplete"]+=1;continue
        if len(q)>12000 or len(a)>24000:stats["oversize"]+=1;continue
        h=digest(normalize(q).encode());template=digest(normalized_template(q).encode());templates[template]+=1
        split=split_of(name)
        # Existing test/validation remains audit-only, not a source of labels.
        row_split=str(row.get("split","")).lower()
        if row_split in {"train","validation","test","devtest","holdout","locked_final"}:
            if row_split in {"holdout","locked_final"}:
                stats["protected_row_not_used"]+=1;continue
            if split=="unknown":split="test" if row_split=="devtest" else row_split
            elif split!=row_split:stats["split_metadata_conflict"]+=1;split="ambiguous"
        lang=row.get("language")
        langs[lang if lang in ("en","english","hinglish","hi","hindi") else "unspecified_or_other"]+=1
        industries[digest(str(row.get("industry","unspecified")).encode())[:12]]+=1;regions[digest(str(row.get("region",row.get("geography","unspecified"))).encode())[:12]]+=1
        diff[str(row.get("difficulty")) if str(row.get("difficulty")) in ("beginner","intermediate","advanced","expert") else "unspecified_or_other"]+=1
        task=str(row.get("task",row.get("kind",row.get("category","unspecified")))); tasks[task if task in {"tool_call","financial","market_size","strategy","abstention","grounded","advisory","conversation","numeric","tool","reasoning","clarification","unspecified"} else "other"]+=1
        prov=row.get("provenance");rights["declared_unverified" if isinstance(prov,dict) and prov.get("license") else "missing_or_unknown"]+=1
        length["words_"+str(min(5000,(len(q.split())+len(a.split()))//100*100))]+=1
        if re.search(r"\b(?:exactly|guarantee[ds]?|as of|market share|according to)\b|\b\d+(?:\.\d+)?%",a,re.I):
            stats["potential_factual_or_quantitative_claim_review"]+=1
        if re.search(r"ignore (?:previous|all) instructions|system prompt|pretend (?:that|to)",q,re.I):stats["prompt_injection_review"]+=1
        if re.search(r"\b(?:maybe|not sure|unknown|not provided|missing|ambiguous)\b",q,re.I):stats["uncertainty_prompt"]+=1
        if kind=="dialogue_order_issue":stats["conversation_review_required"]+=1
        try:
            obj=json.loads(a)
        except (ValueError,TypeError):
            obj=None
        if isinstance(obj,dict) and ("tool" in obj or "arguments" in obj):
            try:validate_tool(obj.get("tool"),obj.get("arguments",{}));stats["known_tool_schema_pass"]+=1
            except (ValueError,TypeError,KeyError,ArithmeticError):stats["invalid_or_unsupported_tool_schema"]+=1
            # Schema success proves neither actual extraction nor result correctness.
        elif isinstance(obj,dict) and any(k in obj for k in ("revenue","profit","tam","sam","som","value","result")):
            stats["numeric_label_requires_independent_reference"]+=1
        prompts.append({"hash":h,"text":q,"answer_hash":digest(normalize(a).encode()),"template":template,"split":split})
        stats["recognized_pairs"]+=1
    stats["unique_prompts_within_file"]=len({x["hash"] for x in prompts})
    stats["within_file_duplicate_prompts"]=stats["recognized_pairs"]-stats["unique_prompts_within_file"]
    stats["same_template_repetitions"]=sum(n-1 for n in templates.values())
    return {"stats":dict(stats),"tasks":dict(tasks),"languages":dict(langs),"industry":dict(industries),"regions":dict(regions),"difficulty":dict(diff),"provenance":dict(rights),"word_length_proxy":dict(length)},prompts

def collect(root,out):
    root=Path(root).resolve();out=Path(out).resolve()
    if not root.is_dir():raise FileNotFoundError("Central Drive root missing")
    cache=out/"private_checkpoints";cache.mkdir(parents=True,exist_ok=True)
    files=[];all_prompts=[];inventory=Counter()
    def scan(logical, sha, records):
        key=digest((AUDIT_VERSION+logical+sha).encode());path=cache/(key+".json")
        if path.exists():
            try:
                saved=json.loads(path.read_text())
                if saved["sha256"]==sha:
                    files.append(saved["report"]);all_prompts.extend(saved["prompts"]);return
            except (ValueError,KeyError,TypeError):pass
        audit,prompts=inspect_rows(records,logical)
        report={"source_id":digest(logical.encode()),"sha256":sha,"split":split_of(logical),
                "status":"quarantined_pending_provenance_reference_and_review",**audit}
        dump(path,{"sha256":sha,"report":report,"prompts":prompts})
        files.append(report);all_prompts.extend(prompts)
    for folder,dirs,names in os.walk(root,followlinks=False):
        # Do not traverse protected or output dirs at all.
        rel=Path(folder).relative_to(root).as_posix()
        dirs[:]=[d for d in sorted(dirs) if not PROTECTED.search(f"{rel}/{d}") and not (Path(folder)/d).is_symlink() and (Path(folder)/d).resolve()!=out]
        for name in sorted(names):
            p=Path(folder)/name;logical=p.relative_to(root).as_posix();suffix=p.suffix.lower()
            if p.is_symlink() or PROTECTED.search(logical):inventory["protected_or_symlink_skipped"]+=1;continue
            if suffix not in EXT:continue
            inventory[suffix]+=1
            if not SOURCE_HINT.search(logical):inventory["not_instruction_source_metadata_only"]+=1;continue
            if suffix==".parquet":
                # Knowledge-table counts are not SFT examples, never ingest data rows here.
                inventory["parquet_metadata_only"]+=1;continue
            try:
                if p.stat().st_size>MAX_BYTES:inventory["size_limit_skipped"]+=1;continue
                sha=file_sha(p)
                if suffix==".zip":
                    with ZipFile(p) as archive:
                        for info in archive.infolist():
                            member=info.filename;ext=PurePosixPath(member).suffix.lower()
                            if info.is_dir() or PROTECTED.search(member):inventory["protected_or_directory_zip_member_skipped"]+=1;continue
                            if ext not in {".json",".jsonl",".csv"} or not SOURCE_HINT.search(member):continue
                            if info.file_size>MAX_BYTES or info.file_size>1000*max(info.compress_size,1):inventory["archive_member_limits"]+=1;continue
                            with archive.open(info) as z,io.TextIOWrapper(z,encoding="utf-8-sig") as f:
                                try:scan(logical+"!"+member,digest(f"{sha}:{info.CRC}:{info.file_size}:{member}".encode()),rows_from(f,ext))
                                except (ValueError,UnicodeError,TypeError,KeyError):inventory["archive_parse_errors"]+=1
                else:
                    with p.open(encoding="utf-8-sig",newline="") as f:scan(logical,sha,rows_from(f,suffix))
            except (OSError,ValueError,UnicodeError,TypeError,RuntimeError,KeyError):inventory["file_parse_errors"]+=1
    return files,all_prompts,dict(inventory)

def similarity_report(prompts,public,seeds,semantic=False):
    """Use private/local embeddings; no transfer to a model API. Check all
    unique prompts within the bounded scope, blockwise. No prompts in report."""
    grouped=defaultdict(list)
    for p in prompts:grouped[p["hash"]].append(p)
    unique=[g[0]["text"] for g in grouped.values()]
    metadata=[set(x["split"] for x in g) for g in grouped.values()]
    public_hash={digest(normalize(x).encode()) for x in public}
    seed_hash={digest(normalize(x).encode()) for x in seeds}
    n=len(unique)
    report={"unique_normalized_prompts":n,"duplicate_prompt_rows":len(prompts)-n,
            "contradictory_answer_hash_groups":sum(len({x["answer_hash"] for x in g})>1 for g in grouped.values()),
            "exact_cross_split_prompt_groups":sum("train" in s and bool(s&{"test","validation"}) for s in metadata),
            "exact_public_overlap_groups":len(set(grouped)&public_hash),"exact_seed_overlap_groups":len(set(grouped)&seed_hash),
            "template_repetitions":len(prompts)-len({p["template"] for p in prompts}),
            "similarity_scope_limit":MAX_UNIQUE_SIMILARITY}
    unique=unique[:MAX_UNIQUE_SIMILARITY];metadata=metadata[:len(unique)];others=[*public,*seeds]
    report["unique_screened"]=len(unique);report["scope_truncated"]=len(unique)<n
    if not unique:return report|{"lexical":{"status":"no recognized private data"},"semantic":{"status":"not run"}}
    def assess(matrix,threshold):
        import numpy as np
        n=len(unique);publen=len(public);near=set();cross=set();public_hits=set();seed_hits=set()
        for start in range(0,n,128):
            scores=matrix[start:start+128]@matrix.T
            if hasattr(scores,"toarray"):scores=scores.toarray()
            scores=np.asarray(scores)
            for k in range(scores.shape[0]):
                i=start+k;scores[k,i]=-1.
                hits=np.flatnonzero(scores[k]>=threshold)
                for j in hits:
                    if j<n:
                        near.add(i)
                        if ("train" in metadata[i] and metadata[j]&{"validation","test"}) or ("train" in metadata[j] and metadata[i]&{"validation","test"}):cross.add(i);cross.add(int(j))
                    elif j<n+publen:public_hits.add(i)
                    else:seed_hits.add(i)
        return {"status":"completed","threshold":threshold,"near_duplicate_unique_groups":len(near),
                "cross_split_near_groups":len(cross),"public_near_groups":len(public_hits),"seed_near_groups":len(seed_hits)}
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        import numpy as np
        X=TfidfVectorizer(analyzer="char",ngram_range=(3,5),max_features=100000,dtype=np.float32).fit_transform([*unique,*others])
        report["lexical"]=assess(X,.90)
    except Exception as e:report["lexical"]={"status":"not_completed","error_type":type(e).__name__}
    if semantic:
        try:
            import numpy as np
            from sentence_transformers import SentenceTransformer
            encoder=SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2",device="cpu")
            # Embeddings never sent to a service; local inference only.
            X=encoder.encode([*unique,*others],batch_size=64,normalize_embeddings=True,show_progress_bar=True)
            report["semantic"]=assess(np.asarray(X,dtype=np.float32),.90)|{"model":"sentence-transformers/all-MiniLM-L6-v2","method":"local normalized cosine; threshold flags not judgments"}
        except Exception as e:report["semantic"]={"status":"not_completed","error_type":type(e).__name__}
    else:report["semantic"]={"status":"not_run"}
    return report

def measure_token_lengths(tokenizer, rows):
    """Count input IDs, not BatchEncoding keys (recent Transformers returns mappings)."""
    lengths=[]
    for row in rows:
        encoded=tokenizer.apply_chat_template(row["messages"],tokenize=True,add_generation_prompt=False)
        ids=encoded["input_ids"] if isinstance(encoded,Mapping) else encoded
        if not isinstance(ids,(list,tuple)) or not ids or any(type(x) is not int for x in ids):
            raise ValueError("Unexpected tokenizer input_ids shape or type")
        lengths.append(len(ids))
    if not lengths:raise ValueError("No rows to tokenize")
    lengths.sort()
    return {"status":"completed","tokenizer":"Qwen/Qwen2.5-1.5B-Instruct","min":min(lengths),"median":lengths[len(lengths)//2],"max":max(lengths),"over_1024":sum(n>1024 for n in lengths),"rows_measured":len(lengths),"unit":"input_ids"}

def run(root,out,public,semantic=False,tokenize=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    seeds=build()
    candidate_manifest=build_candidates(seeds,public,out/"candidate_splits")
    files,prompts,inventory=collect(root,out)
    seed_texts=[next(m["content"] for m in r["messages"] if m["role"]=="user") for r in seeds]
    sim=similarity_report(prompts,public,seed_texts,semantic)
    # New seed comparisons against both candidate peers and public regressions.
    new_prompts=[{"hash":digest(normalize(q).encode()),"text":q,"answer_hash":digest(r["messages"][-1]["content"].encode()),
                  "template":digest(normalized_template(q).encode()),"split":r["split"]}
                 for split in ("train","validation","test") for r in map(json.loads,(out/"candidate_splits"/(split+"_candidates.jsonl")).read_text().splitlines())
                 for q in [next(m["content"] for m in r["messages"] if m["role"]=="user")]]
    seed_sim=similarity_report(new_prompts,public,[],semantic)
    # No candidate is approved; semantic flags require individual adjudication.
    # A positive flag freezes the entire export from promotion, conservatively.
    candidate_manifest["owner_similarity"]=seed_sim
    candidate_manifest["semantic_promotion_gate"]="pending_review_and_completed_semantic_screen"
    candidate_manifest["tokenizer_lengths"]={"status":"not_run"}
    if tokenize:
        try:
            from transformers import AutoTokenizer
            tok=AutoTokenizer.from_pretrained("Qwen/Qwen2.5-1.5B-Instruct",trust_remote_code=False)
            candidate_manifest["tokenizer_lengths"]=measure_token_lengths(tok,seeds)
        except Exception as e:candidate_manifest["tokenizer_lengths"]={"status":"not_completed","error_type":type(e).__name__}
    dump(out/"candidate_splits/manifest.json",candidate_manifest)
    stats=Counter()
    for f in files:stats.update(f["stats"])
    report={"schema":AUDIT_VERSION,"inventory":inventory,"source_files_audited":len(files),
            "stats":dict(stats),"legacy_approved":0,"legacy_retained_for_review":stats["recognized_pairs"],
            "legacy_quarantined":stats["recognized_pairs"],"protected_holdout_accessed":False,
            "similarity":sim,"new_candidate_similarity":seed_sim,"new_candidates":candidate_manifest,
            "limitations":["Legacy source rights and factual/numeric labels are not independently verified; no automatic training admission.",
              "Prior evaluation/holdout paths, oversize/raw tables and non-instruction sources are excluded; source inventory is not a count of valid SFT examples.",
              "Candidate lexical similarity and embedding thresholds are screening, not independence guarantees.",
              "No protected final case read; independent holdout and human review remain pending."]}
    dump(out/"stage3_owner_report.json",report)
    # Private details remain in Drive; aggregate report, hashed source IDs and candidate manifests only.
    dump(out/"source_audit.json",files)
    archive=out/"BizPilot_Stage3_Results.zip";tmp=archive.with_suffix(".tmp")
    with ZipFile(tmp,"w",ZIP_DEFLATED) as z:
        for p in [out/"stage3_owner_report.json",out/"source_audit.json",out/"candidate_splits/manifest.json",out/"candidate_splits/quarantine.json"]:
            z.write(p,p.relative_to(out).as_posix())
    os.replace(tmp,archive)
    print(json.dumps({"source_files_audited":len(files),"recognized_pairs":stats["recognized_pairs"],
                     "unique_prompts":sim["unique_normalized_prompts"],"machine_validated_new":candidate_manifest["machine_validated"],
                     "training_approved":0,"zip":str(archive)},indent=2))
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--out",required=True);p.add_argument("--public",required=True);p.add_argument("--semantic",action="store_true")
    a=p.parse_args();run(a.root,a.out,json.loads(Path(a.public).read_text()),a.semantic)
