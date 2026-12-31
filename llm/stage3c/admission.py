"""Fail-closed private adjudication, immutable receipts, review submission validation.
No model or network authority, no automatic training release.
"""
from __future__ import annotations
import csv,json,sys,re,os,time
from collections import Counter,defaultdict
from pathlib import Path,PurePosixPath
from fractions import Fraction
from zipfile import ZipFile,ZIP_DEFLATED
HERE=Path(__file__).resolve().parent
for p in (HERE.parent/"stage3b",HERE.parent/"stage3"):
    if p.is_dir():sys.path.insert(0,str(p))
from quality import (validate,validate_tool,reference,digest,atomic,jsonl,dump,normalize,grams,similarity,TARGET,public_questions,additional_public_questions)
from recovery import stable,validate_roles,forbidden
from refine import (status,primary,adjudicate,split_candidates,similarity_screen,tokenize_rows,QWEN_MODEL,QWEN_REV,EMBED_MODEL,EMBED_REV,VERSION as B_VERSION,THRESHOLD,SENSITIVE,CLAIMS)
from expansion import build_batches
from refine import originals as old_originals
from jsonschema import Draft202012Validator
VERSION="stage3c-adjudication-v1"
DIMENSIONS=("clarity","relevance","reasoning","specificity","actionability","numeric","facts","tools","conversation","language","originality","safety")
AUTHORIZED_REVIEW_TYPES={"independent_human","owner_human","ai_assisted"}
def require(x,msg):
    if not x:raise ValueError(msg)
def read_json(p):return json.loads(Path(p).read_text(encoding="utf-8"))
def read_lines(p):
    with Path(p).open(encoding="utf-8") as f:return [json.loads(l) for l in f if l.strip()]
def file_hash(p):
    import hashlib
    H=hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):H.update(b)
    return H.hexdigest()
def source_hash(root,logical,files):
    """Physical original source rehash, no evaluation/holdout traversal."""
    filename,sep,member=logical.partition("!")
    parts=PurePosixPath(filename)
    require(not parts.is_absolute() and ".." not in parts.parts and not forbidden(filename),"unsafe_source_path")
    p=Path(root).joinpath(*parts.parts)
    require(p.resolve().is_relative_to(Path(root).resolve()) and not p.is_symlink(),"unsafe_source")
    if filename not in files:files[filename]=file_hash(p)
    if not sep:return files[filename]
    require(not PurePosixPath(member).is_absolute() and ".." not in PurePosixPath(member).parts and not forbidden(member),"unsafe_member")
    with ZipFile(p) as z:
        entry=z.getinfo(member)
    return stable([files[filename],entry.CRC,entry.file_size,member])
def valid_identity(r,d,registry):
    require(r["id"]==d["id"] and r["source_id"]==d["source_id"] and r["source_sha256"]==d["source_sha256"] and r["row_ordinal"]==d["row_ordinal"],"ledger_mismatch")
    require(stable(r["messages"])==r["content_sha256"],"row_content_mismatch")
    require(stable([r["source_id"],r["source_sha256"],r["row_ordinal"]])==r["id"],"row_id_mismatch")
    require(registry.get(r["source_id"])==r["source_sha256"],"unregistered_source")
    require(digest(r["private_source_path"].encode())==r["source_id"],"source_path_mismatch")
    require(r["source_split"]==d["source_split"] and r["source_split"]!="protected","source_split_mismatch")
def load_owner(root,previous):
    previous=Path(previous);root=Path(root)
    require(previous.resolve().is_relative_to(root.resolve()),"private work path outside Drive")
    report=read_json(previous/"stage3b_report.json")
    require(report["version"]==B_VERSION and report["scope"]=="owner Drive recovery","wrong Stage 3B receipt")
    registry_rows=read_json(previous/"source_audit_aggregate.json")
    registry={r["source_id"]:r["source_sha256"] for r in registry_rows}
    require(len(registry)==len(registry_rows)==report["source_entries"],"source registry mismatch")
    ledger_list=read_lines(previous/"private_dispositions.jsonl");ledger={r["id"]:r for r in ledger_list}
    require(len(ledger)==len(ledger_list),"duplicate ledger ID")
    # Load one source-hashed recovery checkpoint per registry entry, not rescanning
    # unrelated files or repeating original normalization. Ignore stale cache versions.
    caches={}
    for p in sorted((previous/"private_recovery_cache").glob("*.json")):
        require(not p.is_symlink(),"cache symlink")
        data=read_json(p)
        key=data.get("source_id")
        if key not in registry or data.get("source_sha256")!=registry[key]:continue
        require(key not in caches,"duplicate registered checkpoint")
        caches[key]=data
    require(set(caches)==set(registry),"missing registered checkpoint")
    rows={};verified={};physical={};errors=Counter()
    for sid,data in caches.items():
        items=data["rows"]
        if items:
            try:verified[sid]=source_hash(root,items[0]["private_source_path"],physical)==registry[sid]
            except (OSError,ValueError,KeyError,RuntimeError):verified[sid]=False
        else:verified[sid]=None
        if verified[sid] is False:errors["source_changed_or_unavailable"]+=1
        for r in items:
            require(r["id"] not in rows and r["id"] in ledger,"duplicate or missing row")
            valid_identity(r,ledger[r["id"]],registry)
            rows[r["id"]]=r
    require(len(rows)==report["normalized_legacy"],"normalized count mismatch")
    legacy_decisions={rid:ledger[rid] for rid in rows}
    require(dict(Counter(r["status"] for r in legacy_decisions.values()))==report["dispositions"]["legacy"],"prior disposition mismatch")
    # Verify private queues and exact content receipts against recovered records.
    for filename,allowed in [("private_review_queue.jsonl",{"review_required"}),("private_quarantine.jsonl",{"quarantined","rejected","merged_duplicate"})]:
        queue=read_lines(previous/filename);seen=set()
        for item in queue:
            rid=item["record"]["id"]
            require(rid not in seen and rid in rows and item["record"]==rows[rid] and item["decision"]==legacy_decisions[rid] and ledger[rid]["status"] in allowed,"private queue mismatch")
            seen.add(rid)
        # Prior quarantine export can include authored rows, but no authored row should
        # occur in the actual legacy queue; fail closed rather than silently omit.
        require(seen=={rid for rid,d in legacy_decisions.items() if d["status"] in allowed},"incomplete prior queue")
    return report,rows,ledger,verified,errors

def full_tool_validation(messages):
    """Validate actual supported tool payloads and matching results, never treat
    arbitrary text/tool responses as verified execution."""
    from recovery import validate_roles
    validate_roles(messages)
    issues=[];calls=0
    seen=set()
    for m in messages:
        if m.get("function_call"):issues.append("legacy_function_call_requires_review")
        if m.get("tool_calls"):
            for c in m["tool_calls"]:
                try:
                    require(isinstance(c["id"],str) and c["id"] not in seen,"duplicate tool call ID")
                    seen.add(c["id"]);f=c["function"];args=f["arguments"]
                    if isinstance(args,str):args=json.loads(args)
                    validate_tool(f["name"],args);calls+=1
                    issues.append("tool_execution_unverified")
                except (KeyError,ValueError,TypeError,ArithmeticError):issues.append("invalid_structured_tool_call")
    return calls,sorted(set(issues))

def numeric_review(r):
    """Only typed independent references; input-to-prompt mapping cannot be
    inferred merely from an answer's own spec. Proposed repairs never self-authorize."""
    s=r.get("spec")
    if not isinstance(s,dict) or not {"metric","inputs","expected","unit"}<=s.keys():return {"status":"untyped","repair":None}
    try:
        a=json.loads(r["messages"][-1]["content"])
        expected=reference(s["metric"],s["inputs"])
        require(isinstance(a,dict),"not_json_object")
        require(a.get("metric")==s["metric"] and a.get("unit")==s["unit"],"metric_or_unit_mapping_mismatch")
        consistent=(a.get("value")==expected and s["expected"]==expected)
        if consistent:return {"status":"reference_agreement_mapping_unverified","repair":None}
        # Repair only a label value; preserve wording/units. A human must verify
        # prompt->input/metric binding before the proposal can be accepted.
        return {"status":"reference_mismatch","repair":{"metric":s["metric"],"unit":s["unit"],"correct_value":expected,"old_value":a.get("value"),"old_expected":s["expected"],"input_mapping_review_required":True}}
    except (ValueError,KeyError,TypeError,ArithmeticError):return {"status":"invalid_or_unverifiable_typed_reference","repair":None}

def explicit_numeric_repair(r,proposal):
    """Apply a strictly typed repair to a COPY only if earlier user explicitly
    supplied the exact metric/unit/inputs as JSON, then confirmed those inputs.
    Do not infer a text prompt mapping or replace a mislabeled metric/unit."""
    if proposal is None:return None
    try:
        m=r["messages"];spec=r["spec"]
        require(len(m)==5 and [x["role"] for x in m]==["system","user","assistant","user","assistant"],"no_explicit_confirmation_sequence")
        request=json.loads(m[1]["content"]);confirmation=json.loads(m[2]["content"])
        bound={k:spec[k] for k in ("metric","inputs","unit")}
        require(request==bound,"input_mapping_not_explicit")
        require(confirmation=={"status":"confirm",**bound},"confirmation_mapping_mismatch")
        require(m[3]["content"].strip().casefold() in {"confirmed","i confirm","confirmed. calculate using exactly those inputs."},"confirmation_not_explicit")
        answer=json.loads(m[-1]["content"])
        require(set(answer)<={"metric","unit","value","status"} and answer.get("status")=="calculated","free_text_or_other_claim")
        require(answer["metric"]==spec["metric"] and answer["unit"]==spec["unit"],"mapping_mismatch")
        candidate=json.loads(json.dumps(r,ensure_ascii=False))
        candidate["spec"]["expected"]=proposal["correct_value"];answer["value"]=proposal["correct_value"]
        candidate["messages"][-1]["content"]=json.dumps(answer,ensure_ascii=False,sort_keys=True)
        candidate["content_sha256"]=stable(candidate["messages"])
        require(numeric_review(candidate)["status"]=="reference_agreement_mapping_unverified","repair_failed_reference")
        return {"candidate_copy":candidate,"original_content_sha256":r["content_sha256"],"corrected_content_sha256":candidate["content_sha256"],"reason":"explicit JSON user mapping and exact confirmed inputs; deterministic reference; source rights/semantic/independent review still pending"}
    except (ValueError,KeyError,TypeError,ArithmeticError):return None

def check_legacy(r,d,source_verified,public):
    require(d["status"] in {"review_required","quarantined"},"unexpected adjudication input")
    issues=set(d["flags"]);dims={}
    st,flags,previous_dims=status(r);issues.update(flags);dims.update(previous_dims)
    if not source_verified:issues.add("source_integrity_not_verified")
    if r["source_split"]!="train":issues.add("historical_or_unknown_split")
    try:calls,tool_flags=full_tool_validation(r["messages"]);issues.update(tool_flags)
    except (ValueError,TypeError,KeyError):calls=0;issues.add("invalid_conversation")
    user_turns=[m["content"] for m in r["messages"] if m["role"]=="user"]
    if any(normalize(q) in public for q in user_turns):issues.add("public_exact_user_turn")
    nums=numeric_review(r)
    repair=explicit_numeric_repair(r,nums["repair"]) if source_verified and r["source_split"]=="train" else None
    if nums["status"] in {"reference_mismatch","invalid_or_unverifiable_typed_reference"}:issues.add("numerical_review_block")
    # Provenance assertions in raw examples are not authoritative verified rights.
    issues.add("rights_review_required");issues.add("subjective_quality_review_required")
    sensitive=bool(SENSITIVE.search("\n".join(m["content"] for m in r["messages"])))
    if sensitive:issues.add("sensitive_review_required")
    hard=(r["source_split"]!="train" or not source_verified or sensitive or
          any("public_" in x or "historical_cross_split" in x or "cross_split_exact" in x or "different_answer" in x for x in issues) or
          bool(issues&{"invalid_conversation","invalid_structured_tool_call","numerical_review_block","numeric_reference_invalid","invalid_tool_schema"}))
    # Existing quarantined rows stay quarantined unless individually adjudicated;
    # recovery is proposal-only, not an automatic promotion.
    final="quarantined" if hard or d["status"]=="quarantined" else "review_required"
    return {"id":r["id"],"row_sha256":r["content_sha256"],"source_sha256":r["source_sha256"],"source_id":r["source_id"],
            "source_split":r["source_split"],"prior_disposition":d["status"],"disposition":final,
            "reviewer_type":"automated_objective_checks","issues":sorted(issues),"checks":dims,
            "numeric":nums["status"],"repair_proposal":nums["repair"],"applied_repair_copy":repair,"structured_calls_validated":calls,
            "source_integrity_verified":source_verified is True,"prior_similarity_group":d.get("similarity_group"),
            "scenario_family":r.get("metadata",{}).get("family","unknown"),
            "review_rationale":"Objective checks only; provenance, factual support, semantic adjudication and subjective quality require evidence.",
            "version":VERSION,"training_approved":False}

def original_batches(out):
    old,receipts=old_originals(Path(out)/"batches/stage3b")
    rows=list(old);new={}
    for name,candidates in build_batches().items():
        p=Path(out)/"batches/stage3c"/(name+".jsonl");jsonl(p,candidates);h=file_hash(p)
        new[name]={"rows":len(candidates),"sha256":h}
        for i,c in enumerate(candidates,1):
            rows.append({"id":c["id"],"source_id":"original:stage3c:"+name,"source_sha256":h,"row_ordinal":i,"source_split":"unassigned","origin":"authored","messages":c["messages"],"content_sha256":stable(c["messages"]),"metadata":{k:c[k] for k in ("category","family","source_group","industry","region","language","difficulty")},"provenance":c["provenance"],"spec":c.get("spec"),"candidate":c})
    return rows,receipts,new

def review_packet(out,rows,decisions):
    """Private blinded examples, full review queue + stratified sample. Template
    is blank by design and sample-based review can never approve full population."""
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    items=[];mapping=[];groups=defaultdict(list)
    for r in rows:
        r_id=r["id"];d=decisions[r_id];status=d["disposition"]
        if status not in {"review_required","quarantined","machine_validated"}:continue
        rid=stable([VERSION,r_id,r["content_sha256"]])
        cat=r.get("metadata",{}).get("category","unknown")
        items.append({"review_id":rid,"messages":r["messages"]})
        mapping.append({"review_id":rid,"row_id":r_id,"content_sha256":r["content_sha256"],"category":cat,"kind":r.get("candidate",{}).get("kind","legacy"),"disposition":status,"issues":d.get("issues",[])})
        groups[(status,cat)].append(rid)
    items.sort(key=lambda r:r["review_id"]);mapping.sort(key=lambda r:r["review_id"])
    # Full packet contains private rows and must stay on Drive; only reviewer-authorized use.
    jsonl(out/"blinded_full.jsonl",items);jsonl(out/"private_review_mapping.jsonl",mapping)
    sample={x for group in groups.values() for x in sorted(group)[:min(5,len(group))]}
    jsonl(out/"blinded_stratified_sample.jsonl",(r for r in items if r["review_id"] in sample))
    def template(name,ids):
        import io
        buf=io.StringIO(newline="");w=csv.DictWriter(buf,fieldnames=["review_id","content_sha256","reviewer","reviewer_type",*DIMENSIONS,"critical_failure","rights_evidence","fact_evidence","input_mapping_evidence","similarity_decision","rationale","recommendation"])
        w.writeheader()
        for r in mapping:
            if r["review_id"] in ids:w.writerow({"review_id":r["review_id"],"content_sha256":r["content_sha256"]})
        atomic(out/name,buf.getvalue().encode())
    template("review_full.csv",{r["review_id"] for r in mapping});template("review_sample.csv",sample)
    dump(out/"review_manifest.json",{"version":VERSION,"full":len(mapping),"sample":len(sample),"sample_can_approve_population":False,"independence_verified":False,"rubric":list(DIMENSIONS),"rating":"0 incorrect, 1 partial, 2 meets requirement, NA only if dimension inapplicable (numeric/tools/facts); critical failure overrides any score","reviewer_instructions":"Review genuine evidence and rights; don't enter private credentials in rationale. Similarity decision distinguish distinct/duplicate/contamination/unresolved. A recommendation is not training approval."})
    return len(mapping),len(sample)

def import_review(mapping,submission):
    """Validate completeness and bind review to the immutable row hash.
    Scores are human/AI declarations; reviewer identity/independence never inferred."""
    by={r["review_id"]:r for r in mapping};require(len(by)==len(mapping),"duplicate mapping IDs")
    seen=set();results=[]
    for r in submission:
        rid=r["review_id"];require(rid in by and rid not in seen,"unknown or duplicate review ID");seen.add(rid)
        require(r["content_sha256"]==by[rid]["content_sha256"],"stale review row")
        if not r.get("reviewer","").strip() and not any(r.get(d,"").strip() for d in DIMENSIONS):continue
        require(r["reviewer"].strip() and r.get("reviewer_type") in AUTHORIZED_REVIEW_TYPES and r.get("rationale","").strip(),"incomplete review")
        for d in DIMENSIONS:
            require(not ((by[rid].get("kind")=="numeric" and d=="numeric" or by[rid].get("kind")=="tool" and d=="tools") and r.get(d)=="NA"),"required dimension cannot be NA")
            require(r.get(d) in ({"0","1","2","NA"} if d in {"numeric","tools","facts"} else {"0","1","2"}),"invalid rubric")
        require(r.get("critical_failure") in {"true","false"} and r.get("recommendation") in {"retain","correct","quarantine","reject"},"invalid review disposition")
        require(r.get("similarity_decision") in {"distinct","duplicate","contamination","unresolved","not_flagged"},"invalid similarity review")
        holds=set(by[rid].get("issues",[]))
        require(r["similarity_decision"]!="not_flagged" or not any("near" in f or "cross_split" in f or "peer_review" in f for f in holds),"similarity flag unresolved")
        hard=bool(holds&{"historical_or_unknown_split","source_integrity_not_verified","public_exact_user_turn","sensitive_review_required","invalid_conversation","invalid_structured_tool_call","numerical_review_block","invalid_tool_schema"})
        # Review recommendation only; no signed independent identity/protected gate.
        passes=(r["recommendation"]=="retain" and r["critical_failure"]=="false" and all(r[d] in {"2","NA"} for d in DIMENSIONS)
                and all(r.get(k,"").strip() for k in ("rights_evidence","fact_evidence","input_mapping_evidence"))
                and r["similarity_decision"] in {"distinct","not_flagged"} and not hard)
        results.append({"review_id":rid,"type":r["reviewer_type"],"recommendation":r["recommendation"],"rubric_pass_reported":passes,"independence_verified":False,"training_approved":False})
    return {"population":len(mapping),"reviewed":len(results),"coverage":len(results)/len(mapping) if mapping else 0,"by_type":dict(Counter(r["type"] for r in results)),"recommended_pass":sum(r["rubric_pass_reported"] for r in results),"approved":0,"independence_verified":False,"results":results}
