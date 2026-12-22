"""GPU continuation on Qwen2.5-1.5B-Instruct using private, verified source data.

Run on a user-authorized CUDA session. The default T4-friendly run is at most
six epochs; task-weighted repetition of authored strategy examples is explicit.
This script does not send records to external inference services or publish a model.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import random
import re
import time
import tempfile
import shutil
import zipfile

MODEL='Qwen/Qwen2.5-1.5B-Instruct'
REVISION='989aa7980e4cf806f80c7fef2b1adb7bc71aa306'
SEED=42
SCHEMA_KEYS=('action','metric','guardrail')

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def load_bundle(archive,dest):
    dest.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(archive) as z:
        expected={'manifest.json','train.jsonl','validation.jsonl','test.jsonl'}
        if set(z.namelist())!=expected:raise ValueError('Unexpected archive contents')
        if sum(x.file_size for x in z.infolist())>50_000_000:raise ValueError('Input archive too large')
        for name in expected:(dest/name).write_bytes(z.read(name))
    manifest=json.loads((dest/'manifest.json').read_text())
    rows={}
    for split in ('train','validation','test'):
        p=dest/(split+'.jsonl')
        if sha(p)!=manifest['splits'][split]['sha256']:raise ValueError('Training bundle checksum mismatch')
        rows[split]=[json.loads(line) for line in p.read_text().splitlines()]
        if len(rows[split])!=manifest['splits'][split]['rows'] or any(r['split']!=split for r in rows[split]):
            raise ValueError('Split row mismatch')
    ids=[{r['id'] for r in rs} for rs in rows.values()]
    groups=[{r['group_id'] for r in rs if r['task']=='industry'} for rs in rows.values()]
    for sets in (ids,groups):
        for i,x in enumerate(sets):
            if any(x&y for y in sets[i+1:]):raise ValueError('Cross-split contamination')
    return rows,manifest

def select(rows,n):
    by=defaultdict(list)
    for r in rows:by[r['industry']].append(r)
    result=[]
    for label,items in sorted(by.items()):
        random.Random(SEED).shuffle(items)
        india=[r for r in items if r['india']]
        other=[r for r in items if not r['india']]
        chosen=india[:max(1,n//3)]+other[:n-min(len(india),max(1,n//3))]
        if len(chosen)<n:
            used={r['id'] for r in chosen}
            chosen += [r for r in items if r['id'] not in used][:n-len(chosen)]
        result+=chosen
    return result

def prepare(rows,tok,per_class,strategy_repeat):
    encoded={};case_rows={}
    for split,rs in rows.items():
        parts=defaultdict(list)
        companies=select([r for r in rs if r['task']=='industry'],per_class if split=='train' else 3)
        strategies=[r for r in rs if r['task']=='strategy']
        for r in [*companies,*strategies]:
            prefix=tok.apply_chat_template(r['messages'][:-1],tokenize=True,add_generation_prompt=True)
            full=tok.apply_chat_template(r['messages'],tokenize=True,add_generation_prompt=False)
            if full[:len(prefix)]!=prefix or len(full)<=len(prefix) or len(full)>512:raise ValueError('Chat boundary/length mismatch: '+r['id'])
            parts[r['task']].append({'input_ids':full,'attention_mask':[1]*len(full),'labels':[-100]*len(prefix)+full[len(prefix):]})
        for r in rs:
            if r['task']!='book':continue
            ids=tok.encode(r['text'],add_special_tokens=False)
            for j in range(0,len(ids),256):
                w=ids[j:j+256]
                if len(w)<32:continue
                parts['book'].append({'input_ids':w,'attention_mask':[1]*len(w),'labels':w})
        encoded[split]=parts
        case_rows[split]={'industry':companies,'strategy':strategies}
    train=[*encoded['train']['book'],*encoded['train']['industry'],*(encoded['train']['strategy']*strategy_repeat)]
    random.Random(SEED).shuffle(train)
    counts={s:{t:len(v) for t,v in parts.items()} for s,parts in encoded.items()}
    counts['train']['strategy_presentations_per_epoch']=len(encoded['train']['strategy'])*strategy_repeat
    counts['train']['total_presentations_per_epoch']=len(train)
    counts['train']['india_company_examples']=sum(r['india'] for r in case_rows['train']['industry'])
    return train,encoded,case_rows,counts

def score_strategy(text,case):
    try: obj=json.loads(text.strip())
    except (ValueError,TypeError):return {'schema':False,'hits':0,'pass':False}
    if not isinstance(obj,dict) or set(obj)!=set(SCHEMA_KEYS) or not all(isinstance(v,str) and len(v.strip())>4 for v in obj.values()):
        return {'schema':False,'hits':0,'pass':False}
    hits=sum(any(term.casefold() in obj[field].casefold() for term in case['rubric'][field]) for field in SCHEMA_KEYS)
    unsupported=bool(re.search(r'\d+\s*%|(?:INR|USD|₹|\$)\s*\d|\b(?:guaranteed|will definitely)\b',' '.join(obj.values()),re.I))
    return {'schema':True,'hits':hits,'pass':hits==3 and not unsupported}

def evaluate_generation(model,tok,cases,torch):
    tok.padding_side='left';model.eval();report={}
    for task,rs in cases.items():
        predictions=[]
        for i in range(0,len(rs),4):
            batch=rs[i:i+4]
            strings=[tok.apply_chat_template(r['messages'][:-1],tokenize=False,add_generation_prompt=True) for r in batch]
            enc=tok(strings,padding=True,return_tensors='pt',add_special_tokens=False).to('cuda')
            with torch.no_grad():
                seq=model.generate(**enc,do_sample=False,use_cache=True,pad_token_id=tok.pad_token_id,max_new_tokens=100 if task=='strategy' else 16)
            outputs=tok.batch_decode(seq[:,enc['input_ids'].shape[1]:],skip_special_tokens=True)
            for r,text in zip(batch,outputs):
                if task=='strategy':predictions.append({'id':r['id'],'response':text[:1500],**score_strategy(text,r)})
                else:predictions.append({'id':r['id'],'industry':r['industry'],'india':r['india'],'response':text[:300],
                                         'correct':text.strip().strip('.').casefold()==r['industry'].casefold()})
        if task=='strategy':report[task]={'rows':len(predictions),'schema_pass':sum(r['schema'] for r in predictions),
             'rubric_pass':sum(r['pass'] for r in predictions),'rubric_rate':sum(r['pass'] for r in predictions)/len(predictions),
             'field_hits':sum(r['hits'] for r in predictions),'field_total':len(predictions)*3,'predictions':predictions}
        else:report[task]={'rows':len(predictions),'correct':sum(r['correct'] for r in predictions),
             'accuracy':sum(r['correct'] for r in predictions)/len(predictions),
             'india_rows':sum(r['india'] for r in predictions),'india_correct':sum(r['india'] and r['correct'] for r in predictions),'predictions':predictions}
    tok.padding_side='right'
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument('bundle',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--epochs',type=int,default=6);p.add_argument('--per-class',type=int,default=100)
    p.add_argument('--strategy-repeat',type=int,default=5);p.add_argument('--resume',default=None)
    a=p.parse_args()
    if not 1<=a.epochs<=12 or not 10<=a.per_class<=1000 or not 1<=a.strategy_repeat<=20:
        raise ValueError('Refusing invalid or excessive run configuration')
    import torch
    import transformers
    from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig,Trainer,TrainingArguments,EarlyStoppingCallback
    from peft import LoraConfig,get_peft_model,prepare_model_for_kbit_training
    from huggingface_hub import HfApi
    if not torch.cuda.is_available():raise RuntimeError('GPU required. Choose T4 GPU runtime and reconnect.')
    torch.manual_seed(SEED)
    if HfApi().model_info(MODEL,revision=REVISION).sha!=REVISION:raise ValueError('Base revision mismatch')
    a.output.mkdir(parents=True,exist_ok=True)
    receipt=a.output/'bundle_receipt.json'
    bundle_hash=sha(a.bundle)
    if receipt.exists():
        prior=json.loads(receipt.read_text())
        if bundle_hash!=prior['bundle_sha256']:raise ValueError('Resume bundle differs')
        if not a.resume:raise ValueError('Choose a fresh output directory or specify --resume')
    elif a.resume:raise ValueError('Resume requires an existing run receipt')
    config={'epochs':a.epochs,'per_class':a.per_class,'strategy_repeat':a.strategy_repeat,
            'model':MODEL,'revision':REVISION,'seed':SEED}
    if receipt.exists() and prior.get('config')!=config:raise ValueError('Resume configuration differs')
    with tempfile.TemporaryDirectory() as temp:
        rows,manifest=load_bundle(a.bundle,Path(temp)/'inputs')
    receipt.write_text(json.dumps({'bundle_sha256':bundle_hash,'manifest':manifest,'config':config},indent=2))
    dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    tok=AutoTokenizer.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False)
    tok.padding_side='right'
    if tok.pad_token_id is None:tok.pad_token=tok.eos_token
    train,encoded,cases,counts=prepare(rows,tok,a.per_class,a.strategy_repeat)
    (a.output/'data_counts.json').write_text(json.dumps(counts,indent=2))
    print('GPU',torch.cuda.get_device_name(0),'DATA',counts,flush=True)
    model=AutoModelForCausalLM.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False,
       device_map={'':0},quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',
       bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=dtype))
    model=prepare_model_for_kbit_training(model,gradient_checkpointing_kwargs={'use_reentrant':False})
    model=get_peft_model(model,LoraConfig(r=16,lora_alpha=32,lora_dropout=.05,
        target_modules=['q_proj','k_proj','v_proj','o_proj','gate_proj','up_proj','down_proj'],task_type='CAUSAL_LM'))
    model.config.use_cache=False
    model.print_trainable_parameters()
    def collate(batch):
        n=max(len(x['input_ids']) for x in batch)
        return {k:torch.tensor([x[k]+[pad]*(n-len(x[k])) for x in batch]) for k,pad in
             [('input_ids',tok.pad_token_id),('attention_mask',0),('labels',-100)]}
    args=TrainingArguments(output_dir=str(a.output/'checkpoints'),num_train_epochs=a.epochs,
        per_device_train_batch_size=2,per_device_eval_batch_size=2,gradient_accumulation_steps=8,
        learning_rate=1.5e-4,lr_scheduler_type='cosine',warmup_ratio=.04,
        bf16=dtype==torch.bfloat16,fp16=dtype==torch.float16,
        gradient_checkpointing=True,gradient_checkpointing_kwargs={'use_reentrant':False},
        eval_strategy='epoch',save_strategy='epoch',save_total_limit=2,
        load_best_model_at_end=True,metric_for_best_model='eval_strategy_loss',greater_is_better=False,
        logging_steps=10,report_to='none',seed=SEED,optim='paged_adamw_8bit',
        max_grad_norm=.3,remove_unused_columns=False,label_names=['labels'])
    class StrategyEarlyStopping(EarlyStoppingCallback):
        def on_evaluate(self,args,state,control,metrics,**kwargs):
            if 'eval_strategy_loss' in metrics and state.global_step:
                return super().on_evaluate(args,state,control,metrics,**kwargs)
    trainer=Trainer(model=model,args=args,train_dataset=train,eval_dataset=dict(encoded['validation']),data_collator=collate,
        callbacks=[StrategyEarlyStopping(early_stopping_patience=2,early_stopping_threshold=.002)])
    start=time.monotonic()
    baseline_val=trainer.evaluate()
    trainer.train(resume_from_checkpoint=a.resume)
    adapter=a.output/'adapter';trainer.save_model(str(adapter));tok.save_pretrained(str(adapter))
    trainer.save_state()
    shutil.copyfile(Path(args.output_dir)/"trainer_state.json",a.output/"trainer_state.json")
    model.gradient_checkpointing_disable()
    # Disable adapter on the selected checkpoint to compare same quantized
    # base, avoiding touching test cases before validation-based selection.
    with model.disable_adapter():
        baseline_test_loss=trainer.evaluate(eval_dataset=dict(encoded['test']),metric_key_prefix='test')
        baseline=evaluate_generation(model,tok,cases['test'],torch)
    after_test_loss=trainer.evaluate(eval_dataset=dict(encoded['test']),metric_key_prefix='test')
    after=evaluate_generation(model,tok,cases['test'],torch)
    metrics={'model':MODEL,'revision':REVISION,'gpu':torch.cuda.get_device_name(0),'dtype':str(dtype),
       'epoch_cap':a.epochs,'completed_epoch':trainer.state.epoch,'global_steps':trainer.state.global_step,
       'best_checkpoint':trainer.state.best_model_checkpoint,'best_validation_strategy_loss':trainer.state.best_metric,
       'trainable_parameters':sum(p.numel() for p in model.parameters() if p.requires_grad),
       'counts':counts,'baseline_validation':baseline_val,'history':trainer.state.log_history,
       'baseline_test_loss':baseline_test_loss,'adapter_test_loss':after_test_loss,
       'baseline_generation':baseline,'adapter_generation':after,'seconds':round(time.monotonic()-start,2),
       'torch_version':torch.__version__,'transformers_version':transformers.__version__,
       'production_approved':False,'limitations':['Synthetic source-grounded strategy exercises, lexical rubric proxy.',
               'Strategy examples are repeated deliberately; unique dataset counts are separate.',
               'No independent founder advice accuracy or production approval.']}
    (a.output/'metrics.json').write_text(json.dumps(metrics,indent=2,default=str))
    result=a.output/'BizPilot_Qwen_1.5B_GPU_Result.zip'
    with zipfile.ZipFile(result,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for f in adapter.rglob('*'):
            if f.is_file():z.write(f,f.relative_to(a.output))
        for f in ('metrics.json','data_counts.json','bundle_receipt.json','trainer_state.json'):
            if (a.output/f).exists():z.write(a.output/f,f)
    with zipfile.ZipFile(result) as z:
        if z.testzip() is not None:raise RuntimeError('Output ZIP validation failed')
    print('RESULT',result,flush=True)

if __name__=='__main__':main()
