"""Stage 3C CPU pipeline. Incremental screening against verified Stage 3B cache.
No paid API, no private data upload, no training-approved export.
"""
from admission import *
import numpy as np

def build_historical_pairs(prior,keys,pub,old_groups,old_ledger,out):
    """Recover nearest flagged pairs from the previous exact embedding cache.
    Review packet contains IDs/public prompt hashes, not a false auto-adjudication."""
    rows=[]
    types=[{old_ledger[r]["source_split"] for r in old_groups[k]} for k in keys]
    def best(i,indices):
        if not indices:return []
        scores=prior[indices]@prior[i]
        good=np.flatnonzero(scores>=THRESHOLD)
        return [(indices[j],float(scores[j])) for j in sorted(good,key=lambda j:(-scores[j],indices[j]))[:3]]
    eval_ids=[j for j,t in enumerate(types) if t&{"validation","test","ambiguous"}]
    train_ids=[j for j,t in enumerate(types) if "train" in t]
    indexed=0;public_count=0;cross_count=0
    for i,key in enumerate(keys):
        ids=old_groups[key];flags={f for rid in ids for f in old_ledger[rid].get("flags",[])}
        if "semantic_public_near_review" in flags:
            indexed+=1
            for j,score in best(i,list(range(len(keys),len(keys)+len(pub)))):
                rows.append({"left_ids":ids,"public_prompt_sha256":stable(pub[j-len(keys)]),"score":round(score,6),"kind":"public_near","decision":"review_required"});public_count+=1
        if "semantic_historical_cross_split_review" in flags:
            indexed+=1
            neighbors=set()
            if "train" in types[i]:neighbors.update(eval_ids)
            if types[i]&{"validation","test"}:neighbors.update(train_ids)
            neighbors.discard(i)
            for j,score in best(i,sorted(neighbors)):
                rows.append({"left_ids":ids,"right_ids":old_groups[keys[j]],"score":round(score,6),"kind":"historical_cross_split","decision":"review_required"});cross_count+=1
    jsonl(Path(out)/"private_similarity_review_pairs.jsonl",rows)
    return {"status":"completed","flagged_group_checks":indexed,"public_neighbor_pairs":public_count,"historical_cross_split_neighbor_pairs":cross_count,"confirmed_contamination":None,"top_matches_per_direction":3,"notes":"Nearest flagged pairs only; not all edges. Individual content/provenance review remains required."}

def incremental_screen(old_rows,old_ledger,new_rows,ledger,public,previous,out,semantic,progress):
    from sklearn.feature_extraction.text import TfidfVectorizer
    old_groups=defaultdict(list);new_groups=defaultdict(list)
    for r in old_rows:
        d=old_ledger[r["id"]]
        if d["status"] not in {"merged_duplicate","rejected"}:old_groups[normalize(primary(r))].append(r["id"])
    for r in new_rows:
        if ledger[r["id"]]["status"]=="machine_validated":new_groups[normalize(primary(r))].append(r["id"])
    keys=sorted(old_groups);pub=list(dict.fromkeys(normalize(q) for q in public));fresh=sorted(new_groups)
    texts=[*keys,*pub,*fresh];offset=len(keys)+len(pub)
    related=defaultdict(set)
    for rid,d in old_ledger.items():
        if d.get("similarity_group"):related[d["similarity_group"]].add(rid)
    # Add prior similarity groups and retain old source/family assignment.
    parent={}
    def find(x):
        parent.setdefault(x,x)
        while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
        return x
    def union(a,b):
        a,b=find(a),find(b)
        if a!=b:parent[max(a,b)]=min(a,b)
    for ids in related.values():
        ids=sorted(ids)
        for rid in ids[1:]:union(ids[0],rid)
    for ids in [*old_groups.values(),*new_groups.values()]:
        for rid in ids[1:]:union(ids[0],rid)
    row_by={r["id"]:r for r in [*old_rows,*new_rows]}
    def hold(rid,flag):
        d=ledger[rid];d["flags"].append(flag)
        if d["status"]=="machine_validated":d["status"]="quarantined"
    pubset=set(pub);pgrams=[grams(q) for q in public]
    # Normalized exact matching across all source turns; first turn is the
    # semantic embedding scope. Masked grams do not delete meaningful peers.
    historical_turns={normalize(m["content"]) for r in old_rows if r.get("source_split") in {"validation","test","ambiguous"} for m in r["messages"] if m["role"]=="user"}
    for r in new_rows:
        rid=r["id"]
        if rid not in ledger:continue
        turns=[normalize(m["content"]) for m in r["messages"] if m["role"]=="user"]
        if any(q in pubset or q in historical_turns for q in turns[:1]+[q for q in turns[1:] if len(q.split())>=8 and not q.startswith(("confirmed ","i confirm "))]):hold(rid,"exact_public_or_historical_user_turn")
        q=normalize(primary(r))
        if q in old_groups:
            hold(rid,"exact_prior_prompt_requires_review")
            for other in old_groups[q]:union(rid,other)
        if any(similarity(grams(primary(r)),g)>=.65 for g in pgrams):hold(rid,"public_masked_trigram_review")
    def assess(matrix,method):
        near=set();cross=set();public_hits=set();historical_hits=set()
        for start in range(0,len(fresh),128):
            scores=matrix[offset+start:offset+start+128]@matrix.T
            if hasattr(scores,"toarray"):scores=scores.toarray()
            for k,arr in enumerate(np.asarray(scores)):
                i=start+k;arr[offset+i]=-1;ids=new_groups[fresh[i]]
                for j in np.flatnonzero(arr>=THRESHOLD):
                    j=int(j)
                    if len(keys)<=j<offset:
                        public_hits.add(i)
                        for rid in ids:hold(rid,method+"_public_near_review")
                        continue
                    other=old_groups[keys[j]] if j<len(keys) else new_groups[fresh[j-offset]]
                    near.add(i)
                    for rid in ids:
                        ledger[rid]["flags"].append(method+"_peer_review")
                        for o in other:
                            union(rid,o)
                            if row_by[o].get("source_split") in {"validation","test","ambiguous"}:
                                historical_hits.add(i);hold(rid,method+"_historical_eval_near_review")
                            if row_by[o].get("source_split")=="train":cross.add(i)
        return {"status":"completed","new_unique_prompts_with_peer":len(near),"new_public_near":len(public_hits),"new_historical_eval_near":len(historical_hits),"new_historical_train_near":len(cross),"threshold":THRESHOLD}
    result={"prior_unique_prompts":len(keys),"new_unique_prompts":len(fresh),"public_unique_prompts":len(pub),"previous_semantic_cache_reused":False,"semantic":{"status":"not_run"}}
    if fresh:
        mat=TfidfVectorizer(analyzer="char",ngram_range=(3,5),max_features=100000,dtype=np.float32).fit_transform(texts)
        result["lexical"]=assess(mat,"lexical")
        if semantic:
            try:
                from sentence_transformers import SentenceTransformer
                prior_texts=[*keys,*pub];prior_key=stable([B_VERSION,EMBED_MODEL,EMBED_REV,prior_texts])
                if previous is not None:
                    path=Path(previous)/"private_embedding_cache"/(prior_key+".npy")
                    prior=np.load(path,allow_pickle=False)
                    require(prior.ndim==2 and prior.shape[0]==len(prior_texts) and np.isfinite(prior).all() and np.allclose(np.linalg.norm(prior,axis=1),1,atol=.015),"prior_embedding_cache_invalid")
                    result["previous_semantic_cache_reused"]=True
                    result["historical_pair_review"]=build_historical_pairs(prior,keys,pub,old_groups,old_ledger,out)
                else:
                    prior=None
                model=SentenceTransformer(EMBED_MODEL,revision=EMBED_REV,device="cpu")
                epath=Path(out)/"private_embedding_cache";epath.mkdir(exist_ok=True)
                def encode(seq,label):
                    chunks=[]
                    for start in range(0,len(seq),128):
                        values=seq[start:start+128];key=stable([VERSION,EMBED_MODEL,EMBED_REV,label,values]);p=epath/(key+".npy")
                        if p.exists():a=np.load(p,allow_pickle=False)
                        else:
                            a=model.encode(values,batch_size=32,normalize_embeddings=True,show_progress_bar=False)
                            tmp=p.with_suffix(".tmp.npy");np.save(tmp,a);os.replace(tmp,p)
                        require(a.ndim==2 and len(a)==len(values) and np.isfinite(a).all() and np.allclose(np.linalg.norm(a,axis=1),1,atol=.015),"embedding_cache_invalid")
                        chunks.append(a)
                    return np.concatenate(chunks)
                if prior is None:prior=encode(prior_texts,"prior")
                matrix=np.concatenate([prior,encode(fresh,"new")])
                result["semantic"]=assess(matrix,"semantic")|{"model":EMBED_MODEL,"revision":EMBED_REV}
            except Exception as e:result["semantic"]={"status":"not_completed","error_type":type(e).__name__}
    else:result["lexical"]={"status":"completed","new_unique_prompts":0}
    # Masked lexical grouping for candidate peers, not automatic deletion.
    orig=[r for r in row_by.values() if r.get("origin")=="authored" and ledger[r["id"]]["status"]=="machine_validated"]
    g=[(r["id"],grams(primary(r))) for r in orig]
    peers=0
    for i,(rid,x) in enumerate(g):
        for other,y in g[:i]:
            if similarity(x,y)>=.72:union(rid,other);peers+=1
    components=defaultdict(list)
    for rid in parent:components[find(rid)].append(rid)
    result["related_components"]=sum(len(v)>1 for v in components.values());result["masked_candidate_peer_pairs"]=peers
    return result,[v for v in components.values() if len(v)>1]

def completion_mask_report(rows,tok):
    from refine import ids_from
    tokens=0;prefix_tokens=0;answer_tokens=0;truncation={str(n):0 for n in (512,1024,2048,4096)}
    for r in rows:
        messages=r["messages"]
        full=ids_from(tok.apply_chat_template(messages,tokenize=True,add_generation_prompt=False))
        prefix=ids_from(tok.apply_chat_template(messages[:-1],tokenize=True,add_generation_prompt=True))
        require(full[:len(prefix)]==prefix and len(full)>len(prefix),"completion_boundary_mismatch")
        mask=[-100]*len(prefix)+full[len(prefix):]
        require(len(mask)==len(full) and mask[len(prefix):]==full[len(prefix):],"mask_mismatch")
        tokens+=len(full);prefix_tokens+=len(prefix);answer_tokens+=len(full)-len(prefix)
        for n in truncation:
            if len(full)>int(n):truncation[n]+=1
    return {"status":"completed","rows":len(rows),"total_tokens":tokens,"masked_prefix_tokens":prefix_tokens,"final_assistant_loss_tokens":answer_tokens,"right_truncation_would_drop_assistant_tokens":truncation,"policy":"final assistant only; all prior turns masked, no truncation applied; template suffix included"}

def run(out,public,root=None,previous=None,semantic=False,tokenize=False,progress=print):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);started=time.time()
    require((root is None)==(previous is None),"root and prior owner work folder required together")
    originals,prior_batches,new_batches=original_batches(out)
    prior=[r for r in originals if not r["id"].startswith("S3-C-")];new=[r for r in originals if r["id"].startswith("S3-C-")]
    prior_report={};source_verified={};legacy={};owner_ledger={};source_errors={}
    if root is not None:
        prior_report,legacy,owner_ledger,source_verified,source_errors=load_owner(root,previous)
        require(prior_batches==prior_report["batch_receipts"],"prior authored batch checksums differ")
        for split,info in prior_report["candidate_splits"].items():
            path=Path(previous)/"review_candidates"/split
            require(file_hash(path)==info["sha256"] and len(read_lines(path))==info["rows"],"prior candidate split hash mismatch")
        require(all(r["id"] in owner_ledger for r in prior),"prior authored rows missing")
        # Source-hash checks failed -> individual rows held; no admission.
    else:owner_ledger=adjudicate(prior,public)
    old_rows=[*legacy.values(),*prior]
    ledger=adjudicate(originals,public)
    # Preserve all prior flags and quarantine, never re-admit on rerun.
    for r in prior:
        d=owner_ledger[r["id"]];curr=ledger[r["id"]]
        curr["flags"]=sorted(set(curr["flags"]+d["flags"]))
        if d["status"]!="machine_validated":curr["status"]=d["status"]
    progress(f"Screening {len(new)} new authored cases against {len(old_rows)} prior normalized rows.")
    sim,related=incremental_screen(old_rows,owner_ledger,new,ledger,public,previous,out,semantic,progress)
    # No semantic result -> provisional lexical-only candidates still separated from approved.
    splits=split_candidates(originals,ledger,related)
    candidates=[r for values in splits.values() for r in values]
    schema=HERE.parent/"stage3"/"candidate_schema.json"
    if not schema.is_file():schema=HERE/"candidate_schema.json"
    validator=Draft202012Validator(read_json(schema))
    seen={};split_files={}
    for split,values in splits.items():
        for r in values:
            validator.validate(r);validate(r)
            k=normalize(primary(r));require(k not in seen or seen[k]==split,"exact candidate overlap");seen[k]=split
        p=out/"provisional_candidates"/(split+".jsonl");jsonl(p,values);split_files[p.name]={"rows":len(values),"sha256":file_hash(p)}
        # Model-format exports remain unapproved and distinct from release files.
        jsonl(out/"provisional_sft"/(split+".jsonl"),({"id":r["id"],"messages":r["messages"]} for r in values))
    for split in ("train","validation","test"):jsonl(out/"training_approved"/(split+".jsonl"),[])
    # Preserve detailed decisions for every legacy candidate; Stage 3B exact
    # duplicates are not reopened. Stable row-hash + prior flags + source hash
    # checkpoint ensures interrupted reruns don't repeat item validation.
    public_set={normalize(x) for x in public}
    private_decisions={};legacy_candidates=[]
    if legacy:
        plan=[r for r in legacy.values() if owner_ledger[r["id"]]["status"] in {"review_required","quarantined"}]
        cache=out/"private_adjudication_checkpoints";cache.mkdir(exist_ok=True)
        pubhash=stable(sorted(public_set));codehash=file_hash(HERE/"admission.py")
        for start in range(0,len(plan),200):
            batch=plan[start:start+200]
            key=stable([VERSION,codehash,pubhash,[(r["id"],r["content_sha256"],owner_ledger[r["id"]],source_verified[r["source_id"]]) for r in batch]])
            p=cache/(key+".json")
            if p.exists():
                saved=read_json(p);require(saved["key"]==key and len(saved["decisions"])==len(batch),"adjudication checkpoint mismatch")
                checked=saved["decisions"]
                require([d["id"] for d in checked]==[r["id"] for r in batch],"adjudication checkpoint identity mismatch")
            else:
                checked=[check_legacy(r,owner_ledger[r["id"]],source_verified[r["source_id"]],public_set) for r in batch];dump(p,{"key":key,"decisions":checked})
            private_decisions.update((d["id"],d) for d in checked);legacy_candidates.extend(batch)
            if start%1000==0:progress(f"Legacy objective checks {min(start+200,len(plan))}/{len(plan)}")
        jsonl(out/"private_adjudication.jsonl",({"record":legacy[rid],"decision":d} for rid,d in private_decisions.items()))
        jsonl(out/"private_applied_repairs.jsonl", ({"row_id":rid,**d["applied_repair_copy"]} for rid,d in private_decisions.items() if d["applied_repair_copy"]))
        jsonl(out/"private_repair_proposals.jsonl",({"row_id":rid,"source_sha256":d["source_sha256"],"record_hash":d["row_sha256"],"proposal":d["repair_proposal"]} for rid,d in private_decisions.items() if d["repair_proposal"]))
    # Review package is private in owner run; original-only offline packet safe.
    packet_decisions={**private_decisions,**{r["id"]:{"disposition":ledger[r["id"]]["status"],"issues":sorted(set(ledger[r["id"]]["flags"]))} for r in originals}}
    packet_count,sample_count=review_packet(out/"private_review",[*legacy_candidates,*originals],packet_decisions)
    lengths={"status":"not_run"}
    if tokenize:
        try:
            from transformers import AutoTokenizer
            tok=AutoTokenizer.from_pretrained(QWEN_MODEL,revision=QWEN_REV,trust_remote_code=False)
            lengths=tokenize_rows(candidates,tok)
            lengths["completion_mask_contract"]=completion_mask_report(candidates,tok)
        except Exception as e:lengths={"status":"not_completed","error_type":type(e).__name__}
    reviews={"population":packet_count,"reviewed":0,"approved":0,"independence_verified":False}
    submission=out/"private_review_submission.csv"
    if submission.is_file():
        with submission.open(encoding="utf-8-sig",newline="") as f:reviews=import_review(read_lines(out/"private_review/private_review_mapping.jsonl"),list(csv.DictReader(f)))
        dump(out/"private_review_submission_report.json",reviews);reviews={k:v for k,v in reviews.items() if k!="results"}
    distributions={key:dict(sorted(Counter(r[key] for r in candidates).items())) for key in ("category","industry","region","language","difficulty","kind")}
    counts=Counter(d["disposition"] for d in private_decisions.values())
    # Reports only aggregate; private hashes per source, paths, prompts and row
    # IDs are retained on Drive. No actual training-approved split exists.
    report={"version":VERSION,"scope":"owner private adjudication" if root is not None else "offline authored candidates",
            "prior_report_reused":bool(prior_report),"prior_screening_reused":bool(prior_report),
            "prior_normalized_legacy":len(legacy),"source_integrity":{"verified":sum(x is True for x in source_verified.values()),"unavailable_or_changed":sum(x is False for x in source_verified.values()),"empty_no_row_to_verify":sum(x is None for x in source_verified.values()),"errors":dict(source_errors)},
            "legacy_objective_checked":len(private_decisions),"legacy_disposition_before":dict(Counter(d["prior_disposition"] for d in private_decisions.values())),"legacy_disposition_after":dict(counts),
            "legacy_numeric_checks":dict(Counter(d["numeric"] for d in private_decisions.values())),"legacy_tool_calls_validated":sum(d["structured_calls_validated"] for d in private_decisions.values()),
            "numeric_correction_proposals":sum(d["repair_proposal"] is not None for d in private_decisions.values()),"corrected_labels_applied":sum(d["applied_repair_copy"] is not None for d in private_decisions.values()),"quarantine_recovered":0,"legacy_approved":0,
            "new_authored":len(new),"prior_authored":len(prior),"new_batch_receipts":new_batches,"prior_batch_receipts":prior_batches,
            "new_machine_validated":sum(r["id"].startswith("S3-C-") for r in candidates),"machine_validated_candidates":len(candidates),
            "authored_dispositions":dict(Counter(ledger[r["id"]]["status"] for r in originals)),"candidate_distributions":distributions,
            "candidate_splits":split_files,"exact_candidate_cross_split_overlap":0,"similarity":sim,
            "tokenizer_lengths":lengths,"legacy_tokenizer_scope":"no eligible legacy training rows; no measurement asserted","numeric_candidates":sum(r["kind"]=="numeric" for r in candidates),"tool_candidates":sum(r["kind"]=="tool" for r in candidates),"conversation_candidates":sum(r["kind"]=="conversation" for r in candidates),
            "review_package":{"full":packet_count,"stratified_sample":sample_count,"sample_not_population_approval":True},"review_submissions":reviews,
            "category_candidate_gap":{k:max(0,v-distributions["category"].get(k,0)) for k,v in TARGET.items()},"target_total":sum(TARGET.values()),"training_approved":0,"training_approved_gap":sum(TARGET.values()),
            "protected_holdout":"not_accessed","independent_review":"pending","release_gate":"NO TRAINING: all candidates remain provisional; individual review, rights, protected acceptance and volume unresolved.","elapsed_seconds":round(time.time()-started,2)}
    dump(out/"stage3c_report.json",report)
    dump(out/"candidate_quality_manifest.json",{"version":VERSION,"files":split_files,"training_approved":0,"scope":"provisional candidate exports only","review_packet_full":packet_count})
    archive=out/"BizPilot_Stage3C_Results.zip";tmp=archive.with_suffix(".tmp")
    with ZipFile(tmp,"w",ZIP_DEFLATED) as z:
        for name in ("stage3c_report.json","candidate_quality_manifest.json"):z.write(out/name,name)
    os.replace(tmp,archive)
    progress(f"Stage 3C: {len(private_decisions)} legacy checks, {len(candidates)} original technical candidates, zero training-approved.")
    return report

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--public",required=True);p.add_argument("--out",required=True);p.add_argument("--root");p.add_argument("--previous");p.add_argument("--semantic",action="store_true");p.add_argument("--tokenize",action="store_true")
    a=p.parse_args();public=public_questions(Path(a.public))+additional_public_questions(Path(a.public).parents[1])
    run(a.out,public,a.root,a.previous,a.semantic,a.tokenize)
