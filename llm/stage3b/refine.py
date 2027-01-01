"""Stage 3B disposition ledger. All raw and review records stay on the owner's Drive.
Training release is deliberately disabled until real independent review/holdout gates exist.
"""
from __future__ import annotations
import argparse, json, re, os, math, statistics, time, sys
from pathlib import Path
from collections import Counter, defaultdict
from zipfile import ZipFile, ZIP_DEFLATED
from collections.abc import Mapping
# Support direct repository CLI and flattened self-contained Colab payload.
_stage3=Path(__file__).resolve().parent.parent/"stage3"
if _stage3.is_dir():sys.path.insert(0,str(_stage3))
from quality import digest, dump, jsonl, normalize, normalized_template, split_key, validate, reference, validate_tool, TARGET, grams, similarity, public_questions, additional_public_questions
from seed import build as seed_build
from expand import build_batches
from recovery import recover, canonical, stable, validate_roles

VERSION="stage3b-refinement-v1"
QWEN_MODEL="Qwen/Qwen2.5-1.5B-Instruct"
QWEN_REV="989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
# Model revision is pinned for reproducible candidate screening.
EMBED_MODEL="sentence-transformers/all-MiniLM-L6-v2"
EMBED_REV="c9745ed1d9f207416be6d2e6f8de32d1f16199bf"
SCREEN_MAX=25000
THRESHOLD=.90
SENSITIVE=re.compile(r"(?i)\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[A-Z0-9]{16}|password\s*[:=]\s*\S+|api[_ -]?key\s*[:=]\s*\S+)\b|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
CLAIMS=re.compile(r"\b(?:guarantee[ds]?|market share|according to|as of|in 20\d\d|approved by|verified by)\b|https?://|\b\d+(?:\.\d+)?%",re.I)

def primary(r):return next(m["content"] for m in r["messages"] if m["role"]=="user")
def user_context(r):return "\n".join(m["content"] for m in r["messages"] if m["role"]=="user")
def prompt_context(r):
    # Include preceding assistant turns and system context to avoid merging distinct multi-turn histories.
    return [{k:(canonical(v) if isinstance(v,str) else v) for k,v in m.items()} for m in r["messages"][:-1]]
def full_context(r):return [{k:(canonical(v) if isinstance(v,str) else v) for k,v in m.items()} for m in r["messages"]]
def split_of_row(r):return r.get("source_split","unknown")
def answer(r):return r["messages"][-1]["content"]
def masked_context(r):
    s=normalized_template(user_context(r))
    # Numeric/unit masking is a review signal only, not deletion.
    s=re.sub(r"\b(?:inr|usd|eur|gbp|cad|aud|jpy|brl|mxn|kes|pln|zar|sgd|lakh|crore|million|billion)\b","@currency",s)
    for k in ("industry","region"):
        entity=normalize(r.get("metadata",{}).get(k,""))
        if entity and entity not in ("unknown","unspecified"):
            s=re.sub(r"\b"+re.escape(entity)+r"\b","@"+k,s)
    return s

def status(row):
    """A conservative, per-dimension gate; structurally valid is not truthful."""
    flags=[]; dims={"structure":"pass","provenance":"unverified","numerical":"not_verified","tool":"not_verified","factual_support":"not_verified","advice_quality":"review_required","language":"review_required","conversation":"structural_only"}
    try:validate_roles(row["messages"])
    except ValueError as e:return "rejected",["structure:"+str(e)],dims|{"structure":"fail"}
    text="\n".join(m["content"] for m in row["messages"])
    if SENSITIVE.search(text):flags.append("possible_sensitive_data")
    if CLAIMS.search(answer(row)):flags.append("factual_or_quantitative_claim_review")
    if split_of_row(row)!="train" and row.get("origin")!="authored":flags.append("source_split_not_verified_training")
    if row.get("origin")=="authored":
        # Validate the actual original candidate envelope through Stage 3 canonical gate.
        try:validate(row["candidate"])
        except (ValueError,TypeError,KeyError,ArithmeticError) as e:return "rejected",["candidate_contract:"+str(e)],dims
        dims["provenance"]="project_original_author_declared"
        dims["factual_support"]="hypothetical_or_conditional_declared"
        if row["candidate"]["kind"]=="numeric":dims["numerical"]="exact_fraction_label_pass"
        if row["candidate"]["kind"]=="tool":dims["tool"]="portable_contract_pass"
        if flags and "possible_sensitive_data" in flags:return "quarantined",flags,dims
        return "machine_validated",flags,dims
    flags.append("legacy_provenance_and_reference_review")
    # Structured legacy examples may be objectively checked, but no automatic factual admission.
    spec=row.get("spec")
    try:
        obj=json.loads(answer(row))
    except (ValueError,TypeError):obj=None
    if isinstance(spec,dict) and isinstance(obj,dict) and {"metric","inputs","expected","unit"}<=spec.keys():
        try:
            expected=reference(spec["metric"],spec["inputs"])
            if spec["expected"]!=expected or obj.get("value")!=expected or obj.get("metric")!=spec["metric"] or obj.get("unit")!=spec["unit"]:
                dims["numerical"]="reference_mismatch";flags.append("numeric_label_mismatch")
            else:dims["numerical"]="reference_agreement_input_mapping_unverified"
        except (ValueError,TypeError,KeyError,ArithmeticError):dims["numerical"]="invalid_reference";flags.append("numeric_reference_invalid")
    if isinstance(obj,dict) and ("tool" in obj or "arguments" in obj):
        try:validate_tool(obj["tool"],obj["arguments"]);dims["tool"]="portable_schema_pass_input_mapping_unverified"
        except (ValueError,TypeError,KeyError,ArithmeticError):dims["tool"]="invalid_schema";flags.append("invalid_tool_schema")
    # Provide a separate legacy review queue, never a training admission.
    critical={"possible_sensitive_data","numeric_label_mismatch","numeric_reference_invalid","invalid_tool_schema","source_split_not_verified_training"}
    return ("quarantined" if critical.intersection(flags) else "review_required"),flags,dims

def originals(out):
    """Atomic original batch receipts. No generated padding or implicit approval."""
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    batches={"stage3_seed":seed_build(),**build_batches()}
    result=[];receipts={}
    for name,candidates in batches.items():
        p=out/(name+".jsonl");jsonl(p,candidates)
        h=digest(p.read_bytes());receipts[name]={"sha256":h,"rows":len(candidates)}
        for pos,c in enumerate(candidates,1):
            result.append({"id":c["id"],"source_id":"original:"+name,"source_sha256":h,"row_ordinal":pos,
                "source_split":"unassigned","origin":"authored","messages":c["messages"],"content_sha256":stable(c["messages"]),
                "metadata":{k:c[k] for k in ("category","family","source_group","industry","region","language","difficulty")},
                "provenance":c["provenance"],"spec":c.get("spec"),"candidate":c})
    return result,receipts

def adjudicate(rows, public):
    """Exact same full message history: keep one representative; different answers
    to same context: quarantine, don't assume paraphrase vs contradiction. Never
    collapse numeric, entity, or semantic near-neighbors solely on similarity.
    """
    records={}; by_content=defaultdict(list); by_context=defaultdict(list);by_template=defaultdict(list);public_hash={normalize(q) for q in public}
    for r in rows:
        if r["id"] in records:raise ValueError("duplicate row id")
        st,flags,dims=status(r)
        rec={"id":r["id"],"source_id":r["source_id"],"source_sha256":r["source_sha256"],"row_ordinal":r["row_ordinal"],
             "source_split":split_of_row(r),"origin":r.get("origin","legacy"),"status":st,"flags":flags,"quality":dims}
        records[r["id"]]=rec
        if st=="rejected":continue
        by_content[stable(full_context(r))].append(r)
        by_context[stable(prompt_context(r))].append(r)
        by_template[stable(masked_context(r))].append(r)
        if normalize(primary(r)) in public_hash:
            rec["flags"].append("public_exact_prompt")
            rec["status"]="quarantined"
    for group in by_content.values():
        if len(group)<2:continue
        # Never prefer an unverified validation/test to a training source.
        def rank(r):
            st=records[r["id"]]["status"]
            return (st!="machine_validated", r.get("origin")!="authored",split_of_row(r)!="train",r["id"])
        keep=min(group,key=rank)
        for r in group:
            if r is keep:continue
            rec=records[r["id"]];rec["status"]="merged_duplicate";rec["duplicate_of"]=keep["id"];rec["flags"].append("exact_full_context_and_answer_duplicate")
            # Cross-split duplicate means even representative requires review.
            if {split_of_row(x) for x in group}&{"validation","test","ambiguous"}:
                records[keep["id"]]["flags"].append("cross_split_exact_duplicate")
                records[keep["id"]]["status"]="quarantined"
    for group in by_context.values():
        if len({canonical(answer(r)) for r in group})>1:
            for r in group:
                rec=records[r["id"]];rec["flags"].append("same_context_different_answer_review")
                if rec["status"]!="merged_duplicate":rec["status"]="quarantined"
    for group in by_template.values():
        if len(group)>1:
            key=stable(masked_context(group[0]))
            for r in group:
                records[r["id"]]["template_group"]=key
                records[r["id"]]["flags"].append("masked_template_review")
    return records

def similarity_screen(rows, records, public, out, semantic=False, progress=print):
    """Compare unique primary prompts (preserving row-level IDs), plus public.
    Bounded matrices, no raw text in aggregate report. Near matches are held for
    review against public; peer similarity links splits but never auto-delete.
    """
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    groups=defaultdict(list)
    for r in rows:
        if records[r["id"]]["status"] not in ("merged_duplicate","rejected"):
            groups[normalize(primary(r))].append(r["id"])
    keys=sorted(groups); n=len(keys)
    exact_cross=0
    # A first-turn prompt can be shared across otherwise distinct conversations.
    for ids in groups.values():
        types={records[rid]["source_split"] for rid in ids}
        if "train" in types and types&{"validation","test"}:
            exact_cross+=1
            for rid in ids:
                rec=records[rid];rec["flags"].append("historical_exact_primary_cross_split_review")
                if rec["status"]=="review_required":rec["status"]="quarantined"
        if types&{"validation","test","ambiguous"}:
            for rid in ids:
                rec=records[rid]
                if rec["status"]=="machine_validated":rec["status"]="quarantined";rec["flags"].append("historical_evaluation_exact_prompt")
    # More conservative lexical screen on the authored candidates against
    # frozen public text, and group original peers by numeric-erased trigrams.
    authored=[r for r in rows if r.get("origin")=="authored" and records[r["id"]]["status"]=="machine_validated"]
    public_grams=[grams(q) for q in public]
    for r in authored:
        rg=grams(primary(r))
        if any(similarity(rg,pg)>=.65 for pg in public_grams):
            rec=records[r["id"]];rec["status"]="quarantined";rec["flags"].append("public_masked_trigram_review")
    if n>SCREEN_MAX:
        for rec in records.values():
            if rec["status"]=="machine_validated":rec["status"]="quarantined";rec["flags"].append("similarity_scope_exceeded")
        return {"scope_truncated":True,"unique":n,"lexical":{"status":"not_completed"},"semantic":{"status":"not_completed"}},[]
    if not n:return {"scope_truncated":False,"unique":0,"lexical":{"status":"empty"},"semantic":{"status":"not_run"}},[]
    pub=list(dict.fromkeys(normalize(q) for q in public));texts=[*keys,*pub]
    # Group peer matches via union-find to avoid retaining millions of pairwise edges.
    parent=list(range(n))
    def find(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    def union(i,j):
        a,b=find(i),find(j)
        if a!=b:parent[max(a,b)]=min(a,b)
    # Use source split metadata to flag cross-split matches, not arbitrary case order.
    def splitset(i):return {records[r]["source_split"] for r in groups[keys[i]]}
    split_sets=[splitset(i) for i in range(n)]
    def assess(matrix,method):
        near=set();cross=set();public_hits=set();historical_eval_hits=set()
        for start in range(0,n,128):
            scores=matrix[start:start+128]@matrix.T
            if hasattr(scores,"toarray"):scores=scores.toarray()
            scores=np.asarray(scores)
            for k in range(scores.shape[0]):
                i=start+k;scores[k,i]=-1
                for j in np.flatnonzero(scores[k]>=THRESHOLD):
                    j=int(j)
                    if j>=n:public_hits.add(i)
                    else:
                        near.add(i);union(i,j)
                        if split_sets[j]&{"validation","test","ambiguous"}:historical_eval_hits.add(i)
                        if ("train" in split_sets[i] and split_sets[j]&{"validation","test"}) or ("train" in split_sets[j] and split_sets[i]&{"validation","test"}):cross.update((i,j))
        for i in near:
            for rid in groups[keys[i]]:records[rid]["flags"].append(method+"_peer_review")
        for i in cross:
            for rid in groups[keys[i]]:
                rec=records[rid];rec["flags"].append(method+"_historical_cross_split_review")
                if rec["status"]=="review_required":rec["status"]="quarantined"
        for i in historical_eval_hits:
            for rid in groups[keys[i]]:
                rec=records[rid]
                if rec["origin"]=="authored":
                    rec["flags"].append(method+"_historical_eval_near_review")
                    if rec["status"]=="machine_validated":rec["status"]="quarantined"
        for i in public_hits:
            for rid in groups[keys[i]]:
                rec=records[rid];rec["flags"].append(method+"_public_near_review")
                if rec["status"] in ("machine_validated","review_required"):rec["status"]="quarantined"
        return {"status":"completed","threshold":THRESHOLD,"near_prompt_groups":len(near),"cross_split_groups":len(cross),"public_near_groups":len(public_hits),"historical_eval_near_groups":len(historical_eval_hits)}
    progress(f"Lexical similarity: {n} unique prompts, {len(pub)} public questions")
    report={"scope_truncated":False,"unique":n,"historical_exact_primary_cross_split_groups":exact_cross}
    try:
        lexical=TfidfVectorizer(analyzer="char",ngram_range=(3,5),max_features=100000,dtype=np.float32).fit_transform(texts)
        report["lexical"]=assess(lexical,"lexical")
    except Exception as exc:report["lexical"]={"status":"not_completed","error_type":type(exc).__name__}
    if semantic:
        try:
            from sentence_transformers import SentenceTransformer
            epath=Path(out)/"private_embedding_cache";epath.mkdir(parents=True,exist_ok=True)
            key=stable([VERSION,EMBED_MODEL,EMBED_REV,texts]); p=epath/(key+".npy")
            if p.exists():
                matrix=np.load(p,allow_pickle=False)
                if matrix.ndim!=2 or matrix.shape[0]!=len(texts) or not np.isfinite(matrix).all():raise ValueError("invalid embedding cache")
            else:
                progress("Computing local CPU MiniLM embeddings; no private prompts leave Drive.")
                model=SentenceTransformer(EMBED_MODEL,revision=EMBED_REV,device="cpu")
                # Batch checkpoints keyed by entire population and slice; resume without duplicate inference.
                chunks=[]
                for start in range(0,len(texts),256):
                    bp=epath/(key+f"-{start}.npy")
                    if bp.exists():
                        block=np.load(bp,allow_pickle=False)
                        if len(block)!=len(texts[start:start+256]) or block.ndim!=2 or not np.isfinite(block).all():raise ValueError("invalid batch embedding cache")
                    else:
                        block=model.encode(texts[start:start+256],batch_size=64,normalize_embeddings=True,show_progress_bar=False)
                        temp=bp.with_suffix(".tmp.npy");np.save(temp,block);os.replace(temp,bp)
                    chunks.append(block)
                    if start%2048==0:progress(f"Embedded {min(start+256,len(texts))}/{len(texts)}")
                matrix=np.concatenate(chunks);temp=p.with_suffix(".tmp.npy");np.save(temp,matrix);os.replace(temp,p)
            report["semantic"]=assess(matrix,"semantic")|{"model":EMBED_MODEL,"revision":EMBED_REV}
        except Exception as exc:report["semantic"]={"status":"not_completed","error_type":type(exc).__name__}
    else:report["semantic"]={"status":"not_run"}
    # Also group exact normalized primary parallels (different contexts) without deleting them.
    components=defaultdict(list)
    for i,key in enumerate(keys):
        components[find(i)].extend(groups[key])
    related=[sorted(v) for v in components.values() if len(v)>1]
    for component in related:
        gid=stable(component)
        for rid in component:records[rid]["similarity_group"]=gid
    # Masked trigram peers stay in the same provisional split; do not delete.
    grams_by_id=[(r["id"],grams(primary(r))) for r in authored if records[r["id"]]["status"]=="machine_validated"]
    trigram_pairs=0
    for i,(rid,g) in enumerate(grams_by_id):
        for other,h in grams_by_id[:i]:
            if similarity(g,h)>=.72:
                related.append([rid,other]);trigram_pairs+=1
                records[rid]["flags"].append("masked_trigram_peer_review")
                records[other]["flags"].append("masked_trigram_peer_review")
    report["masked_trigram_peer_pairs"]=trigram_pairs
    report["related_components"]=len(related)
    report["notice"]="Threshold flags are review signals; no semantic match automatically deleted."
    return report,related

def split_candidates(rows,records,related):
    """Only original technically validated rows, no legacy raw examples. Unresolved
    semantic issues and private-source overlap are not training approvals."""
    valid={r["id"]:r for r in rows if records[r["id"]]["status"]=="machine_validated"}
    parent={rid:rid for rid in valid}
    def find(x):
        while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
        return x
    def union(a,b):
        a,b=find(a),find(b)
        if a!=b:parent[max(a,b)]=min(a,b)
    groups={}
    for r in valid.values():
        rec=records[r["id"]]
        for field,value in [("family",r["metadata"]["family"]),("source_group",r["metadata"]["source_group"]),("template",rec.get("template_group")),("primary",normalize(primary(r)))]:
            if not value:continue
            key=(field,value)
            if key in groups:union(groups[key],r["id"])
            else:groups[key]=r["id"]
    for group in related:
        ids=[rid for rid in group if rid in valid]
        for rid in ids[1:]:union(ids[0],rid)
    components=defaultdict(list)
    for rid in valid:components[find(rid)].append(rid)
    # Stable grouped hash assignment; report actual distribution, not pretend exact ratios.
    splits={k:[] for k in ("train","validation","test")}
    for ids in components.values():
        group=stable(sorted(ids));split=split_key(group)
        for rid in sorted(ids):
            r=valid[rid];rec=records[rid];rec["candidate_split"]=split;rec["candidate_group"]=group
            candidate=dict(r["candidate"],split=split,prompt_sha256=stable(normalize(primary(r))),quality_status="machine_validated_candidate_independent_review_pending",split_group=group)
            splits[split].append(candidate)
    for values in splits.values():values.sort(key=lambda r:r["id"])
    return splits

def summarize_lengths(values):
    if not values:return {"rows":0}
    v=sorted(values); quant=lambda p:v[math.ceil(p*len(v))-1]
    return {"rows":len(v),"min":v[0],"mean":round(statistics.mean(v),3),"median":statistics.median(v),"p90":quant(.90),"p95":quant(.95),"p99":quant(.99),"max":v[-1],"total_tokens":sum(v),"over":{str(n):sum(x>n for x in v) for n in (512,1024,2048,4096)}}

def ids_from(encoded):
    ids=encoded["input_ids"] if isinstance(encoded,Mapping) else encoded
    if not isinstance(ids,(tuple,list)) or not ids or any(type(t) is not int for t in ids):raise ValueError("Expected flat nonempty token IDs")
    return ids

def tokenize_rows(rows, tok):
    total=[];prefix=[];responses=[]
    for r in rows:
        m=r["messages"]
        full=ids_from(tok.apply_chat_template(m,tokenize=True,add_generation_prompt=False))
        before=ids_from(tok.apply_chat_template(m[:-1],tokenize=True,add_generation_prompt=True))
        # Qwen chat template prefix must actually align before attributing response length.
        if full[:len(before)]!=before:raise ValueError("Chat template prefix mismatch")
        if len(full)<=len(before):raise ValueError("Empty final response token span")
        total.append(len(full));prefix.append(len(before));responses.append(len(full)-len(before))
    return {"status":"completed","unit":"input_ids","model":QWEN_MODEL,"revision":QWEN_REV,"full_conversation":summarize_lengths(total),"prefix_before_final_answer":summarize_lengths(prefix),"final_answer_including_template_suffix":summarize_lengths(responses)}

def run(root,out,public,semantic=False,tokenize=False,progress=print):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    started=time.time()
    previous={"status":"unavailable"}
    if root is not None:
        receipt=Path(root)/"Stage3_Dataset_Audit_v1"/"stage3_owner_report.json"
        if receipt.is_file() and not receipt.is_symlink():
            try:
                old=json.loads(receipt.read_text())
                if old.get("schema")=="stage3-owner-audit-v1":
                    previous={"status":"aggregate_prior_receipt_reused","recognized_pairs":old["stats"]["recognized_pairs"],
                              "unique_prompts":old["similarity"]["unique_normalized_prompts"],
                              "source_files_audited":old["source_files_audited"],
                              "note":"Old checkpoints store prompt hashes/text, not full answer histories. New recovery checkpoints are needed for label validation."}
            except (KeyError,ValueError,TypeError,OSError):previous={"status":"invalid_prior_receipt"}
    private,malformed,sources,recovery=recover(root,out,progress) if root is not None else ([],[],[],{"scope":"offline_no_Drive"})
    new,batches=originals(out/"original_batches")
    rows=[*new,*private]
    progress(f"Adjudicating {len(rows)} normalized records ({len(new)} original candidates)")
    ledger=adjudicate(rows,public)
    try:sim,related=similarity_screen(rows,ledger,public,out,semantic,progress)
    except ImportError as exc:sim,related={"scope_truncated":False,"lexical":{"status":"not_completed","error_type":type(exc).__name__},"semantic":{"status":"not_run"}},[]
    # When lexical screening unavailable, provisional machine label is held, not promoted.
    if sim.get("lexical",{}).get("status")!="completed":
        for rec in ledger.values():
            if rec["status"]=="machine_validated":rec["status"]="quarantined";rec["flags"].append("lexical_screen_not_completed")
    splits=split_candidates(rows,ledger,related)
    candidates=[r for values in splits.values() for r in values]
    from jsonschema import Draft202012Validator
    schema_path=Path(__file__).resolve().parent/"candidate_schema.json"
    if not schema_path.is_file():schema_path=Path(__file__).resolve().parent.parent/"stage3"/"candidate_schema.json"
    validator=Draft202012Validator(json.loads(schema_path.read_text()))
    for candidate in candidates:validator.validate(candidate)
    files={}
    for split,values in splits.items():
        p=out/"review_candidates"/(split+".jsonl");jsonl(p,values);files[p.name]={"rows":len(values),"sha256":digest(p.read_bytes())}
    # All raw private records and decisions are retained locally for manual review.
    rmap={r["id"]:r for r in rows}
    jsonl(out/"private_dispositions.jsonl",ledger.values())
    jsonl(out/"private_quarantine.jsonl",({"record":rmap[rid],"decision":rec} for rid,rec in ledger.items() if rec["status"] in ("quarantined","rejected","merged_duplicate")))
    review=sorted((r for r in ledger.values() if r["status"]=="review_required"),key=lambda r:(not r["quality"]["numerical"].startswith("reference_agreement"),not r["quality"]["tool"].startswith("portable_schema_pass"),r["id"]))
    jsonl(out/"private_review_queue.jsonl",({"record":rmap[rec["id"]],"decision":rec} for rec in review))
    # Proposed reference repairs are review-only (never silently overwrite the legacy labels).
    repairs=[]
    for rid,rec in ledger.items():
        if "numeric_label_mismatch" in rec["flags"]:
            spec=rmap[rid]["spec"]
            repairs.append({"id":rid,"metric":spec["metric"],"expected_reference":reference(spec["metric"],spec["inputs"]),"review":"verify prompt-to-input mapping and provenance before accepting"})
    jsonl(out/"private_numeric_repair_proposals.jsonl",repairs)
    jsonl(out/"private_malformed_ledger.jsonl",malformed)
    # A distinct training-approved file stays empty; no accidental use of review candidates.
    jsonl(out/"training_approved"/"train.jsonl",[])
    lengths={"status":"not_run"}
    if tokenize:
        try:
            from transformers import AutoTokenizer
            tok=AutoTokenizer.from_pretrained(QWEN_MODEL,revision=QWEN_REV,trust_remote_code=False)
            lengths=tokenize_rows(candidates,tok)
        except Exception as exc:lengths={"status":"not_completed","error_type":type(exc).__name__}
    def counts(key):return dict(sorted(Counter(r[key] for r in candidates).items()))
    categories=counts("category")
    def dispositions(origin):return dict(Counter(r["status"] for r in ledger.values() if r["origin"]==origin))
    seen={}
    exact_cross=set()
    for split,values in splits.items():
        for c in values:
            h=normalize(primary(c))
            if h in seen and seen[h]!=split:exact_cross.add(h)
            seen[h]=split
    if exact_cross:raise ValueError("Unexpected cross-split exact overlap")
    flags=Counter(flag for rec in ledger.values() for flag in rec["flags"])
    report={"version":VERSION,"scope":"owner Drive recovery" if root is not None else "offline original candidates only",
            "protected_paths_excluded":True,"public_questions_screened":len(public),"previous_owner_audit":previous,"legacy_recovery":recovery,"source_entries":len(sources),"normalized_legacy":len(private),
            "original_candidate_count":len(new),"new_stage3b_authored":len(new)-len(seed_build()),"batch_receipts":batches,
            "dispositions":{"legacy":dispositions("legacy"),"authored":dispositions("authored"),"malformed_rows":len(malformed)},
            "flag_counts":dict(flags),"similarity":sim,"candidate_splits":files,"schema_validated_candidates":len(candidates),
            "numerical_candidates":sum(r["kind"]=="numeric" for r in candidates),"structured_tool_candidates":sum(r["kind"]=="tool" for r in candidates),
            "candidate_distribution":{k:counts(k) for k in ("category","language","industry","region","difficulty","kind")},
            "target_total":sum(TARGET.values()),"category_candidate_gaps":{k:max(0,v-categories.get(k,0)) for k,v in TARGET.items()},
            "training_approved":0,"training_approved_gap":sum(TARGET.values()),
            "independent_review":"pending","protected_holdout_acceptance":"pending","exact_candidate_cross_split_overlap":0,
            "tokenizer_lengths":lengths,"corrected_labels_applied":0,"numeric_repair_proposals":len(repairs),"legacy_review_queue":len(review),
            "release_gate":"NO TRAINING: review, rights, label adjudication and independent holdout acceptance outstanding.",
            "elapsed_seconds":round(time.time()-started,2)}
    dump(out/"stage3b_report.json",report)
    dump(out/"source_audit_aggregate.json",sources)
    # Only aggregate evidence exits owner Drive; no raw prompts or individual private row IDs.
    archive=out/"BizPilot_Stage3B_Results.zip";tmp=archive.with_suffix(".tmp")
    with ZipFile(tmp,"w",ZIP_DEFLATED) as z:
        for p in (out/"stage3b_report.json",out/"source_audit_aggregate.json"):z.write(p,p.name)
    os.replace(tmp,archive)
    progress(json.dumps({k:report[k] for k in ("normalized_legacy","new_stage3b_authored","schema_validated_candidates","dispositions","training_approved","tokenizer_lengths")},indent=2))
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root");p.add_argument("--out",required=True);p.add_argument("--public",required=True);p.add_argument("--semantic",action="store_true");p.add_argument("--tokenize",action="store_true")
    a=p.parse_args();pub=public_questions(Path(a.public))+additional_public_questions(Path(a.public).parents[1]);run(a.root,a.out,pub,a.semantic,a.tokenize)
