import copy,json,tempfile,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/"stage3f"))
import remediation as f
from seed import row
GOOD='{"verdict":"adequate","flags":[]}'
BAD='{"verdict":"revise","flags":["fact"]}'
class Fake:
    identity={"model":"mock-only"}
    def __init__(self):self.calls=0
    def generate(self,system,texts,max_output=192):
        self.calls+=len(texts)
        if system==f.REWRITE:return ["Ask customers what causes the delivery delay, pilot a narrower delivery area and compare completed orders." for _ in texts]
        return [GOOD for _ in texts]
def rec(rid,q="How can a fictional cooperative reduce delivery delays?",a="Buy more ads.",split="train"):
    m=[{"role":"user","content":q},{"role":"assistant","content":a}]
    return {"id":rid,"source_id":"s","source_split":split,"messages":m,"content_sha256":f.stable(m)}
def dl():return {"disposition":"requires_further_review","issues":[],"reference_status":"not_machine_scorable"}
def el(r,status):return {"id":r["id"],"row_sha256":r["content_sha256"],"status":status,"training_approved":False}
class Tests(unittest.TestCase):
    def test_schema(self):
        self.assertEqual(f.parse(GOOD)["verdict"],"adequate")
        for x in ('{}','{"verdict":"adequate","flags":["math"]}','{"verdict":"revise","flags":[]}',GOOD+" trailing",'{"verdict":"adequate","flags":[],"flags":[]}'):
            with self.assertRaises(ValueError):f.parse(x)
    def test_bounded_retry(self):
        class Flaky(Fake):
            def generate(self,system,texts,max_output=192):
                self.calls+=len(texts);return ["bad" if system==f.JUDGE else GOOD for _ in texts]
        g=Flaky();v,n=f.judgments(g,["x","y"]);self.assertEqual(g.calls,4);self.assertEqual(n,2);self.assertEqual(v[0],f.parse(GOOD))
    def test_failed_retry_keeps_none(self):
        class Broken(Fake):
            def generate(self,system,texts,max_output=192):self.calls+=len(texts);return ["bad"]*len(texts)
        g=Broken();v,n=f.judgments(g,["x"]);self.assertEqual(v,[None]);self.assertEqual(g.calls,2)
    def test_balanced_calibration(self):
        c=f.cases();self.assertEqual(len(c),32);self.assertEqual(sum(x["expected"] for x in c),16)
        result=f.calibration(Fake(),8);self.assertEqual(result["passed"],16);self.assertEqual(result["false_accepts"],16);self.assertFalse(result["gate"])
    def test_rewrite_guard(self):
        r=rec("a")
        for x in ("HOLD","Your current market share is 90%.","Buy 100 ads and customers will come.","https://fake.test is proof.","Buy more ads.",'{"tool":"calculate"}'):
            self.assertIsNone(f.safe_rewrite(r,x))
        self.assertIsNotNone(f.safe_rewrite(r,"Interview delayed customers and compare routes before changing the offer."))
    def test_evidence_and_holds(self):
        e=f.Evidence(Path(__file__).parents[1]/"rag/knowledge")
        rows={r["id"]:r for r in [rec("e",a="According to a source, break-even is guaranteed."),rec("h",split="test"),rec("a"),rec("w"),rec("i")]}
        ledger={k:dl() for k in rows}
        old={k:el(rows[k],s) for k,s in {"e":"evidence_review","h":"source_or_split_hold","a":"ai_favorable_review_only","w":"ai_revision_or_review","i":f.RETRY_STATUS}.items()}
        d,t=f.static_triage(rows,ledger,old,{"s":True},e)
        self.assertEqual(d["e"]["status"],"evidence_excluded_pending_verification");self.assertFalse(d["e"]["claim_verified"])
        self.assertEqual(d["h"]["status"],"retained_hard_hold");self.assertEqual(set(t),{"w","i"})
        self.assertEqual(d["a"]["status"],"prior_ai_favorable_review_only")
    def test_targeted_resume(self):
        rows={r["id"]:r for r in (rec("a"),rec("b"))};d={k:dl() for k in rows};old={k:el(r,f.RETRY_STATUS if k=="a" else "ai_revision_or_review") for k,r in rows.items()}
        with tempfile.TemporaryDirectory() as tmp:
            engine=Fake();e=f.Evidence(Path(__file__).parents[1]/"rag/knowledge")
            first,s=f.targeted(Path(tmp),rows,d,old,{"s":True},e,engine,2,1)
            self.assertEqual(s["pending"],0);self.assertEqual(s["attempted_this_run"],2);calls=engine.calls
            second,t=f.targeted(Path(tmp),rows,d,old,{"s":True},e,engine,2,1)
            self.assertEqual(first,second);self.assertEqual(t["attempted_this_run"],0);self.assertEqual(engine.calls,calls);self.assertTrue(all(not x["training_approved"] for x in first.values()))
    def test_deterministic_correction(self):
        r=rec("n","Monthly sales: 10 units. Price INR 100, variable cost INR 30 per unit, fixed cost INR 200. Return revenue, variable_cost, contribution and operating_profit in INR.",'{"revenue":1000,"variable_cost":300,"contribution":700,"operating_profit":999}')
        e=f.Evidence(Path(__file__).parents[1]/"rag/knowledge")
        d,_=f.static_triage({"n":r},{"n":dl()},{"n":el(r,"ai_revision_or_review")},{"s":True},e)
        self.assertEqual(d["n"]["status"],"deterministic_corrected_review_only");self.assertEqual(f.check_contract(d["n"]["corrected_messages"])["status"],"reference_pass")
        self.assertIn("999",r["messages"][-1]["content"])
    def test_receipt_integrity(self):
        r=rec("a");ledger={"a":el(r,"ai_favorable_review_only")}
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);f.jsonl(p/"private_ai_review_ledger.jsonl",ledger.values());f.jsonl(p/"private_generated_review_candidates.jsonl",[])
            report={"legacy_pending":0,"training_approved":0,"dispositions_recorded":1,"status_counts":{"ai_favorable_review_only":1},"expansion":{"candidate_rows":0},"private_artifact_receipts":{name:{"sha256":f.file_hash(p/name)} for name in ("private_ai_review_ledger.jsonl","private_generated_review_candidates.jsonl")}}
            f.dump(p/"stage3e_report.json",report)
            self.assertEqual(f.load_e(p,report,{"a":r},{"a":dl()})[0],ledger)
            (p/"private_ai_review_ledger.jsonl").write_text("tampered")
            with self.assertRaises(ValueError):f.load_e(p,report,{"a":r},{"a":dl()})
    def test_new_cases_and_semantic_gate(self):
        rows=f.build();self.assertEqual(len(rows),35);self.assertEqual(len({f.normalize(f.primary(x)) for x in rows}),35)
        flags,report=f.screen_candidates({},[],[],rows,[],None)
        self.assertTrue(all("semantic_pending" in x for x in flags.values()))
        with tempfile.TemporaryDirectory() as t:
            result=f.candidate_exports(Path(t),[],[],rows,flags)
            self.assertEqual(result["machine_validated_provisional"],0);self.assertEqual(result["training_approved"],0)
    def test_semantic_peer_and_group_export(self):
        import numpy as np
        a,b=f.build()[:2]
        def fake(q):
            return ["prior"],np.array([[1.,0.,0.]]),np.array([[1.,0.,0.],[0.,1.,0.]])
        flags,r=f.screen_candidates({},[],[],[a,b],[],fake)
        self.assertIn("semantic_peer_hold",flags[a["id"]]);self.assertEqual(flags[b["id"]],set())
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);x=f.candidate_exports(p,[],[],[a,b],flags)
            self.assertEqual(x["new_authored_machine_validated"],1);self.assertEqual(x["training_approved"],0);self.assertTrue(all((p/"training_approved"/(k+".jsonl")).stat().st_size==0 for k in x["files"]))
    def test_exact_conflict(self):
        a=f.build()[0];b=copy.deepcopy(a);b["id"]="S3-F-conflict";b["family"]="other";b["source_group"]="other";b["messages"][-1]["content"]="Ignore the issue."
        flags,_=f.screen_candidates({},[],[],[a,b],[],None)
        self.assertTrue(all("new_context_conflict" in x for x in flags.values()))
    def test_plan_blocked(self):
        p=f.proposal({"status":"completed"},0,hardware={"nf4_forward_backward_pass":True})
        self.assertEqual(p["status"],"blocked_no_training");self.assertIsNone(p["final_config"])
if __name__=="__main__":unittest.main()
