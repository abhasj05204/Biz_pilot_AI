"""Run a bounded GPU baseline; no training or external API keys."""
import argparse
import hashlib
import json
from pathlib import Path
from score_finance import score

def main():
    p=argparse.ArgumentParser()
    p.add_argument('dataset',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--revision',required=True)
    p.add_argument('--limit',type=int,default=60)
    a=p.parse_args()
    import re
    if not re.fullmatch('[0-9a-f]{40}',a.revision) or a.limit<1:
        p.error('Provide an immutable 40-character model revision and positive limit')
    if a.output.exists():
        p.error('Output already exists')
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA GPU required')
    model_id='Qwen/Qwen2.5-1.5B-Instruct'
    raw=a.dataset.read_bytes()
    rows=[json.loads(line) for line in raw.splitlines()][:a.limit]
    if not rows or any(r['split']!='validation' for r in rows):
        raise ValueError('Use validation split only for development')
    tokenizer=AutoTokenizer.from_pretrained(model_id,revision=a.revision,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(model_id,revision=a.revision,torch_dtype=torch.float16,trust_remote_code=False).to('cuda').eval()
    predictions=[]
    with torch.inference_mode():
        for row in rows:
            prompt=tokenizer.apply_chat_template(row['messages'][:-1],tokenize=False,add_generation_prompt=True)
            inputs=tokenizer(prompt,return_tensors='pt',add_special_tokens=False).to('cuda')
            output=model.generate(**inputs,max_new_tokens=160,do_sample=False,pad_token_id=tokenizer.eos_token_id)
            predictions.append(tokenizer.decode(output[0,inputs.input_ids.shape[1]:],skip_special_tokens=True))
    result={'model':model_id,'revision':a.revision,'dataset_sha256':hashlib.sha256(raw).hexdigest(),'gpu':torch.cuda.get_device_name(0),'torch':torch.__version__,'transformers':transformers.__version__,'limit':a.limit,'metrics':score(rows,predictions),'predictions':predictions}
    with a.output.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2)
    print(json.dumps(result['metrics'],indent=2))

if __name__=='__main__':
    main()
