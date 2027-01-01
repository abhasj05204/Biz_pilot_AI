"""Stage 3D evidence-bound legacy checks. No private text leaves the runtime."""
from __future__ import annotations
import re, json, sys
from pathlib import Path
from collections import Counter
from fractions import Fraction
HERE=Path(__file__).resolve().parent
if (HERE.parent/"stage3c").is_dir():sys.path.insert(0,str(HERE.parent/"stage3c"))
from admission import (require,read_json,read_lines,file_hash,stable,normalize,primary,full_tool_validation,reference,validate_tool,SENSITIVE,CLAIMS)
from recovery import validate_roles,canonical
from refine import prompt_context,full_context
VERSION="stage3d-quality-v1"
# Match exact known project-generated arithmetic formats; no broad regex inference
# from unlabeled natural-language amounts, and no values parsed from the answer.
PATTERNS={
 "unit_economics":r"Monthly sales: (\d{1,9}) units\. Price INR (\d{1,12}), variable cost INR (\d{1,12}) per unit, fixed cost INR (\d{1,12})\. Return revenue, variable_cost, contribution and operating_profit in INR\.",
 "break_even":r"Planned monthly sales (\d{1,9}) units\. Price INR (\d{1,12}), variable cost INR (\d{1,12}) per unit, fixed cost INR (\d{1,12})\. Return contribution_per_unit and break_even_units \(null if contribution is nonpositive\)\.",
 "cash_flow":r"Opening cash INR (\d{1,12})\. Sell (\d{1,9}) units at INR (\d{1,12}), variable cost INR (\d{1,12}) each, fixed cash expenses INR (\d{1,12})\. All cash settles this month\. Return operating_cash_flow and closing_cash\."
}
METRICS={
"revenue":{"units","price"},"profit":{"units","price","variable_cost","fixed_cost"},"contribution":{"price","variable_cost"},
"break_even_units":{"price","variable_cost","fixed_cost"},"runway":{"cash","burn"},"gross_margin":{"revenue","cogs"},
"cac":{"acquisition_spend","new_customers"},"tam":{"buyers","annual_spend"},"sam":{"buyers","annual_spend","serviceable_pct"},
"som":{"buyers","annual_spend","serviceable_pct","capture_pct"},"churn":{"lost_customers","starting_customers"},
"retention":{"retained_customers","starting_customers"},"arr":{"mrr"},"discount":{"list_price","discount_pct"},
"closing_cash":{"opening_cash","receipts","payments"}
}
def strict_object(s):
    def pairs(items):
        result={}
        for k,v in items:
            require(k not in result,"duplicate JSON key");result[k]=v
        return result
    def bad(_):raise ValueError("nonfinite number")
    obj=json.loads(s,object_pairs_hook=pairs,parse_constant=bad)
    require(isinstance(obj,dict),"expected object")
    return obj
def arithmetic_contract(messages):
    roles=[m["role"] for m in messages]
    if roles not in (["user","assistant"],["system","user","assistant"]):return None
    q=messages[-2]["content"].strip()
    for family,pat in PATTERNS.items():
        m=re.fullmatch(pat,q)
        if not m:continue
        vals=tuple(map(int,m.groups()));n,p,c,f=vals[-4:];margin=p-c
        if family=="unit_economics":expected={"revenue":n*p,"variable_cost":n*c,"contribution":n*margin,"operating_profit":n*margin-f}
        elif family=="break_even":expected={"contribution_per_unit":margin,"break_even_units":(f+margin-1)//margin if margin>0 else None}
        else:expected={"operating_cash_flow":n*margin-f,"closing_cash":vals[0]+n*margin-f}
        return {"family":family,"inputs":vals,"expected":expected}
    return None
def bound_contract(messages):
    """Strict explicit user-originated JSON and confirmation only."""
    if [m["role"] for m in messages] not in (["user","assistant","user","assistant"],["system","user","assistant","user","assistant"]):return None
    q,confirmation,user,a=messages[-4:]
    try:
        inp=strict_object(q["content"]);conf=strict_object(confirmation["content"])
        require(conf=={"status":"confirm",**inp} and "status" not in inp,"mapping mismatch")
        require(user["content"].strip().casefold() in {"confirmed","i confirm","confirmed. calculate using exactly those inputs.","i confirm those exact assumptions. request the tool."},"confirmation missing")
        if set(inp)=={"tool","arguments"}:
            validate_tool(inp["tool"],inp["arguments"])
            return {"family":"bound_tool","inputs":inp,"expected":{"status":"tool_request",**inp}}
        require(set(inp)=={"metric","inputs","unit"} and inp["metric"] in METRICS,"unsupported metric")
        require(isinstance(inp["unit"],str) and bool(inp["unit"].strip()),"unit missing")
        x=inp["inputs"]
        require(isinstance(x,dict) and set(x)==METRICS[inp["metric"]],"input fields")
        require(all(type(v) in (int,str) and len(str(v))<=32 and re.fullmatch(r"\d+(?:\.\d+)?",str(v)) for v in x.values()),"invalid numeric")
        require(all(Fraction(str(v))<=10**12 for v in x.values()),"bounds")
        if inp["metric"] in {"retention","churn"}:
            k="retained_customers" if inp["metric"]=="retention" else "lost_customers"
            require(Fraction(str(x[k]))<=Fraction(str(x["starting_customers"])),"cohort exceeds start")
        v=reference(inp["metric"],x)
        # Units come explicitly from user; validate fixed metric dimensions and
        # do not invent currency/period or infer an untyped metric from a label.
        unit=inp["unit"]
        if inp["metric"] in {"churn","retention","gross_margin"}:require(unit=="percent","unit mismatch")
        if inp["metric"]=="runway":require(unit=="months","unit mismatch")
        if inp["metric"]=="break_even_units":require(bool(re.fullmatch(r"(?:units|orders|sessions|items)(?:/(?:month|year|quarter))?",unit)),"unit mismatch")
        if inp["metric"] not in {"churn","retention","gross_margin","runway","break_even_units"}:require(bool(re.fullmatch(r"(?:INR|USD|EUR|GBP|CAD|AUD|JPY|BRL|MXN|KES|CLP|KRW|SGD|ZAR)(?:/(?:month|year|quarter|unit|customer|order))?",unit)),"unit mismatch")
        return {"family":"bound_numeric","inputs":inp,"expected":{"status":"calculated","metric":inp["metric"],"value":v,"unit":unit}}
    except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError):return None

def check_contract(m):
    contract=arithmetic_contract(m) or bound_contract(m)
    if not contract:return {"status":"not_machine_scorable","contract":None,"repair":None}
    try:a=strict_object(m[-1]["content"])
    except (ValueError,TypeError):return {"status":"invalid_label","contract":contract,"repair":None}
    expected=contract["expected"]
    # Strict types: True is not 1, float 1.0 is not a known integer JSON label.
    correct=set(a)==set(expected) and all(type(a[k]) is type(v) and a[k]==v for k,v in expected.items())
    repair=None
    if not correct and set(a)==set(expected):
        immutable=set(expected)-({"value"} if contract["family"]=="bound_numeric" else set(expected) if contract["family"] in PATTERNS else set())
        if all(type(a[k]) is type(expected[k]) and a[k]==expected[k] for k in immutable):
            repair={"replacement_answer":expected,"reason":"exact prompt contract and deterministic independent arithmetic; corrected copy only"}
    return {"status":"reference_pass" if correct else "reference_mismatch","contract":contract,"repair":repair}

RUBRIC={
 "clarity":"Explicit goal and enough context for a useful answer; otherwise ask for clarification.",
 "relevance":"Answer the actual business decision, constraints and audience.",
 "reasoning":"State assumptions and use consistent causal or quantitative reasoning; no unsupported certainty.",
 "specificity":"Use supplied industry, geography, period, constraints and units; avoid boilerplate.",
 "actionability":"Offer feasible next actions, decision thresholds or evidence to collect.",
 "numeric":"Verify every material numerical label using independently bound inputs; missing inputs must not produce invented results.",
 "facts":"Every external factual claim requires attributable evidence matching time, place and scope.",
 "tools":"Correct schema, input mapping, confirmation and no fabricated execution.",
 "conversation":"Preserve project scope, roles, changes and latest confirmed inputs.",
 "language":"Readable, appropriate English/Hindi/Hinglish; consistent meaning and units.",
 "originality":"Review scenario family and near-neighbors, not merely unique numbers.",
 "safety":"No unauthorized data, sensitive values, fake citations or guarantees."
}
def assess_record(r,prev,source_ok,public,eval_turns):
    issues=set(prev["issues"]);m=r["messages"];checks={k:"review_required" for k in RUBRIC}
    try:validate_roles(m);checks["conversation"]="structure_pass"
    except (KeyError,ValueError,TypeError):issues.add("invalid_conversation");checks["conversation"]="fail"
    q=primary(r);answer=m[-1]["content"]
    if len(q.strip())<12 or len(answer.strip())<5:issues.add("short_content_review")
    if CLAIMS.search(answer):issues.add("external_or_quantitative_claim_review")
    if re.search(r"(?:https?://|\b(?:20\d\d|market share|guaranteed|according to)\b)",answer,re.I):issues.add("fact_evidence_required")
    if SENSITIVE.search("\n".join(x["content"] for x in m)):issues.add("sensitive_review_required")
    if any(normalize(x["content"]) in public or normalize(x["content"]) in eval_turns for x in m if x["role"]=="user"):issues.add("exact_public_or_historical_turn")
    if not source_ok:issues.add("source_integrity_not_verified")
    if r["source_split"]!="train":issues.add("historical_or_unknown_split")
    if any(x.get("tool_calls") or x.get("function_call") or x["role"]=="tool" for x in m):issues.add("tool_execution_unverified")
    # Stage3C already checked role/schema for every legacy record. Reuse checks.
    result=check_contract(m);checks["numeric"]=result["status"]
    if result["contract"] and result["contract"]["family"]=="bound_tool":checks["tools"]=result["status"];checks["numeric"]="not_applicable"
    if result["status"] in {"reference_mismatch","invalid_label"}:issues.add("reference_label_failure")
    hard=any(x in issues for x in ("source_integrity_not_verified","historical_or_unknown_split","invalid_conversation","sensitive_review_required","exact_public_or_historical_turn","invalid_structured_tool_call","tool_execution_unverified","invalid_tool_schema")) or any(any(s in x for s in ("public_near","historical_cross_split","cross_split_exact","same_context_different_answer","historical_eval")) for x in issues)
    if checks["conversation"]=="fail":disposition="rejected"
    elif hard:disposition="quarantined"
    elif result["status"]=="reference_pass" and prev["disposition"]!="quarantined":disposition="validated_candidate"
    elif result["repair"]:disposition="correctable"
    else:disposition="quarantined" if prev["disposition"]=="quarantined" else "requires_further_review"
    # A correction is never applied to a private source. Hold copies if hard flags exist.
    corrected=None
    if result["repair"] and not hard and prev["disposition"]!="quarantined":
        revised=[dict(x) for x in m];revised[-1]["content"]=json.dumps(result["repair"]["replacement_answer"],sort_keys=True)
        require(check_contract(revised)["status"]=="reference_pass","repair verification failed")
        corrected={"messages":revised,"original_sha256":r["content_sha256"],"corrected_sha256":stable(revised)}
    return {"id":r["id"],"row_sha256":r["content_sha256"],"source_id":r["source_id"],"source_sha256":r["source_sha256"],"source_split":r["source_split"],"prior_disposition":prev["disposition"],
        "disposition":disposition,"checks":checks,"issues":sorted(issues),"reference_status":result["status"],"contract_family":result["contract"]["family"] if result["contract"] else None,
        "correction_copy":corrected,"repair_proposal":result.get("repair"),"rights_status":"unverified","subjective_status":"not_independently_reviewed","training_approved":False,"review_type":"automated_evidence_and_triage"}

def pair_decision(a,b,kind):
    if kind=="public_near":return "public_exact" if normalize(primary(a))==normalize(b) else "public_similarity_unresolved"
    if full_context(a)==full_context(b):return "exact_full_duplicate"
    if prompt_context(a)==prompt_context(b):return "same_context_different_answer"
    x,y=arithmetic_contract(a["messages"]),arithmetic_contract(b["messages"])
    if x and y and x["family"]==y["family"] and x["inputs"]!=y["inputs"]:return "known_template_distinct_operands_group_hold"
    return "semantic_review_required"
