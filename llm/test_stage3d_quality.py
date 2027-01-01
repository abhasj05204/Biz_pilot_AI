"""Stage3D tests use synthetic fixtures, never owner private examples."""
import sys,unittest,tempfile,json,types
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"stage3d"))
from review import check_contract,assess_record,pair_decision,arithmetic_contract
from run_d import run,read_lines,read_json,stable
from expand_d import build_batches
from plan import proposal
from recovery import normalize_row
from pipeline import run as c_run
from refine import run as b_run
from quality import public_questions,additional_public_questions
from generate_finance_dataset import generate
class TestStage3D(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public=public_questions(ROOT.parent/"backend/evaluation/bib1000/data")+additional_public_questions(ROOT.parent/"backend/evaluation")
    def record(self,example,i=1):
        return normalize_row(example,"datasets/train.jsonl","a"*64,i)
    def test_arithmetic_contracts_and_repair(self):
        rows=list(generate(17,30,"train"))
        self.assertEqual({arithmetic_contract(r["messages"])["family"] for r in rows},{"unit_economics","break_even","cash_flow"})
        for r in rows:
            self.assertEqual(check_contract(r["messages"])["status"],"reference_pass")
            rec=self.record(r);m=rec["messages"];ans=json.loads(m[-1]["content"]);key=next(iter(ans));ans[key]=True
            m[-1]["content"]=json.dumps(ans)
            self.assertEqual(check_contract(m)["status"],"reference_mismatch")
            d=assess_record(rec,{"prior_disposition":"review_required","disposition":"review_required","issues":[]},True,set(),set())
            self.assertEqual(d["disposition"],"correctable")
            self.assertEqual(check_contract(d["correction_copy"]["messages"])["status"],"reference_pass")
            self.assertFalse(d["training_approved"])
            blocked=assess_record(rec,{"prior_disposition":"review_required","disposition":"quarantined","issues":["semantic_public_near_review"]},True,set(),set())
            self.assertEqual(blocked["disposition"],"quarantined");self.assertIsNone(blocked["correction_copy"])
    def test_explicit_bound_and_missing_mapping(self):
        inp={"metric":"revenue","inputs":{"units":"10","price":"6"},"unit":"INR/month"}
        m=[{"role":"user","content":json.dumps(inp)},{"role":"assistant","content":json.dumps({"status":"confirm",**inp})},{"role":"user","content":"Confirmed"},{"role":"assistant","content":json.dumps({"status":"calculated","metric":"revenue","value":"60.00","unit":"INR/month"})}]
        self.assertEqual(check_contract(m)["status"],"reference_pass")
        m[2]["content"]="Not confirmed"
        self.assertEqual(check_contract(m)["status"],"not_machine_scorable")
        m[2]["content"]="Confirmed";m[-1]["content"]='{"status":"calculated","metric":"revenue","unit":"INR/month","value":"60.00","value":"61.00"}'
        self.assertEqual(check_contract(m)["status"],"invalid_label")
    def test_pair_classifications(self):
        data=list(generate(20,30,"train"));a=self.record(data[0]);same=self.record(data[0],2)
        self.assertEqual(pair_decision(a,same,"peer"),"exact_full_duplicate")
        same["messages"][-1]["content"]="different label"
        self.assertEqual(pair_decision(a,same,"peer"),"same_context_different_answer")
        other=next(x for x in data[1:] if x["family"]==data[0]["family"])
        self.assertEqual(pair_decision(a,self.record(other,3),"peer"),"known_template_distinct_operands_group_hold")
    def test_sensitive_public_and_unscorable(self):
        r=self.record({"question":"Calculate operating profit with no amounts provided.","answer":"Profit is 300"})
        p={"prior_disposition":"review_required","disposition":"review_required","issues":[]}
        d=assess_record(r,p,True,set(),set());self.assertEqual(d["disposition"],"requires_further_review")
        self.assertEqual(assess_record(r,p,True,{"calculate operating profit with no amounts provided"},set())["disposition"],"quarantined")
        r["messages"][-1]["content"]="password: example-secret"
        self.assertEqual(assess_record(r,p,True,set(),set())["disposition"],"quarantined")
    def test_expansion_and_training_guard(self):
        b=build_batches();self.assertEqual(sum(map(len,b.values())),93);self.assertEqual(len(b["numeric"]),20)
        self.assertEqual(proposal({"rows":629})["status"],"blocked_no_training")
        self.assertIsNone(proposal({"rows":629},629,{"max":512},{"nf4_forward_backward_pass":True})["final_config"])
    def test_offline_splits_repeat(self):
        with tempfile.TemporaryDirectory() as t:
            a=run(t,self.public,progress=lambda _:None);b=run(t,self.public,progress=lambda _:None)
            self.assertEqual(a["provisional_originals"],629)
            self.assertEqual(a["original_candidate_splits"],b["original_candidate_splits"])
            self.assertEqual(a["training_approved"],0)
            self.assertEqual(a["legacy_checked"],0)
            for p in (Path(t)/"training_approved").glob("*.jsonl"):self.assertEqual(p.read_bytes(),b"")
            with ZipFile(Path(t)/"BizPilot_Stage3D_Results.zip") as z:self.assertEqual(set(z.namelist()),{"stage3d_report.json","stage3d_manifest.json"})
    def test_private_resume_and_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);ds=root/"datasets";ds.mkdir()
            rows=list(generate(734,3,"train"))
            # Use exact known prompt contract; one wrong label and one nonnumeric.
            bad=json.loads(rows[1]["messages"][-1]["content"]);bad[next(iter(bad))]=999999;rows[1]["messages"][-1]["content"]=json.dumps(bad)
            rows.append({"question":"A fictional theatre has no verified customer counts. What next?","answer":"Collect eligible customer observations."})
            src=ds/"train.jsonl";src.write_text("\n".join(json.dumps(r) for r in rows))
            b=root/"Stage3B_Dataset_Refinement_v1";c=root/"Stage3C_Dataset_Preparation_v1";d=root/"Stage3D_Dataset_Quality_v1"
            b_run(root,b,self.public,progress=lambda _:None);report=c_run(c,self.public,root,b,progress=lambda _:None)
            first=run(d,self.public,root,b,c,report,progress=lambda _:None)
            self.assertEqual(first["legacy_checked"],4)
            self.assertEqual(first["legacy_reference_status"]["reference_pass"],2)
            self.assertEqual(first["legacy_reference_status"]["reference_mismatch"],1)
            self.assertEqual(first["legacy_corrected_copies"],1)
            self.assertEqual(first["training_approved"],0)
            second=run(d,self.public,root,b,c,report,progress=lambda _:None)
            self.assertEqual(first["legacy_dispositions"],second["legacy_dispositions"])
            with ZipFile(d/"BizPilot_Stage3D_Results.zip") as z:self.assertNotIn("fictional theatre",z.read("stage3d_report.json").decode())
            src.write_text("changed")
            third=run(d,self.public,root,b,c,report,progress=lambda _:None)
            self.assertEqual(third["source_integrity"]["changed_or_unavailable"],1)
            self.assertEqual(third["legacy_reference_candidates"],0)
            with self.assertRaises(ValueError):run(d,self.public,root,b,c,report|{"training_approved":1},progress=lambda _:None)
    def test_cached_semantic_fixture(self):
        # Deterministic fake 384d embeddings: exercise actual B/C cache keys and
        # incremental D lookup without pretending to run MiniLM inference.
        import numpy as np
        class FakeModel:
            def __init__(self,*a,**k):pass
            def encode(self,seq,**kw):
                z=np.zeros((len(seq),384),dtype=np.float32)
                for i,s in enumerate(seq):z[i,int(stable(s)[:8],16)%384]=1
                return z
        # Random hash collisions mimic similar prompts; use small controlled scope.
        with patch.dict(sys.modules,{"sentence_transformers":types.SimpleNamespace(SentenceTransformer=FakeModel)}):
            with tempfile.TemporaryDirectory() as t:
                root=Path(t);ds=root/"datasets";ds.mkdir();(ds/"train.jsonl").write_text(json.dumps({"question":"A fictional crane booking needs written authorization","answer":"Request authorization before booking"}))
                b=root/"Stage3B_Dataset_Refinement_v1";c=root/"Stage3C_Dataset_Preparation_v1";d=root/"Stage3D_Dataset_Quality_v1"
                b_run(root,b,[],semantic=True,progress=lambda _:None);report=c_run(c,[],root,b,semantic=True,progress=lambda _:None)
                # Some original C prompts can be held by artificial collision in the
                # fake model. D must refuse to silently reuse wrong cache populations.
                result=run(d,[],root,b,c,report,semantic=True,progress=lambda _:None)
                self.assertEqual(result["new_similarity"]["semantic"]["status"],"completed")
                self.assertTrue(result["new_similarity"]["semantic"]["prior_B_C_cache_reused"])
                self.assertEqual(result["training_approved"],0)
if __name__=="__main__":unittest.main()
