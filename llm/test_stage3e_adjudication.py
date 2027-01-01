import unittest,tempfile,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/"stage3e"))
import adjudication as e
GOOD=json.dumps({"scores":{k:2 for k in e.DIMENSIONS},"flags":[]})
BAD=json.dumps({"scores":{k:0 for k in e.DIMENSIONS},"flags":["unsupported_fact"]})
class Fake:
    identity={"model":"mock-only"}
    def __init__(self):self.calls=0
    def generate(self,system,texts,max_output=192):
        self.calls+=len(texts)
        if system==e.GEN_SYSTEM:return ["Define the customer problem, scope a pilot and compare delivery costs before committing." for _ in texts]
        return [BAD if "guaranteed" in x or "definitely" in x else GOOD for x in texts]
def fixture():
    r={"id":"x","source_id":"s","source_split":"train","messages":[{"role":"user","content":"How do I improve renewal quality?"},{"role":"assistant","content":"Interview churned customers then test a repair."}]}
    r["content_sha256"]=e.stable(r["messages"])
    d={"disposition":"requires_further_review","issues":[],"reference_status":"not_machine_scorable"}
    return r,d
class Tests(unittest.TestCase):
    def test_json(self):
        self.assertEqual(e.parse_judge(GOOD)["flags"],[])
        for raw in ("{}",GOOD.replace("2","true"),GOOD.replace('"flags": []','"flags": [], "flags": []'),GOOD+" trailing"):
            with self.assertRaises(ValueError):e.parse_judge(raw)
    def test_hold(self):
        r,d=fixture();self.assertIsNone(e.blocked(r,d,True))
        r["source_split"]="test";self.assertIsNotNone(e.blocked(r,d,True))
        r["source_split"]="train";d["issues"]=["semantic_public_near"];self.assertIsNotNone(e.blocked(r,d,True))
    def test_quarantine(self):
        r,d=fixture();d["disposition"]="quarantined"
        self.assertEqual(e.outcome(d,e.parse_judge(GOOD)),"quarantine_retained")
    def test_reference_failure(self):
        r,d=fixture();d["reference_status"]="reference_mismatch"
        self.assertEqual(e.outcome(d,e.parse_judge(GOOD)),"deterministic_failure")
    def test_cache_integrity(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"c.json";e.cache_put(p,"x",{"a":1});self.assertEqual(e.cache_get(p,"x"),{"a":1})
            p.write_text('{"key":"x","digest":"wrong","value":{}}')
            with self.assertRaises(ValueError):e.cache_get(p,"x")
    def test_full_mock_resume(self):
        r,d=fixture()
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);f=Fake()
            a=e.run_queue(p,{"x":r},{"x":d},{"s":True},[],f,[],batch=8,minutes=2)
            self.assertEqual(a["valid_ai_judgments"],1);self.assertEqual(a["training_approved"],0)
            self.assertEqual(a["expansion"]["planned_distinct_briefs"],60)
            calls=f.calls
            b=e.run_queue(p,{"x":r},{"x":d},{"s":True},[],f,[],batch=2,minutes=2)
            self.assertEqual(f.calls,calls);self.assertEqual(b["model_attempts_this_run"],0)
            self.assertTrue(all(not x["training_approved"] for x in e.read_lines(p/"private_generated_review_candidates.jsonl")))
    def test_distinct_briefs(self):
        rows=[x.split("|",4) for x in (e.HERE/"briefs.txt").read_text().splitlines()]
        self.assertEqual(len(set(e.normalize(x[4]) for x in rows)),len(rows))
        self.assertEqual({x[3] for x in rows},{"en","hi","hinglish"})
if __name__=="__main__":unittest.main()
