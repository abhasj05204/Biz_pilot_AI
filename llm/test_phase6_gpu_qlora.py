"""CPU-only tests for the GPU trainer's data boundaries, selection and score."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from phase6_gpu_qlora import load_bundle,select,score_strategy
from phase6_strategy_cases import cases

class TestGpuData(unittest.TestCase):
    def test_bundle_validation_and_leakage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def bundle(leak=False,tamper=False):
                manifest={'splits':{}}
                with zipfile.ZipFile(root/'data.zip','w') as z:
                    for split in ('train','validation','test'):
                        row={'id':split,'group_id':'same' if leak else split,'task':'industry','split':split}
                        data=json.dumps(row).encode()+b'\n'
                        manifest['splits'][split]={'rows':1,'sha256':hashlib.sha256(data).hexdigest()}
                        z.writestr(split+'.jsonl',data+b' ' if tamper else data)
                    z.writestr('manifest.json',json.dumps(manifest))
                return root/'data.zip'
            rows,_=load_bundle(bundle(),root/'ok')
            self.assertEqual(len(rows),3)
            with self.assertRaisesRegex(ValueError,'contamination'):
                load_bundle(bundle(leak=True),root/'leak')
            with self.assertRaisesRegex(ValueError,'checksum'):
                load_bundle(bundle(tamper=True),root/'tamper')

    def test_balanced_selection(self):
        data=[dict(id=f'{label}:{i}',industry=label,india=i<10) for label in ('a','b') for i in range(30)]
        selected=select(data,12)
        self.assertEqual(len(selected),24)
        self.assertEqual(sum(r['india'] for r in selected),8)
        self.assertEqual(len({r['id'] for r in selected}),24)
        self.assertEqual(selected,select(data,12))

    def test_reference_and_rejection(self):
        example=next(r for r in cases() if r['split']=='test')
        self.assertTrue(score_strategy(example['messages'][-1]['content'],example)['pass'])
        response=json.loads(example['messages'][-1]['content'])
        response['action']+=' Guaranteed $1000.'
        self.assertFalse(score_strategy(json.dumps(response),example)['pass'])
