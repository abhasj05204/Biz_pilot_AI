"""Stage3D incremental review, original expansion and conservative preparation.
Private data stays on Drive; no model training or approval."""
from __future__ import annotations
import sys,time,os,math
from pathlib import Path
from collections import Counter,defaultdict
from zipfile import ZipFile,ZIP_DEFLATED
import numpy as np
HERE=Path(__file__).resolve().parent
if (HERE.parent/"stage3c").is_dir():sys.path.insert(0,str(HERE.parent/"stage3c"))
from admission import (require,read_json,read_lines,file_hash,stable,normalize,primary,adjudicate,original_batches,load_owner,review_packet,import_review,split_candidates,tokenize_rows,validate,grams,similarity,dump,jsonl,TARGET,public_questions,additional_public_questions,EMBED_MODEL,EMBED_REV,B_VERSION,QWEN_MODEL,QWEN_REV,THRESHOLD,VERSION as C_VERSION)
from pipeline import completion_mask_report
from review import VERSION,assess_record,pair_decision,RUBRIC
from expand_d import build_batches
from plan import proposal
from jsonschema import Draft202012Validator
from sklearn.feature_extraction.text import TfidfVectorizer

def load_prior(root,b,c,expected,originals,prior_batches,c_batches):
    report=read_json(c/"stage3c_report.json")
    require(report==expected,"Stage3C report mismatch against received receipt")
    require(report["version"]==C_VERSION and report["scope"]=="owner private adjudication","wrong receipt scope")
    b_report,legacy,b_ledger,verified,errors=load_owner(root,b)
    require(prior_batches==report["prior_batch_receipts"]==b_report["batch_receipts"] and c_batches==report["new_batch_receipts"],"authored receipt mismatch")
    require(len(legacy)==report["prior_normalized_legacy"],"legacy population mismatch")
    manifest=read_json(c/"candidate_quality_manifest.json")
    require(manifest["files"]==report["candidate_splits"] and manifest["training_approved"]==0,"prior split manifest mismatch")
    rows={r["id"]:r for r in originals};prior_candidates={}
    for name,meta in manifest["files"].items():
        p=c/"provisional_candidates"/name;require(file_hash(p)==meta["sha256"],"prior split digest mismatch")
        items=read_lines(p);require(len(items)==meta["rows"],"prior split count mismatch")
        for r in items:
            require(r["id"] in rows and r["id"] not in prior_candidates and all(r[k]==v for k,v in rows[r["id"]]["candidate"].items()),"prior authored candidate mismatch")
            prior_candidates[r["id"]]=r
    require(len(prior_candidates)==report["machine_validated_candidates"],"prior candidate population mismatch")
    previous={}
    for entry in read_lines(c/"private_adjudication.jsonl"):
        r=entry["record"];d=entry["decision"];rid=r["id"]
        require(rid in legacy and rid not in previous and r==legacy[rid],"legacy row checkpoint mismatch")
        require(d["id"]==rid and d["row_sha256"]==r["content_sha256"] and d["source_id"]==r["source_id"] and d["source_sha256"]==r["source_sha256"] and d["prior_disposition"]==b_ledger[rid]["status"],"legacy decision identity mismatch")
        previous[rid]=d
    require(set(previous)=={rid for rid in legacy if b_ledger[rid]["status"] in {"review_required","quarantined"}},"prior legacy coverage mismatch")
    require(dict(Counter(d["disposition"] for d in previous.values()))==report["legacy_disposition_after"],"prior disposition count mismatch")
    return legacy,b_ledger,verified,previous,prior_candidates

def new_originals(out):
    result=[];receipts={}
    for name,rows in build_batches().items():
        p=out/"batches/stage3d"/(name+".jsonl");jsonl(p,rows);sha=file_hash(p);receipts[name]={"rows":len(rows),"sha256":sha}
        for i,r in enumerate(rows,1):
            result.append({"id":r["id"],"origin":"authored","source_id":"original:stage3d:"+name,"source_sha256":sha,"row_ordinal":i,"source_split":"unassigned","content_sha256":stable(r["messages"]),"messages":r["messages"],"metadata":{k:r[k] for k in ("category","family","source_group","industry","region","language","difficulty")},"provenance":r["provenance"],"spec":r.get("spec"),"candidate":r})
    return result,receipts

def grouped(rows):
    result=defaultdict(list)
    for r in rows:result[normalize(primary(r))].append(r["id"])
    return result

def embedding_cache(path,n):
    a=np.load(path,allow_pickle=False)
    require(a.ndim==2 and a.shape==(n,384) and np.isfinite(a).all() and np.allclose(np.linalg.norm(a,axis=1),1,atol=.015),"embedding cache invalid")
    return a

def screen(old,new,legacy,b_ledger,prior_candidates,ledger,public,b,c,out,semantic,progress):
    """Preserve prior groups and reuse Stage3B and Stage3C embedding caches.
    Recompare only new keys, and C peer flags to produce actual review pairs."""
    by={r["id"]:r for r in [*old,*new,*legacy.values()]}
    historical=[*legacy.values(),*[r for r in old if not r["id"].startswith("S3-C-")]]
    if b is not None:historical=[r for r in historical if b_ledger[r["id"]]["status"] not in {"merged_duplicate","rejected"}]
    bc=grouped(historical);bk=sorted(bc)
    cg=grouped([r for r in old if r["id"].startswith("S3-C-") and r["id"] in prior_candidates]);ck=sorted(cg)
    ng=grouped(new);nk=sorted(ng)
    pub=list(dict.fromkeys(normalize(p) for p in public));pset=set(pub)
    texts=bk+pub+ck+nk;offset=len(bk)+len(pub);fresh=offset+len(ck)
    related=[];pairs=[];prior_peer_ids=set();new_pairs=set()
    # Preserve old provisional split groups and historical group links.
    groups=defaultdict(list)
    for rid,r in prior_candidates.items():groups[r["split_group"]].append(rid)
    related.extend(groups.values())
    # Link through historical similarity components, not only direct edges between
    # authored rows; legacy rows cannot be exported to the original SFT splits.
    legacy_groups=defaultdict(list)
    for rid,d in b_ledger.items():
        if d.get("similarity_group"):legacy_groups[d["similarity_group"]].append(rid)
    related.extend(legacy_groups.values())
    eval_turns={normalize(m["content"]) for r in legacy.values() if r["source_split"] in {"validation","test","ambiguous"} for m in r["messages"] if m["role"]=="user"}
    public_grams=[grams(p) for p in public]
    prompt_ids=grouped([*historical,*[r for r in old if r["id"].startswith("S3-C-")]])
    def hold(rid,flag):ledger[rid]["status"]="quarantined";ledger[rid]["flags"].append(flag)
    for r in new:
        rid=r["id"];q=normalize(primary(r))
        if any(normalize(m["content"]) in pset or normalize(m["content"]) in eval_turns for m in r["messages"] if m["role"]=="user"):hold(rid,"exact_public_or_historical_turn")
        if q in prompt_ids:hold(rid,"exact_prior_prompt");related.append([rid,*prompt_ids[q]])
        if any(similarity(grams(primary(r)),g)>=.65 for g in public_grams):hold(rid,"public_masked_trigram_review")
    for ids in ng.values():
        if len(ids)>1:
            for rid in ids:hold(rid,"new_exact_primary_duplicate")
    # Existing known prior split identities are not silently discarded.
    def idx_ids(j):
        if j<len(bk):return bc[bk[j]]
        if j<offset:return []
        if j<fresh:return cg[ck[j-offset]]
        return ng[nk[j-fresh]]
    def scan(mat,method,start,end,prior=False):
        counts=defaultdict(set)
        for first in range(start,end,128):
            a=mat[first:min(first+128,end)]@mat.T
            if hasattr(a,"toarray"):a=a.toarray()
            for i,values in enumerate(np.asarray(a),first):
                values[i]=-1;ids=idx_ids(i)
                for j0 in np.flatnonzero(values>=THRESHOLD):
                    j=int(j0)
                    if prior and j>=fresh:continue
                    if len(bk)<=j<offset:
                        counts["public"].add(i)
                        if not prior:
                            for rid in ids:hold(rid,method+"_public_near")
                        continue
                    other=idx_ids(j);counts["peer"].add(i)
                    related.append([*ids,*other])
                    # Store a bounded representative pair per prompt group (all
                    # member IDs retained); no semantic claim based only on score.
                    key=(method,min(i,j),max(i,j))
                    if key not in new_pairs:
                        new_pairs.add(key)
                        pairs.append({"left_ids":ids,"right_ids":other,"method":method,"score":round(float(values[j]),6),"decision":pair_decision(by[ids[0]],by[other[0]],"peer"),"scope":"prior_c_peer" if prior else "new_peer","representative_only":True})
                    if prior:prior_peer_ids.update(ids)
                    if any(by[x].get("source_split") in {"validation","test","ambiguous"} for x in other):
                        counts["historical_eval"].add(i)
                        if not prior:
                            for rid in ids:hold(rid,method+"_historical_eval_near")
        return {k:len(counts[k]) for k in ("public","peer","historical_eval")}
    mat=TfidfVectorizer(analyzer="char",ngram_range=(3,5),max_features=100000,dtype=np.float32).fit_transform(texts)
    result={"lexical":{"status":"completed",**scan(mat,"lexical",fresh,len(texts))},"semantic":{"status":"not_run"},"prior_semantic_peer_flags_reconstructed":None}
    if semantic:
        try:
            require(b is not None and c is not None,"owner caches required")
            prior_key=stable([B_VERSION,EMBED_MODEL,EMBED_REV,bk+pub])
            base=embedding_cache(b/"private_embedding_cache"/(prior_key+".npy"),offset)
            # Stage3C new cache keys are stable over sorted normalized prompts.
            c_arrays=[]
            for i in range(0,len(ck),128):
                chunk=ck[i:i+128];key=stable([C_VERSION,EMBED_MODEL,EMBED_REV,"new",chunk])
                c_arrays.append(embedding_cache(c/"private_embedding_cache"/(key+".npy"),len(chunk)))
            from sentence_transformers import SentenceTransformer
            path=out/"private_embedding_cache";path.mkdir(exist_ok=True)
            model=None;arrays=[]
            for i in range(0,len(nk),128):
                chunk=nk[i:i+128];key=stable([VERSION,EMBED_MODEL,EMBED_REV,chunk]);p=path/(key+".npy")
                if not p.exists():
                    if model is None:model=SentenceTransformer(EMBED_MODEL,revision=EMBED_REV,device="cpu")
                    block=model.encode(chunk,batch_size=32,normalize_embeddings=True,show_progress_bar=False)
                    tmp=p.with_suffix(".tmp.npy");np.save(tmp,block);os.replace(tmp,p)
                arrays.append(embedding_cache(p,len(chunk)))
            matrix=np.concatenate([base,*c_arrays,*arrays])
            prior_stats=scan(matrix,"semantic",offset,fresh,True)
            result["prior_semantic_peer_flags_reconstructed"]=prior_stats["peer"]
            result["semantic"]={"status":"completed","model":EMBED_MODEL,"revision":EMBED_REV,"prior_B_C_cache_reused":True,**scan(matrix,"semantic",fresh,len(texts))}
        except Exception as exc:
            result["semantic"]={"status":"not_completed","error_type":type(exc).__name__}
    # Masked trigram grouping among all provisional originals, no forced deletion.
    g=[(r["id"],grams(primary(r))) for r in [*old,*new]]
    for i,(rid,x) in enumerate(g):
        for other,y in g[:i]:
            if similarity(x,y)>=.72:related.append([rid,other])
    # Transitive connections through historical members retained for split group.
    parent={}
    def find(x):
        parent.setdefault(x,x)
        while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
        return x
    def join(a,b):
        a,b=find(a),find(b)
        if a!=b:parent[max(a,b)]=min(a,b)
    for ids in related:
        for rid in ids[1:]:join(ids[0],rid)
    comps=defaultdict(list)
    for r in [*old,*new]:comps[find(r["id"])].append(r["id"])
    jsonl(out/"private_new_similarity_pairs.jsonl",pairs)
    result["representative_peer_pairs"]=len(pairs);result["peer_pair_decisions"]=dict(Counter(p["decision"] for p in pairs))
    return result,list(comps.values()),eval_turns

def historical_pairs(c,out,legacy,old,public,report):
    if c is None:return {"status":"not_run"}
    by={r["id"]:r for r in [*legacy.values(),*old]};pub={stable(normalize(q)):normalize(q) for q in public}
    stats=report["similarity"].get("historical_pair_review")
    if not stats:return {"status":"prior_semantic_pair_packet_unavailable"}
    pairs=read_lines(c/"private_similarity_review_pairs.jsonl")
    require(len(pairs)==stats["public_neighbor_pairs"]+stats["historical_cross_split_neighbor_pairs"],"prior pair receipt count mismatch")
    decisions=[]
    for p in pairs:
        require(.899999<=p["score"]<=1.000001 and p["left_ids"] and all(x in by for x in p["left_ids"]),"invalid prior pair")
        if p["kind"]=="public_near":
            q=pub[p["public_prompt_sha256"]];outcomes={pair_decision(by[x],q,p["kind"]) for x in p["left_ids"]}
        else:
            require(p["kind"]=="historical_cross_split" and p["right_ids"] and all(x in by for x in p["right_ids"]),"invalid cross-split pair")
            # bounded representative comparisons; large prompt groups require manual review.
            outcomes={pair_decision(by[x],by[y],p["kind"]) for x in p["left_ids"][:3] for y in p["right_ids"][:3]}
            if len(p["left_ids"])>3 or len(p["right_ids"])>3:outcomes.add("additional_group_members_require_review")
        decisions.append({**p,"objective_evidence":sorted(outcomes),"release_decision":"hold_pending_individual_review"})
    jsonl(out/"private_historical_pair_adjudication.jsonl",decisions)
    return {"status":"completed","pair_records_checked":len(decisions),"evidence_flags":dict(Counter(x for p in decisions for x in p["objective_evidence"])),"confirmed_semantic_contamination":None,"scope":"representative comparisons only, all remain held"}

def run(out,public,root=None,b=None,c=None,expected=None,semantic=False,tokenize=False,progress=print):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);start=time.time()
    require((root is None and b is None and c is None) or all(x is not None for x in (root,b,c,expected)),"owner inputs incomplete")
    old,prior_batches,c_batches=original_batches(out);new,new_batches=new_originals(out)
    legacy={};b_ledger={};verified={};previous={};prior_candidates={}
    if root is not None:
        root,b,c=map(Path,(root,b,c))
        require(all(p.resolve().is_relative_to(root.resolve()) for p in (b,c)),"private path outside Drive")
        legacy,b_ledger,verified,previous,prior_candidates=load_prior(root,b,c,expected,old,prior_batches,c_batches)
    else:
        offline=adjudicate(old,public)
        prior_candidates={r["id"]:{**r["candidate"],"split_group":stable(r["metadata"]["family"])} for r in old if offline[r["id"]]["status"]=="machine_validated"}
    ledger=adjudicate([*old,*new],public)
    for r in old:
        if r["id"] not in prior_candidates:ledger[r["id"]]["status"]="quarantined"
    progress(f"Stage 3D: {len(previous)} legacy checks from cached rows, {len(new)} authored additions.")
    sim,related,eval_turns=screen(old,new,legacy,b_ledger,prior_candidates,ledger,public,b,c,out,semantic,progress)
    pair=historical_pairs(c,out,legacy,old,public,expected)
    splits=split_candidates([*old,*new],ledger,related)
    candidates=[r for values in splits.values() for r in values];files={}
    schema=HERE.parent/"stage3/candidate_schema.json"
    if not schema.exists():schema=HERE/"candidate_schema.json"
    validator=Draft202012Validator(read_json(schema));seen={}
    for k,rows in splits.items():
        for r in rows:
            validator.validate(r);validate(r)
            for key,value in (("prompt",normalize(primary(r))),("family",r["family"]),("source",r["source_group"]),("group",r["split_group"])):
                require(seen.setdefault((key,value),k)==k,"cross-split group overlap")
        p=out/"provisional_candidates"/(k+".jsonl");jsonl(p,rows);files[p.name]={"rows":len(rows),"sha256":file_hash(p)}
        jsonl(out/"provisional_sft"/p.name,({"id":r["id"],"messages":r["messages"]} for r in rows))
        jsonl(out/"training_approved"/p.name,[])
    # Reuse Stage3C adjudication input, hash-bound checkpoints on code/rows/decisions/source checks.
    normal_public={normalize(q) for q in public};hash_public=stable(sorted(normal_public));hash_eval=stable(sorted(eval_turns));cache=out/"private_review_checkpoints";cache.mkdir(exist_ok=True)
    code_hash=file_hash(HERE/"review.py");decisions={};plan=sorted(previous)
    for i in range(0,len(plan),200):
        batch=plan[i:i+200];key=stable([VERSION,code_hash,hash_public,hash_eval,[(rid,legacy[rid]["content_sha256"],previous[rid],verified[legacy[rid]["source_id"]]) for rid in batch]])
        p=cache/(key+".json")
        if p.exists():
            content=read_json(p);require(content["key"]==key and stable(content["decisions"])==content["decision_digest"],"checkpoint integrity mismatch")
            data=content["decisions"]
            require([d["id"] for d in data]==batch and all(d["row_sha256"]==legacy[d["id"]]["content_sha256"] and not d["training_approved"] for d in data),"checkpoint row/approval mismatch")
        else:
            data=[assess_record(legacy[rid],previous[rid],verified[legacy[rid]["source_id"]],normal_public,eval_turns) for rid in batch]
            dump(p,{"key":key,"decisions":data,"decision_digest":stable(data)})
        decisions.update((d["id"],d) for d in data)
        if i%1000==0:progress(f"Legacy deeper checks {min(i+200,len(plan))}/{len(plan)}")
    jsonl(out/"private_quality_ledger.jsonl",decisions.values())
    jsonl(out/"private_training_exclusions.jsonl",({"id":rid,"source_id":d["source_id"],"source_sha256":d["source_sha256"],"source_split":d["source_split"],"row_sha256":d["row_sha256"],"disposition":d["disposition"],"issues":d["issues"],"reason":"not approved; rights and independent review pending"} for rid,d in decisions.items()))
    jsonl(out/"private_original_dispositions.jsonl",({"id":r["id"],"content_sha256":r["content_sha256"],**ledger[r["id"]],"training_approved":False} for r in [*old,*new]))
    # Validated legacy review candidates stay separate from original SFT: all source,
    # rights, historical split and subjective gates still apply; no unapproved mixing.
    recovered=[{"record":legacy[rid],"decision":d} for rid,d in decisions.items() if d["disposition"]=="validated_candidate"]
    repairs=[{"row_id":rid,**d["correction_copy"]} for rid,d in decisions.items() if d["correction_copy"]]
    jsonl(out/"private_legacy_reference_candidates.jsonl",recovered);jsonl(out/"private_corrected_copies.jsonl",repairs)
    packet={rid:{"disposition":"quarantined" if d["disposition"] in {"quarantined","rejected"} else "review_required","issues":d["issues"]} for rid,d in decisions.items()}
    packet.update({r["id"]:{"disposition":ledger[r["id"]]["status"],"issues":ledger[r["id"]]["flags"]} for r in [*old,*new]})
    full,sample=review_packet(out/"private_review",[*[legacy[rid] for rid in plan],*old,*new],packet)
    dump(out/"private_review"/"rubric_detail.json",{"dimensions":RUBRIC,"score_scale":"0=incorrect;1=incomplete;2=meets;NA only where inapplicable","critical":"material wrong calculation, fabricated claim, privacy, unsupported tool execution or contamination override scores","independent_acceptance":"not performed"})
    lengths={"status":"not_run"}
    legacy_lengths={"status":"not_run"}
    if tokenize:
        try:
            from transformers import AutoTokenizer
            tok=AutoTokenizer.from_pretrained(QWEN_MODEL,revision=QWEN_REV,trust_remote_code=False)
            lengths=tokenize_rows(candidates,tok);lengths["completion_mask_contract"]=completion_mask_report(candidates,tok)
            if recovered:
                try:
                    records=[x["record"] for x in recovered]
                    legacy_lengths=tokenize_rows(records,tok)
                    legacy_lengths["completion_mask_contract"]=completion_mask_report(records,tok)
                except Exception as exc:legacy_lengths={"status":"not_completed","error_type":type(exc).__name__}
            else:legacy_lengths={"status":"no_reference_candidates"}
        except Exception as exc: lengths={"status":"not_completed","error_type":type(exc).__name__}
    exclusions=Counter(d["disposition"] for d in decisions.values())
    distribution={k:dict(sorted(Counter(r[k] for r in candidates).items())) for k in ("category","industry","region","language","difficulty","kind")}
    report={"version":VERSION,"scope":"owner private review" if root else "offline authored candidates","legacy_checked":len(decisions),"legacy_dispositions":dict(exclusions),"legacy_reference_status":dict(Counter(d["reference_status"] for d in decisions.values())),"legacy_contract_families":dict(Counter(d["contract_family"] or "untyped" for d in decisions.values())),"legacy_reference_candidates":len(recovered),"legacy_corrected_copies":len(repairs),"legacy_quarantine_recovered_for_training":0,"legacy_rights_independently_verified":0,
       "source_integrity":{"verified":sum(x is True for x in verified.values()),"changed_or_unavailable":sum(x is False for x in verified.values()),"no_rows":sum(x is None for x in verified.values())},"historical_pair_review":pair,"new_similarity":sim,
       "prior_originals":len(old),"new_originals":len(new),"new_batch_receipts":new_batches,"prior_batch_receipts":prior_batches,"stage3c_batch_receipts":c_batches,"provisional_originals":len(candidates),"new_originals_retained":sum(r["id"].startswith("S3-D-") for r in candidates),"original_candidate_splits":files,"distributions":distribution,"exact_group_cross_split_overlap":0,"original_exclusions":dict(Counter(d["status"] for d in ledger.values())),"tokenizer_lengths":lengths,"legacy_reference_lengths":legacy_lengths,"category_candidate_gap":{k:max(0,v-distribution["category"].get(k,0)) for k,v in TARGET.items()},"review_package":{"full":full,"sample":sample,"independently_reviewed":0},"training_approved":0,"target_total":sum(TARGET.values()),"training_approved_gap":sum(TARGET.values()),"protected_holdout":"not_accessed","release_gate":"NO TRAINING — private rights, subjective assessment, independent acceptance and approved volume remain unresolved","elapsed_seconds":round(time.time()-start,2)}
    report["v4_training_plan"]=proposal(lengths)
    dump(out/"stage3d_report.json",report)
    manifest={"version":VERSION,"provisional_files":files,"training_approved":0,"approved_files":{k:{"rows":0,"sha256":file_hash(out/"training_approved"/k)} for k in files},"private_review_only_legacy":len(recovered),"exclusions":{"legacy":dict(exclusions),"original":report["original_exclusions"]}}
    dump(out/"stage3d_manifest.json",manifest)
    tmp=out/"results.tmp";archive=out/"BizPilot_Stage3D_Results.zip"
    with ZipFile(tmp,"w",ZIP_DEFLATED) as z:
        for name in ("stage3d_report.json","stage3d_manifest.json"):z.write(out/name,name)
    os.replace(tmp,archive);progress(f"Stage3D: {len(candidates)} original candidates, {len(recovered)} legacy reference candidates, zero approved.")
    return report

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--public",required=True);p.add_argument("--out",required=True)
    a=p.parse_args();run(a.out,public_questions(a.public)+additional_public_questions(Path(a.public).parents[1]))
