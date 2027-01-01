"""Stage 3C portable and private-fixture tests; no actual owner data."""
import sys,tempfile,unittest,json
from pathlib import Path
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"stage3c"))
from admission import (check_legacy,import_review,load_owner,source_hash,read_lines,read_json,review_packet,full_tool_validation,DIMENSIONS,numeric_review,explicit_numeric_repair)
from pipeline import run,completion_mask_report,build_historical_pairs
from expansion import build,build_batches
from recovery import normalize_row
from refine import run as stage3b_run,adjudicate
from quality import public_questions,additional_public_questions,validate

class TestStage3C(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public=public_questions(ROOT.parent/"backend/evaluation/bib1000/data")+additional_public_questions(ROOT.parent/"backend/evaluation")
    def test_expansion(self):
        rows=build()
        self.assertGreaterEqual(len(rows),230)
        self.assertEqual(len({r["id"] for r in rows}),len(rows))
        self.assertEqual(len({r["category"] for r in rows}),11)
        self.assertEqual({r["language"] for r in rows},{"hi","en","hinglish"})
        for row in rows:self.assertTrue(validate(row))
    def test_legacy_numeric_correction_not_automatic(self):
        r=normalize_row({"question":"Calculate a fictional 2 units at $5","answer":{"metric":"revenue","unit":"USD","value":"7.00"},"spec":{"metric":"revenue","inputs":{"units":"2","price":"5"},"expected":"7.00","unit":"USD"}},"dataset_train.jsonl","a"*64,1)
        d=adjudicate([r],[])[r["id"]]
        checked=check_legacy(r,d,True,set())
        self.assertEqual(checked["repair_proposal"]["correct_value"],"10.00")
        self.assertEqual(checked["disposition"],"quarantined")
        self.assertFalse(checked["training_approved"])
    def test_repair_requires_explicit_confirmed_json_mapping(self):
        spec={"metric":"revenue","inputs":{"units":"2","price":"5"},"expected":"7.00","unit":"USD"}
        bound={k:spec[k] for k in ("metric","inputs","unit")}
        messages=[{"role":"system","content":"Confirm inputs."},{"role":"user","content":json.dumps(bound)},{"role":"assistant","content":json.dumps({"status":"confirm",**bound})},{"role":"user","content":"Confirmed"},{"role":"assistant","content":json.dumps({"status":"calculated","metric":"revenue","unit":"USD","value":"7.00"})}]
        r=normalize_row({"messages":messages,"spec":spec},"dataset_train.jsonl","a"*64,1)
        repair=explicit_numeric_repair(r,numeric_review(r)["repair"])
        self.assertIsNotNone(repair)
        self.assertEqual(json.loads(repair["candidate_copy"]["messages"][-1]["content"])["value"],"10.00")
        self.assertEqual(json.loads(r["messages"][-1]["content"])["value"],"7.00")
        r["messages"][3]["content"]="Not confirmed"
        self.assertIsNone(explicit_numeric_repair(r,numeric_review(r)["repair"]))
    def test_review_import_fails_closed(self):
        mapping=[{"review_id":"one","content_sha256":"sha","issues":["historical_or_unknown_split"]}]
        r={"review_id":"one","content_sha256":"sha","reviewer":"tester","reviewer_type":"independent_human","critical_failure":"false","rationale":"test rationale","recommendation":"retain","rights_evidence":"test","fact_evidence":"test","input_mapping_evidence":"test","similarity_decision":"distinct",**{d:"2" for d in DIMENSIONS}}
        a=import_review(mapping,[r])
        self.assertEqual(a["reviewed"],1);self.assertEqual(a["approved"],0)
        self.assertEqual(a["recommended_pass"],0);self.assertFalse(a["independence_verified"])
        with self.assertRaises(ValueError):import_review(mapping,[r|{"content_sha256":"other"}])
        with self.assertRaises(ValueError):import_review(mapping,[r,r])
        with self.assertRaises(ValueError):import_review(mapping,[r|{"numeric":"3"}])
        with self.assertRaises(ValueError):import_review(mapping,[r|{"reviewer":""}])
    def test_duplicate_tool_ids_and_orphan_result(self):
        with self.assertRaises(ValueError):full_tool_validation([{"role":"user","content":"q"},{"role":"tool","content":"x"},{"role":"assistant","content":"a"}])
        messages=[{"role":"user","content":"q"},{"role":"assistant","content":"","tool_calls":[{"id":"1","function":{"name":"market_size","arguments":{"buyers":True}}}]},{"role":"tool","content":"x","tool_call_id":"1"},{"role":"assistant","content":"a"}]
        _,issues=full_tool_validation(messages)
        self.assertIn("invalid_structured_tool_call",issues)
    def test_mask_contract_and_cached_pair_packet(self):
        class Tokenizer:
            def apply_chat_template(self,m,tokenize,add_generation_prompt):
                return {"input_ids":list(range(30 if add_generation_prompt else 45))}
        report=completion_mask_report(build()[:3],Tokenizer())
        self.assertEqual(report["final_assistant_loss_tokens"],45)
        self.assertEqual(report["masked_prefix_tokens"],90)
        import numpy as np
        with tempfile.TemporaryDirectory() as t:
            result=build_historical_pairs(np.array([[1.,0.],[1.,0.],[1.,0.]]),["first","second"],["public"],{"first":["a"],"second":["b"]},{"a":{"source_split":"train","flags":["semantic_public_near_review","semantic_historical_cross_split_review"]},"b":{"source_split":"test","flags":["semantic_historical_cross_split_review"]}},t)
            self.assertEqual(result["public_neighbor_pairs"],1)
            self.assertEqual(result["historical_cross_split_neighbor_pairs"],2)
            self.assertIsNone(result["confirmed_contamination"])
    def test_offline_end_to_end_and_group_constraints(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)
            a=run(out,self.public,progress=lambda _:None)
            b=run(out,self.public,progress=lambda _:None)
            self.assertEqual(a["candidate_splits"],b["candidate_splits"])
            self.assertGreaterEqual(a["machine_validated_candidates"],450)
            self.assertEqual(a["training_approved"],0)
            family={}
            for f in (out/"provisional_candidates").glob("*.jsonl"):
                for r in read_lines(f):
                    self.assertEqual(family.setdefault(r["family"],r["split"]),r["split"])
            self.assertEqual((out/"training_approved/train.jsonl").read_bytes(),b"")
            with ZipFile(out/"BizPilot_Stage3C_Results.zip") as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(set(z.namelist()),{"stage3c_report.json","candidate_quality_manifest.json"})
    def test_owner_reuses_stage3b_private_artifacts(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"central";root.mkdir();ds=root/"datasets";ds.mkdir()
            path=ds/"training.jsonl";path.write_text("\n".join(json.dumps(r) for r in [
              {"question":"Private fictional acrylic material shop says family plan?","answer":"Test sales with a limited scope."},
              {"question":"Private fictional acrylic material shop says family plan?","answer":"Test sales with a limited scope."},
              {"question":"An isolated values trial","answer":"One answer."},{"question":"An isolated values trial","answer":"Conflicting answer."}]))
            previous=root/"Stage3B_Dataset_Refinement_v1"
            stage3b_run(root,previous,self.public,progress=lambda _:None)
            r=run(root/"Stage3C_Dataset_Preparation_v1",self.public,root,previous,progress=lambda _:None)
            self.assertEqual(r["prior_normalized_legacy"],4)
            self.assertEqual(r["legacy_objective_checked"],3)
            self.assertEqual(r["source_integrity"]["verified"],1)
            self.assertEqual(r["training_approved"],0)
            with ZipFile(root/"Stage3C_Dataset_Preparation_v1/BizPilot_Stage3C_Results.zip") as z:self.assertNotIn("Private fictional",z.read("stage3c_report.json").decode())
            path.write_text('changed')
            r2=run(root/"Stage3C_Dataset_Preparation_v1",self.public,root,previous,progress=lambda _:None)
            self.assertEqual(r2["source_integrity"]["unavailable_or_changed"],1)
            self.assertEqual(r2["legacy_disposition_after"]["quarantined"],3)
            with self.assertRaises(ValueError):source_hash(root,"benchmark/train.jsonl",{})
if __name__=="__main__":unittest.main()
