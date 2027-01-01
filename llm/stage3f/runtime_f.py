"""Colab hardware preflight. No V4 model weights, optimizer, or training."""
import importlib.metadata,importlib.util
from pathlib import Path
from adjudication import LocalJudge,MODEL
from admission import require
class PinnedJudge(LocalJudge):
    def __init__(self,revision):
        import re,torch,transformers
        from transformers import AutoTokenizer,AutoModelForCausalLM
        require(torch.cuda.is_available(),"Use free T4 GPU runtime")
        require(bool(re.fullmatch(r"[a-f0-9]{40}",revision)),"invalid pinned judge revision")
        self.torch=torch
        self.tok=AutoTokenizer.from_pretrained(MODEL,revision=revision,trust_remote_code=False)
        self.tok.padding_side="left"
        if self.tok.pad_token_id is None:self.tok.pad_token=self.tok.eos_token
        self.model=AutoModelForCausalLM.from_pretrained(MODEL,revision=revision,torch_dtype=torch.float16,trust_remote_code=False).to("cuda").eval()
        self.identity={"model":MODEL,"revision":revision,"torch":str(torch.__version__),"transformers":transformers.__version__,"dtype":"float16","max_input":1536,"max_output":256,"decode":"greedy"}
def hardware_probe():
    import torch
    require(torch.cuda.is_available(),"GPU runtime required")
    props=torch.cuda.get_device_properties(0)
    result={"status":"gpu_observed","gpu":props.name,"vram_gib":round(props.total_memory/2**30,2),"compute_capability":list(torch.cuda.get_device_capability()),"torch":str(torch.__version__),"cuda_runtime":torch.version.cuda,"nf4_forward_backward_pass":False,"bnb_status":"not_installed","note":"No V4 weights or optimizer loaded. NF4 disposable preflight is deferred until approved dataset."}
    if importlib.util.find_spec("bitsandbytes"):
        try:
            import bitsandbytes as bnb
            result["bnb_version"]=importlib.metadata.version("bitsandbytes")
            # This is a synthetic quantization/dequantization check only, no training.
            x=torch.randn(64,64,device="cuda",dtype=torch.float16)
            q,state=bnb.functional.quantize_4bit(x,quant_type="nf4")
            y=bnb.functional.dequantize_4bit(q,state)
            require(y.shape==x.shape and bool(torch.isfinite(y).all()),"NF4 invalid output")
            result["bnb_status"]="nf4_quant_dequant_pass_only"
            del x,q,state,y
        except Exception as exc:result.update(bnb_status="unavailable_or_incompatible",bnb_error_type=type(exc).__name__)
    return result
