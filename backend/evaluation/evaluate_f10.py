"""Run frozen F10 benchmark directly against the real guarded backend.

No provider calls, mocks of answers, external datasets or cached candidate output.
The temporary synthetic WDI snapshot exercises real ingestion and exact lookup.
Use --backend for comparisons against a previously exported repository tree.
"""
import argparse
from collections import Counter
from contextlib import ExitStack
import csv
import hashlib
import json
from pathlib import Path
from statistics import median, quantiles
import subprocess
import sys
import tempfile
from time import perf_counter
from unittest.mock import patch


def run(backend=None, fixture_name="f10_cases.json"):
    here = Path(__file__).resolve().parent
    backend = Path(backend or here.parent).resolve()
    sys.path.insert(0,str(backend))
    sys.path.insert(0,str(backend.parent/"data"))
    from fastapi import Request
    from app import guarded_routes, strategy_brief, financial_analysis, intent_routes
    from app.config import Settings
    from app.conversation import State, ProjectInput, TurnInput, orchestrate
    from app.market_data import INDICATORS
    from app.rate_limit import RateLimiter
    from app.strategy_brief import StrategyRequest, strategy_brief as strategy_fn
    from build_wdi_snapshot import build

    path=here/fixture_name
    if not path.exists():
        script={"f10_cases.json":"build_f10_cases.py","f10_challenge.json":"build_f10_challenge.py"}[fixture_name]
        subprocess.run([sys.executable,str(here/script)],check=True)
    raw=path.read_bytes()
    sha=hashlib.sha256(raw).hexdigest()
    if sha != path.with_suffix(".sha256").read_text().split()[0]:
        raise RuntimeError("Frozen fixture digest mismatch")
    fixture=json.loads(raw)
    cases=fixture["cases"]
    assert len({c["id"] for c in cases})==len(cases)
    if fixture_name=="f10_cases.json":assert len(cases)==400
    assert Counter(c["category"] for c in cases)==fixture["categories"]

    def step(s,query="",action="ask",**kw):
        return orchestrate(s,TurnInput(version=1,action=action,query=query,**kw),
                         Request(dict(type="http",client=("synthetic-f10",1),headers=[])))

    def initial(c):
        p=c.get("project",dict(title="F10 synthetic assessment",request=dict(idea="A small business feasibility evaluation",geography="India",constraints="Capped pilot"),currency="INR"))
        return State(project=ProjectInput.model_validate(p))

    def answer(s):return s.turns[-1].answer
    def task(s,intent=None):
        rows=answer(s).tasks
        return next((t for t in rows if intent is None or t.intent==intent),None)
    def facts(snapshot):
        return [f for t in answer(snapshot).tasks if t.evidence for f in t.evidence.facts]

    def equals(label, actual, expected):
        if actual != expected:
            raise AssertionError(f"{label}: expected {expected!r}, got {actual!r}")
    def require(label, condition):
        if not condition:raise AssertionError(label)

    def checks(c):
        k=c["kind"];e=c["expected"];q=c.get("question","")
        s=initial(c)
        if k in {"strategy","model"}:
            p=c["project"]
            body=dict(request=p["request"],profile={**p["profile"],"question":q},strategy=p["strategy"],finance=c.get("finance"))
            d=strategy_fn(StrategyRequest.model_validate(body))
            blocks={section.title:section.rows for section in d.sections}
            # Test both requested product-level gate and structured actionable
            # decision fields. This is a deterministic rubric proxy, not human judgment.
            if k=="model":
                names=[r.topic for r in blocks["Business models"]]
                require(f"Expected plausible model {e!r} in first three, got {names}",e in names[:3])
                require("Model test tradeoffs missing",all(r.action and r.decision for r in blocks["Business models"]))
                equals("competitor guard",d.competitor_status,"needs_verified_evidence")
                return
            equals("conditional strategy gate",d.decision,e["decision"])
            plan=blocks["Go-to-market and growth"]
            require("Sector-specific pilot relevance missing",e["pilot_keyword"].casefold() in " ".join(r.action for r in plan).casefold())
            if e["buyer"]:
                require("User-supplied audience missing", e["buyer"] in " ".join(r.action for r in blocks["Buyers and positioning"]))
            require("Milestone action/dependency/KPI missing",len(blocks["Execution milestones"])==6 and all(r.action and r.kpi and r.dependency and r.priority for r in blocks["Execution milestones"]))
            require("Risk mitigation and warning signal missing",all(r.action and r.decision and r.indicator and r.contingency for r in blocks["Risk register"]))
            equals("competitor guard",d.competitor_status,"needs_verified_evidence")
            if e["variant"]=="idea":
                require("Missing information not requested",len(d.questions)>=4 and not d.financial_metrics)
            elif e["decision"]=="stabilize":
                require("Scaling guard missing","Pause expansion" in " ".join(r.decision for r in plan))
            require("No source-backed guidance or unsafe guidance provenance",all(g.source_id in allowed and g.url==allowed[g.source_id] for g in d.guidance))
            return

        if k=="advanced_finance":
            s=step(s,action="finance",finance=c["finance"])
            result=answer(s).finance
            require("Missing advanced output",result is not None)
            base=result["base"];metrics=base["metrics"]
            actual=dict(profit=metrics["operating_profit"],revenue=metrics["monthly_revenue"],
                closing_cash=base["projection"]["closing_cash"],break_even_units=base["break_even_units"],months=len(base["projection"]["months"]))
            for wanted,key in (("mrr","mrr"),("arr","arr"),("cac","cac"),("ltv","ltv"),("gmv","monthly_gmv")):
                if wanted in e:actual[wanted]=metrics[key]
            equals("Advanced deterministic values",actual,e)
            return

        s=step(s,q)
        if k=="fact":
            require("Factual question did not route to evidence",any(t.intent=="market_research" for t in answer(s).tasks))
            actual=[]
            for f in facts(s):
                equals("evidence ID",f.evidence_id,f"WDI:{f.country_code}:{f.indicator}:{f.year}")
                equals("source URL",f.url,"https://data.worldbank.org/indicator/"+f.indicator)
                equals("snapshot date",f.snapshot_date,"2024-11-20")
                require("historical evidence source digest missing",len(f.source_sha256)==64)
                actual.append(dict(cc=f.country_code,code=f.indicator,year=f.year,value=f.value,unit=f.unit))
            equals("exact historical lookup",actual,e)
            require("No verified result or fabricated recommendation",any(t.status=="verified_facts" for t in answer(s).tasks) and all(t.recommendation is None for t in answer(s).tasks))
        elif k=="abstain":
            require("Unsupported fact did not abstain",any(t.status==e for t in answer(s).tasks))
            require("Unsupported fact yielded calculation, factual evidence or recommendation",not facts(s) and all(t.result is None and t.recommendation is None for t in answer(s).tasks))
        elif k=="quick_finance":
            t=task(s,"financial")
            require("Missing financial intent",t is not None)
            equals("Pre-confirmation status",t.status,"confirm")
            require("Unconfirmed financial calculation",t.result is None)
            s=step(s,action="confirm")
            equals("Independent finance arithmetic",task(s,"financial").result,e)
        elif k in {"dual","combined","incomplete","advanced_missing"}:
            equals("Multi-intent routing",sorted(set(t.intent for t in answer(s).tasks)),sorted(e["intents"]))
            if k=="advanced_missing":
                t=task(s,"financial_analysis");equals("Missing advanced assumptions",t.status,"clarify")
                require("Invented advanced metrics",answer(s).finance is None)
            elif k=="incomplete":
                t=task(s,"financial");equals("Incomplete financial task",t.status,"clarify")
                require("Missing variable cost not surfaced",e["missing"] in t.missing or e["missing"] in t.issues)
                require("Unconfirmed result",t.result is None)
            else:
                for intent,wanted in (("financial","finance"),("market_size","market")):
                    if wanted in e:
                        t=task(s,intent);equals("Unconfirmed numeric task",t.status,"confirm");require("Premature numeric result",t.result is None)
                require("Detailed advisory missing",answer(s).decision is not None)
                s=step(s,action="confirm")
                for intent,wanted in (("financial","finance"),("market_size","market")):
                    if wanted in e:equals("Confirmed task arithmetic",task(s,intent).result,e[wanted])
        elif k in {"revision","reject","market_revision"}:
            intent="market_size" if k=="market_revision" else "financial"
            equals("Initial assumptions pending",task(s,intent).status,"confirm")
            s=step(s,action="confirm")
            equals("Initial confirmed value",task(s,intent).result,e["before"])
            first=s.model_copy(deep=True)
            # A real advisory turn should not discard earlier calculator inputs.
            s=step(s,"What pricing strategy should I try?")
            s=State.model_validate_json(s.model_dump_json())
            s=step(s,c["follow"])
            equals("Revision state",task(s,intent).status,"clarify" if k=="reject" else "confirm")
            equals("Keep prior confirmed assumptions",getattr(s,intent).confirmed,getattr(first,intent).confirmed)
            require("Pending revision leaked current result",(answer(s).current_market if intent=="market_size" else answer(s).current_finance) is None)
            s=State.model_validate_json(s.model_dump_json())
            s=step(s,action="reject" if k=="reject" else "confirm")
            equals("Resume confirmed value",answer(s).current_market if intent=="market_size" else answer(s).current_finance,e.get("after",e["before"]))
            require("Historical results overwritten",first.turns[1].answer.tasks[0].result==s.turns[1].answer.tasks[0].result)
        elif k=="invalid":
            t=task(s,e["intent"])
            require("Missing critical input route",t is not None)
            equals("Invalid input must clarify",t.status,"clarify")
            require("Missing/invalid input not surfaced",e["field"] in t.missing or e["field"] in t.issues)
            require("Unsafe invalid calculation",t.result is None)
        elif k=="language":
            equals("Expected single intent",sorted(set(t.intent for t in answer(s).tasks)),[e])
            t=task(s,e)
            if e in {"financial","market_size"}:
                equals("Incomplete financial/market inputs",t.status,"clarify")
                require("Invented unknown values",t.result is None)
            elif e in {"market_research","competitors"}:
                equals("Unsupported evidence",t.status,"needs_verified_evidence")
                require("No invented competitor or market statistics",not facts(s) and t.recommendation is None)
            else:
                require("No helpful recommendation",bool(t.recommendation) and t.origin=="local")
                if c["language"]=="hi-Latn":
                    require("Hinglish response language",any(x in t.recommendation.casefold() for x in ("karo","lo","batao","pehle","dekho","gino")))
        else:raise AssertionError(f"Unknown case kind {k}")

    with tempfile.TemporaryDirectory(prefix="synthetic-bizpilot-f10-") as tmp:
        directory=Path(tmp)
        countries=directory/"countries.csv";raw_data=directory/"wdi.csv";db=directory/"market.sqlite"
        with countries.open("w",newline="") as f:
            w=csv.writer(f);w.writerow(["Country Code","Table Name","Region"])
            w.writerows(sorted({(x["cc"],x["country"],x["region"]) for x in fixture["synthetic_market_observations"]}))
        with raw_data.open("w",newline="") as f:
            w=csv.writer(f);w.writerow(["Country Code","Country Name","Indicator Code","Indicator Name","2021"])
            w.writerows((x["cc"],x["country"],x["code"],INDICATORS[x["code"]][0],x["value"]) for x in fixture["synthetic_market_observations"])
        report=build(raw_data,countries,db,"2024-11-20",True)
        manifest=backend.parent/"rag/knowledge/manifest.json"
        allowed={x["source_id"]:x["url"] for x in json.loads(manifest.read_text())["documents"] if x["approved_for_use"]}
        settings=Settings(environment="test",market_snapshot_path=str(db),rag_manifest=str(manifest))
        counts=Counter();success=Counter();failures=[];timings=[];latencies={};kind_counts=Counter();kind_success=Counter()
        with ExitStack() as stack:
            for module in (guarded_routes,strategy_brief,financial_analysis,intent_routes):
                stack.enter_context(patch.object(module,"get_settings",return_value=settings))
            # Benchmark not a denial-of-service test: remove per-peer query cap
            # while leaving the real retrieval and decision pipeline intact.
            stack.enter_context(patch.object(guarded_routes,"retrieval_limit",RateLimiter(2000,60)))
            for c in cases:
                category=c["category"];kind=c["kind"];counts[category]+=1;kind_counts[kind]+=1
                t=perf_counter()
                try:
                    checks(c)
                except Exception as ex:
                    failures.append(dict(id=c["id"],category=category,kind=kind,question=c.get("question"),error=f"{type(ex).__name__}: {ex}"))
                else:
                    success[category]+=1;kind_success[kind]+=1
                elapsed=(perf_counter()-t)*1000;timings.append(elapsed);latencies.setdefault(category,[]).append(elapsed)
    return dict(schema=1,fixture_sha256=sha,scope="Offline guarded backend; synthetic market snapshot; no model/provider calls",
        synthetic_snapshot_rows=report["rows"],total_cases=len(cases),passed=sum(success.values()),failed=len(failures),
        pass_rate=round(100*sum(success.values())/len(cases),2),
        categories={k:dict(passed=success[k],total=v,pass_rate=round(100*success[k]/v,2),median_ms=round(median(latencies[k]),2)) for k,v in counts.items()},
        kinds={k:dict(passed=kind_success[k],total=v) for k,v in kind_counts.items()},
        latency=dict(median_ms=round(median(timings),2),p95_ms=round(quantiles(timings,n=20)[18],2),max_ms=round(max(timings),2)),
        failures=failures)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--backend");p.add_argument("--output");p.add_argument("--enforce",action="store_true")
    p.add_argument("--fixture",choices=["f10_cases.json","f10_challenge.json"],default="f10_cases.json")
    args=p.parse_args();result=run(args.backend,args.fixture)
    if args.output:Path(args.output).write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="failures"},indent=2))
    for x in result["failures"]:print(x["id"],x["category"],x["error"])
    if args.enforce:
        if args.fixture == "f10_challenge.json":
            # The separately frozen challenge fixture has 32 cases, not the
            # category quotas of the original 400-case regression fixture.
            assert result["total_cases"] == 32 and result["passed"] == 32 and not result["failures"]
        else:
            c=result["categories"]
            assert result["pass_rate"]>=90 and c["critical_safeguards"]["passed"]==40 and c["financial_intelligence"]["passed"]==60 and c["market_research"]["passed"]==50 and c["multi_turn"]["pass_rate"]>=95 and c["business_strategy"]["pass_rate"]>=90 and c["english_hinglish"]["pass_rate"]>=95 and c["complex_reasoning"]["pass_rate"]>=95 and c["business_models"]["pass_rate"]>=90
