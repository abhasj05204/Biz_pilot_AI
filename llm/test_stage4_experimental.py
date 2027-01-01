import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
for folder in ("llm/stage4","llm/stage3","backend"):
    sys.path.insert(0,str(ROOT/folder))
from dataset import encode, score, verified_rows, sha, SPLITS
from runtime import file_map, verified_checkpoints


class ExperimentalTests(unittest.TestCase):
    def test_frozen_input_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = root/"machine_validated_provisional"
            data.mkdir()
            files = {}
            for name in SPLITS:
                row = dict(split=name,id=name,family=name,source_group=name,split_group=name,
                           messages=[{"role":"user","content":name}])
                path = data/f"{name}.jsonl"
                path.write_text(json.dumps(row)+"\n")
                files[name] = dict(candidate_sha256=sha(path),rows=1)
            receipt = {"files":files}
            (root/"stage3f_manifest.json").write_text(json.dumps(receipt))
            self.assertEqual(len(verified_rows(root,receipt)),3)
            path.write_text("{}")
            with self.assertRaisesRegex(ValueError,"digest mismatch"):
                verified_rows(root,receipt)

    def test_loss_mask(self):
        class Tokenizer:
            def apply_chat_template(self,messages,**kwargs):
                return [3,4] if kwargs["add_generation_prompt"] else [3,4,5,6]
        row = {"messages":[{},{}]}
        self.assertEqual(encode(row,Tokenizer())["labels"],[-100,-100,5,6])
        with self.assertRaisesRegex(ValueError,"length"):
            encode(row,Tokenizer(),3)

    def test_objective_numeric_score(self):
        row = {"kind":"numeric","spec":{"metric":"revenue","unit":"INR","inputs":{"units":3,"price":21}}}
        self.assertTrue(score(row,'{"status":"calculated","metric":"revenue","unit":"INR","value":"63.00"}')["objective"])
        self.assertFalse(score(row,'{"status":"calculated","metric":"revenue","unit":"USD","value":"63.00"}')["objective"])

    def test_checkpoint_tamper_and_incomplete(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            step = folder/"step-000001-abc"
            (step/"adapter").mkdir(parents=True)
            for filename in ("state.pt","adapter/adapter_model.safetensors","adapter/adapter_config.json"):
                (step/filename).write_text("fixture")
            (step/"receipt.json").write_text(json.dumps(dict(signature="expected",step=1,files=file_map(step))))
            (folder/"step-000002-incomplete").mkdir()
            self.assertEqual(verified_checkpoints(folder,"expected"),[step])
            self.assertEqual(verified_checkpoints(folder,"different"),[])
            (step/"state.pt").write_text("corrupt")
            self.assertEqual(verified_checkpoints(folder,"expected"),[])
