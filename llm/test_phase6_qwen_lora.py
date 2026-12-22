"""Optional local model-architecture logic tests; no external model or data."""
import importlib.util
import unittest
HAS_DEPS=all(importlib.util.find_spec(x) is not None for x in ('torch','transformers','safetensors'))
if HAS_DEPS:
    import torch
    from transformers import Qwen2Config,Qwen2ForCausalLM
    from phase6_qwen_lora import inject,capture,suffix,loss,collate

@unittest.skipUnless(HAS_DEPS,'Optional CPU training dependencies not installed')
class TestFrozenCache(unittest.TestCase):
    def test_cache_equivalence_gradient_and_padding(self):
        torch.manual_seed(0)
        model=Qwen2ForCausalLM(Qwen2Config(vocab_size=128,hidden_size=64,
            intermediate_size=96,num_hidden_layers=3,num_attention_heads=4,
            num_key_value_heads=2,max_position_embeddings=256,attention_dropout=0.0))
        model.eval()
        start,mods=inject(model,layers=1)
        x,m,y=collate([{'ids':[1,2,3,4],'labels':[-100,2,3,4]},
                       {'ids':[1,4,3],'labels':[-100,4,3]}],0,torch.device('cpu'))
        cached=capture(model,start,x,m,verify=True)
        cached.update(labels=y,task='book')
        with torch.no_grad():
            ordinary=model.model(input_ids=x,attention_mask=m,use_cache=False).last_hidden_state
            torch.testing.assert_close(suffix(model,start,cached)[m.bool()],ordinary[m.bool()])
        value,n=loss(model,start,cached,epoch=1)
        self.assertGreater(n,0)
        value.backward()
        self.assertTrue(any(m.b.grad is not None and m.b.grad.abs().sum()>0 for m in mods.values()))
        self.assertTrue(all(p.grad is None for p in model.parameters() if not p.requires_grad))
