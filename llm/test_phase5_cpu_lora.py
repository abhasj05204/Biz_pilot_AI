import pytest
torch=pytest.importorskip('torch')
pytest.importorskip('transformers')
from phase5_cpu_lora import LoRALinear, collate, select_class_rows, adapter_state, restore
from safetensors.torch import save_file
import json

def test_low_rank_update_matches_base_at_init_and_has_gradients():
    base=torch.nn.Linear(12,8,bias=False)
    base.requires_grad_(False)
    model=LoRALinear(base)
    x=torch.randn(3,12)
    torch.testing.assert_close(model(x),base(x))
    model(x).square().mean().backward()
    assert base.weight.grad is None
    assert model.b.grad is not None and model.b.grad.abs().sum()>0

def test_adapter_checkpoint_roundtrip(tmp_path):
    m=LoRALinear(torch.nn.Linear(12,8,bias=False))
    m.b.data.fill_(.1)
    mods={'layer':m}
    p=tmp_path/'weights.safetensors'
    save_file(adapter_state(mods),str(p))
    m.b.data.zero_()
    restore(mods,p)
    assert torch.allclose(m.b,torch.full_like(m.b,.1))

def test_prompt_and_padding_are_masked():
    x,m,y=collate([{'ids':[1,2,3],'labels':[-100,2,3]},{'ids':[4,5],'labels':[-100,5]}],0)
    assert x.tolist()==[[1,2,3],[4,5,0]]
    assert y.tolist()==[[-100,2,3],[-100,5,-100]]
    assert m.tolist()==[[1,1,1],[1,1,0]]

def test_balanced_selection_includes_india(tmp_path):
    p=tmp_path/'data.jsonl'
    rows=[{'industry':k,'company_id':f'{k}{i}','india':i<3} for k in ('a','b') for i in range(10)]
    p.write_text('\n'.join(json.dumps(r) for r in rows))
    selected=select_class_rows(p,6)
    assert len(selected)==12
    assert sum(r['india'] for r in selected)==4
    assert len({r['company_id'] for r in selected})==12
