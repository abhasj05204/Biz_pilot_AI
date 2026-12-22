"""Read-only Qwen 1.5B baseline/adapter comparison, on a user-owned GPU."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import tempfile
import time
import zipfile

from phase7_intelligence_cases import (cases, audit, canonical, strict_load,
                                        valid_contract, score, MONEY_FIELDS)
from phase7_challenge_cases import challenge_cases, audit_challenge

MODEL = 'Qwen/Qwen2.5-1.5B-Instruct'
REVISION = '989aa7980e4cf806f80c7fef2b1adb7bc71aa306'
ZIP_SHA256 = '61c5f493af54828002c5b0e56a3180d1f1b28768f9a08f9e9448ff2493996009'
WEIGHTS_SHA256 = 'b9d4dba0a8f19cf3a2061c21c2a0b0a26e2e15a85fac90c873136bbb6ea60c2e'
WEIGHTS_SIZE = 73911112


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def unpack_verified_adapter(archive, target):
    """Only the verified owner's archive; never deserialize training_args.bin."""
    if not archive.is_file() or archive.stat().st_size > 256*1024*1024 or digest(archive) != ZIP_SHA256:
        raise ValueError('Expected exact verified Phase 6 result ZIP')
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        if len(set(names)) != len(names):
            raise ValueError('Duplicate archive names')
        config_name = 'adapter/adapter_config.json'
        weights_name = 'adapter/adapter_model.safetensors'
        if z.getinfo(config_name).file_size > 64*1024 or z.getinfo(weights_name).file_size != WEIGHTS_SIZE:
            raise ValueError('Adapter file size mismatch')
        config = z.read(config_name)
        obj = strict_load(config)
        if (obj.get('base_model_name_or_path') != MODEL or obj.get('peft_type') != 'LORA'
                or obj.get('r') != 16 or obj.get('task_type') != 'CAUSAL_LM'):
            raise ValueError('Adapter configuration mismatch')
        target.mkdir(parents=True, exist_ok=False)
        (target/'adapter_config.json').write_bytes(config)
        weights = target/'adapter_model.safetensors'
        with z.open(weights_name) as src, weights.open('xb') as dst:
            for piece in iter(lambda:src.read(1024*1024), b''):
                dst.write(piece)
        if digest(weights) != WEIGHTS_SHA256:
            raise ValueError('Adapter tensor checksum mismatch')


def cohorts():
    original = list(cases())
    audit(original)
    challenge = challenge_cases()
    audit_challenge(challenge)
    result = {'devtest': [r for r in original if r['split']=='devtest'],
              'challenge': challenge}
    assert all(r['approved_for_training'] is False for rows in result.values() for r in rows)
    return result


def normalized_response(raw):
    """Only contract-valid responses; decimal string formatting is not correctness."""
    try:
        obj = strict_load(raw)
        if not valid_contract(obj):
            return None
        t, args = obj['tool'], obj['arguments']
        if t in ('financials/project','financials/scenarios'):
            f = args if t=='financials/project' else args['base']
            for field in MONEY_FIELDS | {'monthly_growth'}:
                f[field] = format(Decimal(f[field]).normalize(), 'f')
            if t=='financials/scenarios':
                for field in ('downside_sales_factor','upside_sales_factor'):
                    args[field] = format(Decimal(args[field]).normalize(), 'f')
        return obj
    except (ValueError, TypeError, RecursionError):
        return None


def semantic_matches(rows, predictions):
    if len(rows) != len({r['id'] for r in rows}) or set(predictions) != {r['id'] for r in rows}:
        raise ValueError('Nonunique evaluation IDs or missing predictions')
    matches = {}
    for r in rows:
        expected = normalized_response(r['messages'][-1]['content'])
        if expected is None:
            raise ValueError('Invalid evaluation reference label')
        matches[r['id']] = normalized_response(predictions[r['id']]) == expected
    return matches


def report(rows, baseline, adapter):
    before, after = semantic_matches(rows,baseline), semantic_matches(rows,adapter)
    b, a = score(rows,baseline), score(rows,adapter)
    for target, matches in ((b,before),(a,after)):
        by = defaultdict(Counter)
        for row in rows:
            for bucket in ('overall',row['task']):
                by[bucket].update(total=1, correct=int(matches[row['id']]))
        for bucket, c in by.items():
            target[bucket]['semantic_exact'] = c['correct']
            target[bucket]['semantic_exact_rate'] = c['correct']/c['total']
    change = Counter()
    detail = defaultdict(Counter)
    for r in rows:
        key = ('both_correct' if before[r['id']] and after[r['id']] else
               'regression' if before[r['id']] else 'improvement' if after[r['id']] else 'both_incorrect')
        change[key] += 1
        detail[r['task']][key] += 1
    keys = ('both_correct','regression','improvement','both_incorrect')
    return {'baseline':b, 'prior_adapter':a, 'paired_changes':{k:change[k] for k in keys},
            'per_task_paired_changes':{task:{k:c[k] for k in keys} for task,c in detail.items()}}


def generate_batch(model, tokenizer, rows, torch, batch_size):
    predictions = {}
    for start in range(0,len(rows),batch_size):
        batch = rows[start:start+batch_size]
        # Never include assistant labels or any training rows in model inputs.
        prompts = [tokenizer.apply_chat_template(r['messages'][:-1], tokenize=False,
                   add_generation_prompt=True) for r in batch]
        inputs = tokenizer(prompts,padding=True,return_tensors='pt',add_special_tokens=False).to('cuda')
        if inputs['input_ids'].shape[1] > 2048:
            raise ValueError('Prompt exceeded evaluation length; do not silently truncate')
        with torch.inference_mode():
            seq = model.generate(**inputs, max_new_tokens=192, do_sample=False,
                                 use_cache=True, pad_token_id=tokenizer.pad_token_id)
        outputs = tokenizer.batch_decode(seq[:,inputs['input_ids'].shape[1]:],skip_special_tokens=True)
        predictions.update({r['id']:text for r,text in zip(batch,outputs)})
        print(f'Evaluated {min(start+batch_size,len(rows))}/{len(rows)}',flush=True)
    return predictions


def run(archive, output, batch_size=4):
    if not 1 <= batch_size <= 8:
        raise ValueError('Unsupported batch size')
    if output.exists():
        raise ValueError('Choose a fresh output file')
    import torch
    import transformers
    import peft
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    if not torch.cuda.is_available():
        raise RuntimeError('Select a CUDA runtime; CPU mode is not supported')
    torch.manual_seed(42)
    started = time.monotonic()
    data = cohorts()
    with tempfile.TemporaryDirectory() as temp:
        adapter = Path(temp)/'adapter'
        unpack_verified_adapter(archive,adapter)
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        tokenizer = AutoTokenizer.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False)
        tokenizer.padding_side = 'left'
        if tokenizer.pad_token_id is None:
            tokenizer.pad_token = tokenizer.eos_token
        model = AutoModelForCausalLM.from_pretrained(MODEL,revision=REVISION,
            trust_remote_code=False,use_safetensors=True,device_map={'':0},
            quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',
                bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=dtype))
        model=peft.PeftModel.from_pretrained(model,str(adapter),is_trainable=False)
        model.eval()
        with model.disable_adapter():
            base = {name:generate_batch(model,tokenizer,rows,torch,batch_size)
                    for name,rows in data.items()}
        adapted = {name:generate_batch(model,tokenizer,rows,torch,batch_size)
                   for name,rows in data.items()}
    result = {'model':MODEL,'revision':REVISION,'prior_result_sha256':ZIP_SHA256,
              'weights_sha256':WEIGHTS_SHA256,'gpu':torch.cuda.get_device_name(0),
              'dtype':str(dtype),'torch':torch.__version__,'transformers':transformers.__version__,
              'peft':peft.__version__,'seconds':round(time.monotonic()-started,2),
              'decoding':{'batch_size':batch_size,'greedy':True,'max_new_tokens':192},
              'cohorts':{name:{'rows':len(rows),
                  'sha256':hashlib.sha256(canonical(rows).encode()).hexdigest(),
                  **report(rows,base[name],adapted[name]),
                  'predictions':{'base':base[name],'adapter':adapted[name]}} for name,rows in data.items()},
              'production_approved':False,'training_performed':False,
              'limitations':['Devtest and separately written challenge cases remain developer-authored, not independent gold.',
                             'Exact action contracts and decimal-equivalent arguments are not general business advice accuracy.',
                             'Observed generated responses are not GPU attestation. No training or model release.']}
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x') as f:
        json.dump(result,f,indent=2,ensure_ascii=False,allow_nan=False)
    print('RESULT',output,flush=True)
    for name,c in result['cohorts'].items():
        print(name,'base',c['baseline']['overall']['semantic_exact'],'adapter',
              c['prior_adapter']['overall']['semantic_exact'],'/',c['rows'],flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('archive',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--batch-size',type=int,default=4)
    a=p.parse_args()
    run(a.archive,a.output,a.batch_size)
