"""Portable Stage 3 quality gate (no network, no model, no training).
Candidate status never implies independent review or V4 approval.
"""
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import argparse, json, math, re, unicodedata, os

VERSION="stage3-candidates-v1"
SEED="bizpilot-stage3-20261231"
TARGET={"strategy":3000,"financial":3000,"market_sizing":2000,"business_models":1500,"gtm":1500,
        "reasoning":2000,"tool_calling":2000,"conversation":1500,"rag":1500,"language":1000,"adversarial":1000}
KINDS={"numeric","tool","advisory","conversation","abstention","clarification"}
TOOL_FIELDS={"financial_metrics":{"units","price","variable_cost","fixed_cost","cash"},
             "market_size":{"buyers","annual_spend","serviceable_pct","capture_pct"}}
LIMIT=20000
def digest(data): return sha256(data).hexdigest()
def normalize(s): return " ".join(re.findall(r"\w+",unicodedata.normalize("NFKC",s).casefold()))
def prompt(r): return next(m["content"] for m in r["messages"] if m["role"]=="user")
def context_prompt(r): return "\n".join(m["content"] for m in r["messages"] if m["role"]=="user")
def normalized_template(s):
    return re.sub(r"\d+", "#", normalize(s))
def grams(s):
    t=normalized_template(s).split()
    return set(zip(t,t[1:],t[2:])) or {(w,) for w in t}
def similarity(a,b):
    return len(a&b)/len(a|b) if a or b else 1.
def require(condition, reason):
    if not condition: raise ValueError(reason)
def decimal_string(x):
    # Independent exact rational rounding, half away from zero.
    n=abs(x)*100
    rounded=n.numerator//n.denominator+(2*(n.numerator%n.denominator)>=n.denominator)
    sign="-" if x<0 else ""
    return f"{sign}{rounded//100}.{rounded%100:02d}"
def reference(metric, inp):
    x={k:Fraction(str(v)) for k,v in inp.items()}
    require(all(v>=0 for v in x.values()),"negative numeric operand")
    for k,v in x.items():
        if k.endswith("_pct"): require(v<=100,"percentage bounds")
    f={
     "revenue":lambda:x["units"]*x["price"],
     "profit":lambda:x["units"]*(x["price"]-x["variable_cost"])-x["fixed_cost"],
     "contribution":lambda:x["price"]-x["variable_cost"],
     "runway":lambda:x["cash"]/x["burn"],
     "gross_margin":lambda:(x["revenue"]-x["cogs"])*100/x["revenue"],
     "net_margin":lambda:x["net_profit"]*100/x["revenue"],
     "cac":lambda:x["acquisition_spend"]/x["new_customers"],
     "ltv":lambda:x["arpu"]*x["gross_margin_pct"]/x["churn_pct"],
     "roas":lambda:x["attributed_revenue"]/x["ad_spend"],
     "roi":lambda:x["net_benefit"]*100/x["investment"],
     "mrr":lambda:x["count_a"]*x["price_a"]+x["count_b"]*x["price_b"],
     "arr":lambda:x["mrr"]*12,
     "churn":lambda:x["lost_customers"]*100/x["starting_customers"],
     "retention":lambda:x["retained_customers"]*100/x["starting_customers"],
     "discount":lambda:x["list_price"]*(100-x["discount_pct"])/100,
     "working_capital":lambda:x["inventory"]+x["receivables"]-x["payables"],
     "inventory_turns":lambda:x["annual_cogs"]/x["average_inventory"],
     "closing_cash":lambda:x["opening_cash"]+x["receipts"]-x["payments"],
     "opex":lambda:x["lease"]+x["salary"]+x["maintenance"],
     "tam":lambda:x["buyers"]*x["annual_spend"],
     "sam":lambda:x["buyers"]*x["annual_spend"]*x["serviceable_pct"]/100,
     "som":lambda:x["buyers"]*x["annual_spend"]*x["serviceable_pct"]*x["capture_pct"]/10000,
     "revenue_delta":lambda:x["new_units"]*x["new_price"]-x["old_units"]*x["old_price"],
    }
    if metric in ("break_even_units","break_even_contribution"):
        margin=x["contribution"] if metric=="break_even_contribution" else x["price"]-x["variable_cost"]
        return 0 if x["fixed_cost"]==0 else math.ceil(x["fixed_cost"]/margin) if margin>0 else None
    return decimal_string(f[metric]())
def validate_tool(name,args):
    require(name in TOOL_FIELDS and set(args)==TOOL_FIELDS[name],"tool/argument mismatch")
    for k,v in args.items():
        require(not isinstance(v,bool),"boolean argument")
        d=Fraction(str(v))
        if k in {"units","buyers"}:
            require(type(v) is int and 0<=v<=10**9,"count bounds")
        else:
            require(0<=d<=(100 if k.endswith("_pct") else 10**12) and (d*100).denominator==1,"decimal bounds")
def validate(r):
    required={"id","family","source_group","category","industry","region","language","difficulty","kind","provenance","messages"}
    require(required<=r.keys(),"missing metadata")
    require(all(isinstance(r[k],str) and r[k].strip() for k in required-{"provenance","messages"}),"invalid metadata")
    require(r["category"] in TARGET and r["kind"] in KINDS and r["language"] in {"en","hinglish","hi"},"category/language/kind")
    require(r["difficulty"] in {"beginner","intermediate","advanced","expert"},"difficulty")
    require(r["provenance"]=={"origin":"original_synthetic","license":"project_owned_original_candidate",
               "evidence":"user_supplied_hypothetical_only","review":"independent_pending"},"unknown provenance/review")
    m=r["messages"]
    require(isinstance(m,list) and 3<=len(m)<=21 and len(m)%2==1,"message cardinality")
    require(all(set(v)=={"role","content"} and isinstance(v["content"],str) and v["content"].strip() for v in m),"invalid messages")
    require(m[0]["role"]=="system" and all(v["role"]==("user" if i%2 else "assistant") for i,v in enumerate(m[1:],1)),"message order")
    require(sum(len(v["content"]) for v in m)<=12000,"oversized example")
    if r["kind"] in ("numeric","tool"):
        require(len(m)==5 and "confirm" in m[-2]["content"].casefold(),"missing explicit confirmation")
        confirmation=json.loads(m[-3]["content"]); answer=json.loads(m[-1]["content"]); spec=r["spec"]
        require(confirmation["status"]=="confirm","confirmation protocol")
        if r["kind"]=="numeric":
            require(confirmation["inputs"]==spec["inputs"] and confirmation["metric"]==spec["metric"],"confirmation differs")
            require(answer["status"]=="calculated" and answer["metric"]==spec["metric"] and answer["unit"]==spec["unit"],"numeric answer contract")
            require(answer["value"]==spec["expected"]==reference(spec["metric"],spec["inputs"]),"independent rational reference mismatch")
        else:
            require(answer=={"status":"tool_request","tool":spec["tool"],"arguments":spec["arguments"]},"tool payload differs")
            require(confirmation["tool"]==spec["tool"] and confirmation["arguments"]==spec["arguments"],"tool confirmation differs")
            validate_tool(spec["tool"],spec["arguments"])
    # Never elevate subjective or unverified factual labels from structural checks.
    return True
def split_key(group):
    value=int(digest((SEED+":"+group).encode())[:12],16)%100
    return "train" if value<80 else "validation" if value<90 else "test"
def atomic(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+".tmp")
    tmp.write_bytes(data);os.replace(tmp,path)
def dump(path,value): atomic(path,(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode())
def jsonl(path,rows): atomic(path, "".join(json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n" for r in rows).encode())
def build_candidates(rows, public, out):
    """Conservative lexical blocking. Entire related group goes to quarantine.
    A new source group cannot be added to previously frozen splits unnoticed."""
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    pub=[(digest(normalize(p).encode()),grams(p)) for p in public]
    accepted=[]; quarantine=[]; seen_ids=set(); fingerprints={}; seen_grams=[]
    # Link both source and scenario families using a simple union-find.
    parent={}
    def find(k):
        parent.setdefault(k,k)
        if parent[k]!=k:parent[k]=find(parent[k])
        return parent[k]
    def union(a,b):
        a,b=find(a),find(b)
        if a!=b:parent[max(a,b)]=min(a,b)
    for r in rows:
        if isinstance(r,dict) and isinstance(r.get("family"),str) and isinstance(r.get("source_group"),str):
            union("f:"+r["family"],"s:"+r["source_group"])
    for r in rows:
        try:
            validate(r)
            require(r["id"] not in seen_ids,"duplicate id");seen_ids.add(r["id"])
            h=digest(normalize(prompt(r)).encode());g=grams(prompt(r))
            require(h not in fingerprints,"duplicate normalized primary prompt")
            require(not any(h==ph or similarity(g,pg)>=.65 for ph,pg in pub),"public benchmark exact/lexical overlap")
            flags=[old for old,oldg in seen_grams if similarity(g,oldg)>=.72]
            require(not flags,"near-duplicate candidate template")
            fingerprints[h]=r["id"];seen_grams.append((r["id"],g))
            accepted.append(dict(r,split=split_key(find("f:"+r["family"])),prompt_sha256=h,
                                 quality_status="machine_validated_candidate_independent_review_pending"))
        except (ValueError,TypeError,KeyError,ZeroDivisionError,ArithmeticError,AttributeError) as e:
            quarantine.append({"id":r.get("id","unknown") if isinstance(r,dict) else "unknown","reason":str(e)})
    split_counts=Counter(r["split"] for r in accepted)
    exact=len({r["prompt_sha256"] for r in accepted})==len(accepted)
    ids={}
    for r in accepted:
        for k in ("family","source_group"):
            key=(k,r[k]);require(key not in ids or ids[key]==r["split"],"split family leakage");ids[key]=r["split"]
    files={}
    for split in ("train","validation","test"):
        p=out/(split+"_candidates.jsonl");jsonl(p,[r for r in accepted if r["split"]==split]);files[p.name]={"sha256":digest(p.read_bytes()),"rows":split_counts[split]}
    dump(out/"quarantine.json",quarantine)
    count=lambda k:dict(sorted(Counter(r[k] for r in accepted).items()))
    # Token estimates, not tokenizer measurement (owner notebook can report actual).
    lengths=sorted(sum(len(v["content"].split()) for v in r["messages"]) for r in accepted)
    manifest={"version":VERSION,"seed":SEED,"created_candidates":len(rows),"machine_validated":len(accepted),
              "training_approved":0,"independent_review":"pending","split_counts":dict(split_counts),"categories":count("category"),
              "target":TARGET,"target_total":sum(TARGET.values()),"industries":count("industry"),"languages":count("language"),
              "regions":count("region"),"difficulty":count("difficulty"),"kinds":count("kind"),
              "word_count_proxy":{"min":min(lengths,default=0),"max":max(lengths,default=0),"median":lengths[len(lengths)//2] if lengths else 0},
              "public_questions_screened":len(public),"exact_cross_split_overlap":0 if exact else None,
              "lexical_thresholds":{"public_trigram_jaccard":.65,"candidate_trigram_jaccard":.72},
              "semantic_screen":"not run by offline lexical gate; owner notebook optional embeddings",
              "quarantined":len(quarantine),"files":files,"approval":"NO TRAINING; technical candidates, review and protected holdout acceptance pending"}
    dump(out/"manifest.json",manifest)
    return manifest
def public_questions(directory):
    # Only immutable public files listed in manifest, never locked_final.
    directory=Path(directory);m=json.loads((directory/"manifest.json").read_text());out=[]
    for name,meta in sorted(m["files"].items()):
        if not re.fullmatch(r"(development|validation)_[a-z_]+\.jsonl",name):continue
        raw=(directory/name).read_bytes();require(digest(raw)==meta["sha256"],"public benchmark digest mismatch")
        out.extend(json.loads(l)["question"] for l in raw.splitlines())
    require(len(out)==800,"public benchmark scope mismatch")
    return out

def additional_public_questions(evaluation):
    # Explicit, known public regression fixtures only. Never scan arbitrary paths.
    root=Path(evaluation); questions=[]
    for name in ("f02_cases.json","f10_cases.json","f10_challenge.json"):
        path=root/name
        if not path.is_file(): continue
        raw=path.read_bytes()
        if path.with_suffix(".sha256").is_file():
            require(digest(raw)==path.with_suffix(".sha256").read_text().split()[0],"public regression checksum mismatch")
        data=json.loads(raw)
        if name=="f02_cases.json":
            questions.extend(q for k,v in data.items() for q in (v if k!="multi" else [x[0] for x in v]))
        else:
            for c in data["cases"]:
                if isinstance(c.get("question"),str) and c["question"].strip():questions.append(c["question"])
                for turn in c.get("turns",[]):
                    if isinstance(turn,dict) and isinstance(turn.get("query"),str) and turn["query"].strip():questions.append(turn["query"])
    return questions
if __name__=="__main__":
    from seed import build
    p=argparse.ArgumentParser();p.add_argument("--public",required=True);p.add_argument("--out",required=True)
    a=p.parse_args();print(json.dumps(build_candidates(build(),public_questions(a.public)+additional_public_questions(Path(a.public).parents[1]),a.out),indent=2))
