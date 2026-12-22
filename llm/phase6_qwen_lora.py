"""Actual CPU-efficient LoRA training on pinned Qwen2.5-0.5B-Instruct.

Frozen prefix activations are cached before every trainable layer. A runtime
equivalence check verifies the cached and ordinary forward paths match. The
selected checkpoint uses validation only; disjoint test cases are generated
after selection. The model is an experimental advisor, not production advice.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import random
import time

import torch
from torch import nn
from torch.nn import functional as F
from safetensors.torch import load_file,save_file
from transformers import AutoModelForCausalLM,AutoTokenizer
import transformers

from phase5_cpu_lora import LoRALinear, adapter_state, restore, select_class_rows, prompt
from phase6_strategy_cases import cases as strategy_cases, score_strategy

MODEL_ID='Qwen/Qwen2.5-0.5B-Instruct'
REVISION='7ae557604adf67be50417f59c2c2f167def9a775'
MODEL_SHA='fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe'
BOOK_SHA='7de38bbf286b480a3c5fe36a05c76a7fb6d82d07ec523b39681bc30dc591fb93'
DOI='https://doi.org/10.1007/978-3-030-78935-0'
SEED=207
LAYERS=6
BATCH={'book':4,'industry':8,'strategy':6}
TRAIN_LR=2e-4

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def write(path,value):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n')
    tmp.replace(path)

def inject(model, layers=LAYERS):
    if model.config.model_type!='qwen2' or not 1<=layers<=len(model.model.layers):
        raise ValueError('Unexpected architecture or adapter layers')
    for p in model.parameters():p.requires_grad_(False)
    start=len(model.model.layers)-layers
    mods={}
    for i in range(start,len(model.model.layers)):
        layer=model.model.layers[i]
        for parent_name, names in [('self_attn',('q_proj','v_proj','o_proj')),('mlp',('down_proj',))]:
            parent=getattr(layer,parent_name)
            for name in names:
                mod=LoRALinear(getattr(parent,name))
                setattr(parent,name,mod)
                mods[f'model.layers.{i}.{parent_name}.{name}']=mod
    return start,mods

def tokenize_chat(tok,messages,task,uid):
    pre=tok.apply_chat_template(messages[:-1],tokenize=True,add_generation_prompt=True)
    full=tok.apply_chat_template(messages,tokenize=True,add_generation_prompt=False)
    if full[:len(pre)]!=pre or len(full)<=len(pre) or len(full)>320:
        raise ValueError(f'Invalid token boundary/length for {uid}: {len(full)}')
    return {'id':uid,'task':task,'ids':full,'labels':[-100]*len(pre)+full[len(pre):]}

def prepare(tok,industry_dir,corpus_dir,out):
    data={s:[] for s in ('train','validation','test')}
    book_docs=json.loads((corpus_dir/'manifest.json').read_text())['documents']
    book=sorted([d for d in book_docs if d['license']=='CC-BY-4.0' and d['url']==DOI
         and d['source_sha256']==BOOK_SHA and d['approved_for_use']],key=lambda d:d['page'])
    if len(book)!=72:raise ValueError('Exact verified 72-page author prose source required')
    book_receipts=[]
    for idx,d in enumerate(book):
        block=idx//6
        split='validation' if block in (2,8) else 'test' if block in (5,10) else 'train'
        p=corpus_dir/d['path']
        if sha(p)!=d['sha256']:raise ValueError('Book page changed')
        ids=tok.encode(p.read_text(encoding='utf8'),add_special_tokens=False)
        windows=[ids[j:j+96] for j in range(0,len(ids),96) if len(ids[j:j+96])>=32]
        if not windows:raise ValueError('No usable page text')
        chosen=random.Random(SEED+d['page']).sample(list(enumerate(windows)),min(2 if split=='train' else 1,len(windows)))
        for j,w in chosen:data[split].append({'id':f"{d['source_id']}:{j}",'task':'book','ids':w,'labels':w})
        book_receipts.append({'source_id':d['source_id'],'page':d['page'],'split':split,'sha256':d['sha256'],'window_indices':[j for j,_ in chosen]})
    audit=json.loads((industry_dir/'dataset_audit.json').read_text())
    labels=audit['labels']; industry={}
    for s,n in [('train',12),('validation',3),('test',3)]:
        path=industry_dir/f'{s}.jsonl'
        if sha(path)!=audit['split'][s]['sha256']:raise ValueError('Company data changed')
        industry[s]=select_class_rows(path,n)
        for r in industry[s]:
            messages=prompt(r,labels)+[{'role':'assistant','content':r['industry']}]
            data[s].append(tokenize_chat(tok,messages,'industry',r['company_id']))
    strategy={s:[] for s in data}
    for r in strategy_cases():
        strategy[r['split']].append(r)
        data[r['split']].append(tokenize_chat(tok,r['messages'],'strategy',r['id']))
    for i,a in enumerate(data):
        for b in list(data)[i+1:]:
            if set(x['id'] for x in data[a])&set(x['id'] for x in data[b]):raise ValueError('Source overlap')
    receipt={'model_id':MODEL_ID,'revision':REVISION,'model_license':'Apache-2.0',
      'book_attribution':{'title':'Entrepreneurial Strategy: Starting, Managing, and Scaling New Ventures (2021)',
         'authors':'Dean A. Shepherd and Holger Patzelt','publisher':'Palgrave Macmillan','doi':DOI,
         'license':'https://creativecommons.org/licenses/by/4.0/','changes':'Selected, tokenized author prose pages; sampled disjoint windows, no third-party figures, interviews, or references. No endorsement.'},
      'book_pages':book_receipts,'company_source':'Wikidata CC0; only Phase 5 validated group-disjoint partitions',
      'company_split_sha256':{s:audit['split'][s]['sha256'] for s in data},
      'company_samples':{s:[{'company_id':r['company_id'],'india':r['india'],'industry':r['industry'],'source_url':r['source_url']} for r in rs] for s,rs in industry.items()},
      'strategy_source':'Original hypothetical scenario exercises grounded in reviewed BizPilot knowledge notes; not real founder observations or verified outcomes.',
      'strategy_sha256':sha(Path(__file__).with_name('phase6_strategy_cases.py')),
      'counts':{s:{'examples':len(rs),'task_examples':dict(Counter(r['task'] for r in rs)),
                     'target_tokens':sum(sum(t!=-100 for t in r['labels'][1:]) for r in rs),
                     'india_company_examples':sum(r['india'] for r in industry[s])} for s,rs in data.items()},
      'book_training_target_sampling':'Each epoch uses one of three target token offsets, rotating by epoch; full context is retained. All positions evaluated for validation/test.',
      'privacy':'Local private training only; no restricted books, market claims, private provider uploads, or production approval.'}
    write(out/'training_receipt.json',receipt)
    return data,industry,strategy,labels,receipt

def collate(rows,pad,device):
    n=max(len(r['ids']) for r in rows)
    x=torch.tensor([r['ids']+[pad]*(n-len(r['ids'])) for r in rows],device=device)
    m=torch.tensor([[1]*len(r['ids'])+[0]*(n-len(r['ids'])) for r in rows],device=device)
    y=torch.tensor([r['labels']+[-100]*(n-len(r['labels'])) for r in rows],device=device)
    return x,m,y

def capture(model,start,x,mask,verify=False):
    # One complete no-grad forward per batch; never interrupt the decorated
    # Transformers forward. Take a snapshot of the actual suffix input.
    cache={}
    def hook(module,args,kwargs):
        hidden=args[0] if args else kwargs['hidden_states']
        cache['hidden']=hidden.detach().clone()
        cache['kwargs']={k:v for k,v in kwargs.items() if k!='hidden_states'}
    h=model.model.layers[start].register_forward_pre_hook(hook,with_kwargs=True)
    try:
        with torch.no_grad():
            direct=model.model(input_ids=x,attention_mask=mask,use_cache=False,return_dict=True).last_hidden_state
    finally:h.remove()
    if not cache:raise RuntimeError('Frozen prefix hook not reached')
    if verify:
        with torch.no_grad():
            cached=suffix(model,start,cache)
            error=(direct.float()-cached.float()).abs().max().item()
            # Compare only real tokens. Padding is never in the objective.
            real=mask.bool()
            visible_error=(direct[real].float()-cached[real].float()).abs().max().item()
            if not torch.allclose(direct[real],cached[real],atol=1e-3,rtol=1e-3):
                raise RuntimeError(f'Cached prefix mismatch on actual tokens: {visible_error}')
            print('CACHE_EQUIVALENCE_MAX_ABS_ERROR',error,'REAL_TOKEN_ERROR',visible_error,flush=True)
    return cache

def suffix(model,start,cache):
    hidden=cache['hidden']
    for layer in model.model.layers[start:]:
        hidden=layer(hidden,**cache['kwargs'])
    return model.model.norm(hidden)

def make_batches(model,start,rows,pad,device,check=False):
    batch_list=[];model.eval()
    for task in BATCH:
        rs=sorted([r for r in rows if r['task']==task],key=lambda r:(len(r['ids']),r['id']))
        for j in range(0,len(rs),BATCH[task]):
            x,m,y=collate(rs[j:j+BATCH[task]],pad,device)
            cache=capture(model,start,x,m,verify=check and j==0)
            cache.update(task=task,labels=y)
            batch_list.append(cache)
    return batch_list

def loss(model,start,cache,epoch=None):
    h=suffix(model,start,cache)[:,:-1,:]
    y=cache['labels'][:,1:]
    valid=y!=-100
    if epoch is not None and cache['task']=='book':
        offsets=torch.arange(y.shape[1],device=y.device)
        valid=valid&(offsets[None,:]%3==(epoch-1)%3)
    target=y[valid]
    if not target.numel():raise ValueError('Empty target selection')
    # Project only actual target positions; avoids full prompt-vocabulary tensor.
    logits=model.lm_head(h[valid]).float()
    return F.cross_entropy(logits,target),int(target.numel())

def evaluate_loss(model,start,batches):
    model.eval();totals=defaultdict(float);counts=Counter()
    with torch.no_grad():
        for batch in batches:
            value,n=loss(model,start,batch)
            task=batch['task'];totals[task]+=float(value)*n;counts[task]+=n
    return {t:dict(loss=totals[t]/counts[t],perplexity=math.exp(min(30,totals[t]/counts[t])),target_tokens=counts[t]) for t in sorted(counts)}

def gen(model,tok,messages,max_tokens,device,batch=4):
    model.eval();tok.padding_side='left';result=[]
    for i in range(0,len(messages),batch):
        strings=[tok.apply_chat_template(m,tokenize=False,add_generation_prompt=True) for m in messages[i:i+batch]]
        enc=tok(strings,padding=True,return_tensors='pt',add_special_tokens=False).to(device)
        with torch.no_grad():
            seq=model.generate(**enc,do_sample=False,use_cache=True,max_new_tokens=max_tokens,pad_token_id=tok.pad_token_id)
        result.extend(tok.batch_decode(seq[:,enc['input_ids'].shape[1]:],skip_special_tokens=True))
    return result

def eval_generation(model,tok,industry,strategy,labels,device):
    output=gen(model,tok,[prompt(r,labels) for r in industry],16,device,batch=6)
    pred=[dict(company_id=r['company_id'],india=r['india'],expected=r['industry'],
               prediction=p[:300],correct=p.strip().strip('.').casefold()==r['industry'].casefold())
          for r,p in zip(industry,output)]
    responses=gen(model,tok,[r['messages'][:-1] for r in strategy],100,device,batch=4)
    ratings=[{'id':r['id'],'topic':r['topic'],'response':p[:1500],**score_strategy(p,r)} for r,p in zip(strategy,responses)]
    return {'industry':{'rows':len(pred),'correct':sum(r['correct'] for r in pred),
         'accuracy':sum(r['correct'] for r in pred)/len(pred),
         'india_rows':sum(r['india'] for r in pred),'india_correct':sum(r['india'] and r['correct'] for r in pred),'predictions':pred},
        'strategy':{'rows':len(ratings),'schema_pass_count':sum(r['schema'] for r in ratings),
           'all_rubric_pass_count':sum(r['rubric_pass'] for r in ratings),
           'rubric_pass_rate':sum(r['rubric_pass'] for r in ratings)/len(ratings),
           'field_hits':sum(r['rubric_hits'] for r in ratings),'field_total':3*len(ratings),
           'predictions':ratings,'evaluation_note':'Original hypothetical scenarios; lexical field rubric + strict JSON + unsupported-number/guarantee proxy, not human-reviewed business decision accuracy.'}}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('base',type=Path);p.add_argument('industry',type=Path);p.add_argument('corpus',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--epochs',type=int,default=6);p.add_argument('--threads',type=int,default=6)
    p.add_argument('--patience',type=int,default=2);p.add_argument('--device',choices=['cpu','cuda'],default='cpu')
    a=p.parse_args()
    if not 1<=a.epochs<=12 or not 1<=a.patience<=4:raise ValueError('Invalid epoch/patience')
    a.output.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(a.threads);torch.set_num_interop_threads(1);torch.manual_seed(SEED)
    device=torch.device(a.device)
    if a.device=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA unavailable')
    base=json.loads((a.base/'source.json').read_text())
    if base['model_id']!=MODEL_ID or base['revision']!=REVISION or base['license']!='apache-2.0' or base['files']['model.safetensors']!=MODEL_SHA:
        raise ValueError('Unreviewed model receipt')
    for name,digest in base['files'].items():
        if sha(a.base/name)!=digest:raise ValueError('Base file hash mismatch')
    dtype=torch.bfloat16 if a.device=='cuda' or getattr(torch.cpu,'_is_avx512_bf16_supported',lambda:False)() else torch.float32
    tok=AutoTokenizer.from_pretrained(a.base,local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(a.base,local_files_only=True,trust_remote_code=False,dtype=dtype).to(device)
    if model.config.attention_dropout!=0:raise ValueError('Frozen prefix caching requires dropout-free base')
    model.config.use_cache=False
    start,mods=inject(model)
    data,industry,strategy,labels,receipt=prepare(tok,a.industry,a.corpus,a.output)
    trainable=[p for p in model.parameters() if p.requires_grad]
    print('DATA',receipt['counts'],'TRAINABLE',sum(p.numel() for p in trainable),'DTYPE',dtype,flush=True)
    started=time.monotonic()
    train_batches=make_batches(model,start,data['train'],tok.pad_token_id,device,check=True)
    val_batches=make_batches(model,start,data['validation'],tok.pad_token_id,device)
    print('CACHE_READY',len(train_batches),len(val_batches),'seconds',round(time.monotonic()-started,1),flush=True)
    # Initial zero B adapter is identical to frozen base.
    baseline=evaluate_loss(model,start,val_batches)
    print('BASELINE_VALIDATION',baseline,flush=True)
    optimizer=torch.optim.AdamW(trainable,lr=TRAIN_LR,weight_decay=0)
    history=[];best=float('inf');best_epoch=None;bad=0;steps=0
    for epoch in range(1,a.epochs+1):
        # Qwen attention dropout is zero; keep frozen layers in eval behavior.
        model.eval()
        order=list(range(len(train_batches)));random.Random(SEED+epoch).shuffle(order)
        totals=defaultdict(float);counts=Counter()
        for i in order:
            batch=train_batches[i];task=batch['task']
            optimizer.zero_grad(set_to_none=True)
            value,n=loss(model,start,batch,epoch)
            if not torch.isfinite(value):raise RuntimeError('Nonfinite training loss')
            value.backward();torch.nn.utils.clip_grad_norm_(trainable,1.0);optimizer.step()
            totals[task]+=float(value.detach())*n;counts[task]+=n;steps+=1
            if steps%10==0:print('STEP',epoch,steps,task,round(value.item(),4),'seconds',round(time.monotonic()-started,1),flush=True)
        val=evaluate_loss(model,start,val_batches)
        score=sum(x['loss'] for x in val.values())/len(val)
        entry=dict(epoch=epoch,optimizer_steps=steps,training_loss={t:totals[t]/counts[t] for t in counts},
                   training_target_tokens=dict(counts),validation=val,selection_loss=score)
        history.append(entry);print('EPOCH',json.dumps(entry),flush=True)
        if score<best-.002:
            best=score;best_epoch=epoch;bad=0
            save_file(adapter_state(mods),str(a.output/'adapter.safetensors'))
        else:bad+=1
        write(a.output/'progress.json',{'history':history,'best_epoch':best_epoch,'stale_epochs':bad})
        if bad>=a.patience:break
    del train_batches,val_batches
    restore(mods,a.output/'adapter.safetensors')
    test_batches=make_batches(model,start,data['test'],tok.pad_token_id,device)
    for mod in mods.values():mod.enabled=False
    before_loss=evaluate_loss(model,start,test_batches)
    print('EVAL_BASELINE_LOSS',before_loss,flush=True)
    before_gen=eval_generation(model,tok,industry['test'],strategy['test'],labels,device)
    print('EVAL_BASELINE_GENERATION',{k:{x:y for x,y in v.items() if x!='predictions'} for k,v in before_gen.items()},flush=True)
    for mod in mods.values():mod.enabled=True
    after_loss=evaluate_loss(model,start,test_batches)
    print('EVAL_ADAPTER_LOSS',after_loss,flush=True)
    after_gen=eval_generation(model,tok,industry['test'],strategy['test'],labels,device)
    metrics={'model_id':MODEL_ID,'revision':REVISION,'device':str(device),'dtype':str(dtype),
        'base_plus_adapter_parameters':sum(x.numel() for x in model.parameters()),'trainable_parameters':sum(x.numel() for x in trainable),
        'lora_rank':8,'lora_alpha':16,'trainable_layers':LAYERS,'target_modules':['q_proj','v_proj','o_proj','down_proj'],
        'epoch_cap':a.epochs,'patience':a.patience,'completed_epochs':len(history),'best_epoch':best_epoch,
        'optimizer_steps':steps,'learning_rate':TRAIN_LR,'dataset_counts':receipt['counts'],'baseline_validation':baseline,'history':history,
        'baseline_test_loss':before_loss,'adapter_test_loss':after_loss,'baseline_generation':before_gen,'adapter_generation':after_gen,
        'elapsed_seconds':round(time.monotonic()-started,2),'torch_version':torch.__version__,'transformers_version':transformers.__version__,
        'adapter_sha256':sha(a.output/'adapter.safetensors'),'production_approved':False,
        'limitations':['CPU LoRA, not QLoRA or a full-weight 1.5B+ run.',
           'The real company industry data use heuristic mapped labels; founder advice quality requires independent review.',
           'Grounded original scenario exercises are not observed business outcomes; lexical rubric is only a proxy.',
           'Book windows are sampled from one verified open-access book; no held titles trained.',
           'No production backend or deterministic finance tool was replaced.']}
    write(a.output/'metrics.json',metrics)
    print('FINAL',json.dumps({k:v for k,v in metrics.items() if k not in ('history','baseline_generation','adapter_generation')}),flush=True)
    print('GENERATION_AFTER',{k:{x:y for x,y in v.items() if x!='predictions'} for k,v in after_gen.items()},flush=True)

if __name__=='__main__':main()
