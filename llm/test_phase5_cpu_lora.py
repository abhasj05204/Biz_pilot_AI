"""Adapter unit tests; dependency-free scoring discovery skips optional CPU tests."""
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

HAS_CPU_DEPS = all(importlib.util.find_spec(m) is not None for m in
                   ('torch', 'transformers', 'safetensors'))
if HAS_CPU_DEPS:
    import torch
    from phase5_cpu_lora import LoRALinear, collate, select_class_rows, adapter_state, restore
    from safetensors.torch import save_file


@unittest.skipUnless(HAS_CPU_DEPS, 'Install the optional Phase 5 CPU dependencies')
class Phase5CpuLoRATests(unittest.TestCase):
    def test_low_rank_update_matches_base_at_init_and_has_gradients(self):
        base=torch.nn.Linear(12,8,bias=False)
        base.requires_grad_(False)
        model=LoRALinear(base)
        x=torch.randn(3,12)
        torch.testing.assert_close(model(x),base(x))
        model(x).square().mean().backward()
        self.assertIsNone(base.weight.grad)
        self.assertIsNotNone(model.b.grad)
        self.assertGreater(float(model.b.grad.abs().sum()),0)

    def test_adapter_checkpoint_roundtrip(self):
        m=LoRALinear(torch.nn.Linear(12,8,bias=False))
        m.b.data.fill_(.1)
        mods={'layer':m}
        with TemporaryDirectory() as temp:
            p=Path(temp)/'weights.safetensors'
            save_file(adapter_state(mods),str(p))
            m.b.data.zero_()
            restore(mods,p)
        self.assertTrue(torch.allclose(m.b,torch.full_like(m.b,.1)))

    def test_prompt_and_padding_are_masked(self):
        x,m,y=collate([{'ids':[1,2,3],'labels':[-100,2,3]},
                       {'ids':[4,5],'labels':[-100,5]}],0)
        self.assertEqual(x.tolist(),[[1,2,3],[4,5,0]])
        self.assertEqual(y.tolist(),[[-100,2,3],[-100,5,-100]])
        self.assertEqual(m.tolist(),[[1,1,1],[1,1,0]])

    def test_balanced_selection_includes_india(self):
        rows=[{'industry':k,'company_id':f'{k}{i}','india':i<3}
              for k in ('a','b') for i in range(10)]
        with TemporaryDirectory() as temp:
            p=Path(temp)/'data.jsonl'
            p.write_text('\n'.join(json.dumps(r) for r in rows))
            selected=select_class_rows(p,6)
        self.assertEqual(len(selected),12)
        self.assertEqual(sum(r['india'] for r in selected),4)
        self.assertEqual(len({r['company_id'] for r in selected}),12)
