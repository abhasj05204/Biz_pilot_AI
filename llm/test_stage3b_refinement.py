"""Portable tests (no private Drive, model download or GPU)."""
import json,sys,tempfile,unittest
from pathlib import Path
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/"stage3b"),str(ROOT/"stage3")]
from recovery import recover,normalize_row,validate_roles
from refine import adjudicate,originals,run,tokenize_rows,stable,status,split_candidates
from expand import build
from quality import validate,public_questions,additional_public_questions

class TestStage3B(unittest.TestCase):
    def test_all_authored_examples(self):
        rows=build()
        self.assertGreaterEqual(len(rows),170)
        self.assertEqual(len({x["id"] for x in rows}),len(rows))
        self.assertEqual(len({x["category"] for x in rows}),11)
        self.assertEqual({x["language"] for x in rows},{"en","hi","hinglish"})
        for row in rows:self.assertTrue(validate(row))
    def test_recover_formats_resume_and_protected(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"central";root.mkdir()
            ds=root/"datasets";ds.mkdir()
            data=[
               {"instruction":"Advise based on the supplied context","input":"Seasonal operation with cash constraint","output":"Test a limited pilot."},
               {"conversations":[{"from":"human","value":"Keep this project separate."},{"from":"gpt","value":"Confirmed scope."},{"from":"human","value":"New constraint: limited capacity."},{"from":"gpt","value":"Cap the trial."}]},
               {"messages":[{"role":"user","content":"Request"}]},
               {"question":"Unused","answer":"Protected row","split":"holdout"},
               {"question":"Deduplicate this","answer":"Keep one"},
            ]
            (ds/"train.jsonl").write_text("\n".join(json.dumps(r) for r in data))
            (ds/"mixed_dataset.json").write_text(json.dumps({"train":[{"query":"Nested train","response":"Nested answer"}],"test":[{"prompt":"Separate test","output":"Test answer"}]}))
            (ds/"training.csv").write_text("question,answer\nCSV example,CSV response\n")
            with ZipFile(ds/"dataset.zip","w") as z:
                z.writestr("dataset_train.jsonl",json.dumps({"question":"Deduplicate this","answer":"Keep one"})+"\n")
                z.writestr("protected_holdout_train.jsonl","INVALID PROTECTED")
                z.writestr("../training.jsonl","INVALID TRAVERSAL")
            lock=root/"BIB1000_locked_final";lock.mkdir();(lock/"dataset_train.jsonl").write_text("INVALID PROTECTED")
            out=Path(t)/"output"
            rows,bad,src,stats=recover(root,out)
            self.assertEqual(len(rows),7);self.assertEqual(len(bad),1)
            self.assertEqual(stats["protected_rows_excluded"],1)
            self.assertIn("Seasonal operation","\n".join(m["content"] for r in rows for m in r["messages"]))
            self.assertTrue(any(len(r["messages"])==4 for r in rows))
            self.assertEqual({r["source_split"] for r in rows},{"train","test"})
            rows2,bad2,src2,stats2=recover(root,out)
            self.assertEqual((rows,bad,src),(rows2,bad2,src2));self.assertEqual(stats2["cache_hits"],len(src))
            self.assertEqual(len({r["id"] for r in rows}),len(rows))
            ledger=adjudicate(rows,[])
            self.assertEqual(sum(x["status"]=="merged_duplicate" for x in ledger.values()),1)
    def test_exact_conflict_and_distinct_numbers(self):
        source="a"*64
        rows=[normalize_row({"question":"Calculate value 10","answer":"10"},"dataset_train.jsonl",source,1),
              normalize_row({"question":"Calculate value 10","answer":"20"},"dataset_train.jsonl",source,2),
              normalize_row({"question":"Calculate value 12","answer":"12"},"dataset_train.jsonl",source,3)]
        records=adjudicate(rows,[])
        self.assertTrue(all(records[x["id"]]["status"]=="quarantined" for x in rows[:2]))
        self.assertEqual(records[rows[2]["id"]]["status"],"review_required")
        self.assertTrue(all("masked_template_review" in records[x["id"]]["flags"] for x in rows))
    def test_context_and_unverified_label(self):
        spec={"metric":"revenue","inputs":{"units":"2","price":"3"},"expected":"7.00","unit":"USD"}
        r=normalize_row({"question":"Hypothetical 2 units for $3 each","answer":{"metric":"revenue","value":"7.00","unit":"USD"},"spec":spec},"dataset_train.jsonl","a"*64,1)
        st,flags,dims=status(r)
        self.assertEqual(st,"quarantined");self.assertIn("numeric_label_mismatch",flags)
        self.assertEqual(dims["numerical"],"reference_mismatch")
        with self.assertRaises(ValueError):validate_roles([{"role":"user","content":"x"},{"role":"tool","content":"fabricated"},{"role":"assistant","content":"y"}])
    def test_chatml_and_numeric_pair_recovery(self):
        r=normalize_row({"text":"<|im_start|>user\nQuestion<|im_end|>\n<|im_start|>assistant\nAnswer<|im_end|>"},"dataset_train.jsonl","a"*64,1)
        self.assertEqual(r["canonical_kind"],"chatml")
        self.assertEqual(r["messages"][-1]["content"],"Answer")
        self.assertEqual(r["private_source_path"],"dataset_train.jsonl")
        with self.assertRaises(ValueError):
            normalize_row({"text":"<|im_start|>user\nIncomplete"},"dataset_train.jsonl","a"*64,2)
        r=normalize_row({"instruction":"Compute","input":"one plus two","output":3,"system":"Use supplied values"},"dataset_train.jsonl","a"*64,3)
        self.assertEqual(r["messages"][-1]["content"],"3")
        self.assertEqual(r["messages"][0]["role"],"system")
    def test_actual_ids_not_mapping_keys(self):
        class Stub:
            def apply_chat_template(self,m,tokenize,add_generation_prompt):
                values=list(range(50 if add_generation_prompt else 85))
                return {"input_ids":values,"attention_mask":[1]*len(values)}
        r=tokenize_rows([document for document in build()[:2]],Stub())
        self.assertEqual(r["full_conversation"]["total_tokens"],170)
        self.assertEqual(r["final_answer_including_template_suffix"]["min"],35)
        self.assertEqual(r["full_conversation"]["p99"],85)
    def test_end_to_end_export_and_repeatability(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"central";root.mkdir();ds=root/"datasets";ds.mkdir()
            q="Legacy prompt unique about a glass container business"
            (ds/"train.jsonl").write_text("\n".join(json.dumps(x) for x in [{"question":q,"answer":"Test one sample."},{"question":q,"answer":"Test one sample."},{"question":"Example with contradictory answer","answer":"A"},{"question":"Example with contradictory answer","answer":"B"}]))
            out=Path(t)/"out";pub=public_questions(ROOT.parent/"backend/evaluation/bib1000/data")+additional_public_questions(ROOT.parent/"backend/evaluation")
            a=run(root,out,pub,progress=lambda _:None);b=run(root,out,pub,progress=lambda _:None)
            self.assertEqual(a["candidate_splits"],b["candidate_splits"])
            self.assertEqual(a["normalized_legacy"],4);self.assertEqual(a["dispositions"]["legacy"]["merged_duplicate"],1)
            self.assertGreaterEqual(a["schema_validated_candidates"],240);self.assertEqual(a["training_approved"],0)
            self.assertEqual((out/"training_approved/train.jsonl").read_bytes(),b"")
            with ZipFile(out/"BizPilot_Stage3B_Results.zip") as z:
                self.assertIsNone(z.testzip());self.assertEqual(set(z.namelist()),{"stage3b_report.json","source_audit_aggregate.json"})
                self.assertNotIn(q,z.read("stage3b_report.json").decode())
            self.assertEqual(b["legacy_recovery"]["cache_hits"],1)
if __name__=="__main__":unittest.main()
