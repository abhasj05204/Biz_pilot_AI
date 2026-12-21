"""Evaluate adapter on the same 60 validation rows as the original baseline."""
import argparse
import hashlib
import json
from pathlib import Path
from score_finance import score

def main():
    p=argparse.ArgumentParser()
    p.add_argument('dataset',type=Path)
    p.add_argument('adapter',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import PeftModel
    model_id='Qwen/Qwen2.5-1.5B-Instruct'
    revision='989aa7980e4cf806f80c7fef2b1adb7bc71aa306'
    raw=a.dataset.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if digest!='50d2264bd721af1c2cf5c457d396a089f57fd5288bd93a0d4cf89a42a3d1e149':
        raise ValueError('Validation dataset differs from baseline')
    rows=[json.loads(x) for x in raw.splitlines()][:60]
    tok=AutoTokenizer.from_pretrained(model_id,revision=revision,trust_remote_code=False)
    base=AutoModelForCausalLM.from_pretrained(model_id,revision=revision,torch_dtype=torch.float16,trust_remote_code=False).to('cuda')
    model=PeftModel.from_pretrained(base,str(a.adapter)).eval()
    predictions=[]
    with torch.inference_mode():
        for row in rows:
            prompt=tok.apply_chat_template(row['messages'][:-1],tokenize=False,add_generation_prompt=True)
            inputs=tok(prompt,return_tensors='pt',add_special_tokens=False).to('cuda')
            out=model.generate(**inputs,max_new_tokens=160,do_sample=False,pad_token_id=tok.eos_token_id)
            predictions.append(tok.decode(out[0,inputs.input_ids.shape[1]:],skip_special_tokens=True))
    result={'model':model_id,'revision':revision,'dataset_sha256':digest,'gpu':torch.cuda.get_device_name(0),'metrics':score(rows,predictions),'predictions':predictions}
    with a.output.open('x') as f:
        json.dump(result,f,indent=2)
    print(json.dumps(result['metrics'],indent=2))

if __name__=='__main__':
    main()
