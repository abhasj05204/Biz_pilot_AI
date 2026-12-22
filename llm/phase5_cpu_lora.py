"""Local CPU LoRA pilot on licensed book text and real labeled company descriptions.

This trains actual low-rank weights, not QLoRA; frozen SmolLM2 base remains intact.
Only selected author-prose pages of CC BY 4.0 book are permitted; noncommercial
and unclear-rights books remain excluded. No provider upload or public release.
"""
import argparse
import hashlib
import json
import math
import random
import re
import time
from pathlib import Path
from collections import Counter, defaultdict
import torch
from torch import nn
from torch.nn import functional as F
from safetensors.torch import save_file, load_file
from transformers import AutoModelForCausalLM, AutoTokenizer
import transformers

MODEL_ID = 'HuggingFaceTB/SmolLM2-135M-Instruct'
REVISION = '12fd25f77366fa6b3b4b768ec3050bf629380bac'
DOI = 'https://doi.org/10.1007/978-3-030-78935-0'
BOOK_SHA = '7de38bbf286b480a3c5fe36a05c76a7fb6d82d07ec523b39681bc30dc591fb93'
SEED=42
RANK=8
ALPHA=16
TARGET_LAYERS=8
BATCH=4

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

class LoRALinear(nn.Module):
    def __init__(self, base):
        super().__init__()
        self.base=base
        self.a=nn.Parameter(torch.empty(RANK,base.in_features))
        self.b=nn.Parameter(torch.zeros(base.out_features,RANK))
        nn.init.kaiming_uniform_(self.a,a=math.sqrt(5))
        self.enabled=True
    def forward(self,x):
        y=self.base(x)
        if not self.enabled:
            return y
        # Trainable weights remain FP32; compute on same dtype as frozen model.
        return y + F.linear(F.linear(x,self.a.to(x.dtype)),self.b.to(x.dtype))*(ALPHA/RANK)

def inject(model):
    for p in model.parameters():
        p.requires_grad_(False)
    modules={}
    for layer_id in range(len(model.model.layers)-TARGET_LAYERS,len(model.model.layers)):
        attn=model.model.layers[layer_id].self_attn
        for name in ('q_proj','v_proj'):
            new=LoRALinear(getattr(attn,name))
            setattr(attn,name,new)
            modules[f'model.layers.{layer_id}.self_attn.{name}']=new
    return modules

def set_enabled(modules, enabled):
    for mod in modules.values():
        mod.enabled=enabled

def adapter_state(modules):
    return {f'{name}.{key}':getattr(m,key).detach().cpu().contiguous().clone()
            for name,m in modules.items() for key in ('a','b')}

def restore(modules, path):
    saved=load_file(str(path))
    for name,mod in modules.items():
        for key in ('a','b'):
            getattr(mod,key).data.copy_(saved[f'{name}.{key}'])

def select_class_rows(path, n):
    by=defaultdict(list)
    for line in path.read_text().splitlines():
        r=json.loads(line)
        by[r['industry']].append(r)
    results=[]
    for label,rows in sorted(by.items()):
        random.Random(SEED).shuffle(rows)
        # Deliberate India representation; no duplicate company or group across splits.
        india=[r for r in rows if r['india']]
        other=[r for r in rows if not r['india']]
        picked=india[:max(1,n//3)]+other[:n-min(len(india),max(1,n//3))]
        if len(picked)<n:
            ids={r['company_id'] for r in picked}
            picked += [r for r in rows if r['company_id'] not in ids][:n-len(picked)]
        results.extend(picked)
    return results

def prompt(row, labels):
    return [{'role':'user','content':'Classify the business into exactly one of these industry categories: '+ '; '.join(labels)+'. Reply with the category only.\nBusiness: '+row['description']}]

def text_examples(tok, industry_dir, corpus_dir, out):
    datasets={s:[] for s in ['train','validation','test']}
    manifest=json.loads((corpus_dir/'manifest.json').read_text())
    docs=sorted([d for d in manifest['documents'] if d['license']=='CC-BY-4.0' and d['url']==DOI
                 and d['source_sha256']==BOOK_SHA and d['approved_for_use']],key=lambda d:d['page'])
    if len(docs)!=72:
        raise ValueError('Expected 72 previously inspected author-prose pages of exact licensed edition')
    receipts=[]
    for idx, doc in enumerate(docs):
        # Disjoint blocks of six adjacent physical pages; reserve two blocks each for validation/test.
        block=idx//6
        split='validation' if block in (2,8) else 'test' if block in (5,10) else 'train'
        path=corpus_dir/doc['path']
        if sha(path)!=doc['sha256']:
            raise ValueError('Book page hash mismatch')
        text=path.read_text(encoding='utf8')
        ids=tok.encode(text,add_special_tokens=False)
        windows=[ids[i:i+128] for i in range(0,len(ids),128) if len(ids[i:i+128])>=32]
        if not windows: raise ValueError('Empty page')
        # Sample at most two blocks from every training page, one from every evaluation page.
        rng=random.Random(SEED+doc['page'])
        chosen=rng.sample(list(enumerate(windows)), min(2 if split=='train' else 1,len(windows)))
        for j,window in chosen:
            datasets[split].append({'ids':window,'labels':window,'task':'book','id':f"{doc['source_id']}:{j}"})
        receipts.append({'page':doc['page'],'source_id':doc['source_id'],'sha256':doc['sha256'],
                         'split':split,'selected_token_blocks':[j for j,_ in chosen]})
    audit=json.loads((industry_dir/'dataset_audit.json').read_text())
    labels=audit['labels']; company_cases={}
    for split,n in [('train',6),('validation',2),('test',2)]:
        path=industry_dir/f'{split}.jsonl'
        if sha(path)!=audit['split'][split]['sha256']:
            raise ValueError('Company split hash mismatch')
        rows=select_class_rows(path,n)
        company_cases[split]=rows
        for r in rows:
            messages=prompt(r,labels)
            prefix=tok.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
            full=tok.apply_chat_template(messages+[{'role':'assistant','content':r['industry']}],
                 tokenize=True,add_generation_prompt=False)
            if full[:len(prefix)]!=prefix or len(full)>256 or len(full)<=len(prefix):
                raise ValueError('Token boundary or maximum length violated')
            datasets[split].append({'ids':full,'labels':[-100]*len(prefix)+full[len(prefix):],
                     'task':'company','id':r['company_id']})
    ids=[{r['id'] for r in datasets[s]} for s in datasets]
    if any(a&b for i,a in enumerate(ids) for b in ids[i+1:]):raise ValueError('Split overlap')
    receipt={'model_id':MODEL_ID,'revision':REVISION,'model_license':'Apache-2.0',
             'source_approval':'Private pilot only; user authorized training; verified CC BY 4.0 author-prose and CC0 structured company data. Existing RAG manifests unchanged.',
             'book_attribution':{'title':'Entrepreneurial Strategy: Starting, Managing, and Scaling New Ventures (2021)',
                'authors':'Dean A. Shepherd and Holger Patzelt','publisher':'Palgrave Macmillan',
                'doi':DOI,'license':'https://creativecommons.org/licenses/by/4.0/',
                'changes':'Selected previously reviewed author-prose pages, normalized text, tokenized, non-overlapping sampled windows; original work not endorsed by authors.',
                'rights_scope':'No figures, third-party graphics, interviews, references, noncommercial or unclear-rights books.'},
             'book_pages':receipts,'company_source':'Wikidata CC0, https://www.wikidata.org/wiki/Wikidata:Licensing',
             'company_training_cases':{s:[{'company_id':r['company_id'],'india':r['india'],'industry':r['industry'],'source_url':r['source_url']} for r in rows] for s,rows in company_cases.items()},
             'dataset_sha256':{s:audit['split'][s]['sha256'] for s in datasets},
             'counts':{s:{'rows':len(rs),'tasks':dict(Counter(r['task'] for r in rs)),
                           'target_tokens':sum(sum(x!=-100 for x in r['labels'][1:]) for r in rs),
                           'india_company_rows':sum(r['india'] for r in company_cases[s])} for s,rs in datasets.items()},
             'privacy':'No full book or raw data included in adapter; no external provider access. Not approved for deployment.'}
    (out/'training_receipt.json').write_text(json.dumps(receipt,indent=2))
    return datasets,company_cases,labels,receipt

def collate(rows,pad):
    n=max(len(r['ids']) for r in rows)
    input_ids=torch.tensor([r['ids']+[pad]*(n-len(r['ids'])) for r in rows])
    mask=torch.tensor([[1]*len(r['ids'])+[0]*(n-len(r['ids'])) for r in rows])
    labels=torch.tensor([r['labels']+[-100]*(n-len(r['labels'])) for r in rows])
    return input_ids,mask,labels

def losses(model,rows,pad):
    x,m,y=collate(rows,pad)
    # Same shifted causal objective as model's LM loss. Compute logits ONLY on
    # non-masked positions, avoiding unnecessary vocab projection for the prompt.
    h=model.model(input_ids=x,attention_mask=m,use_cache=False,return_dict=True).last_hidden_state[:,:-1,:]
    target=y[:,1:]
    mask=target!=-100
    logits=model.lm_head(h[mask]).float()
    individual=F.cross_entropy(logits,target[mask],reduction='none')
    index=mask.nonzero()[:,0]
    result={}
    for task in {r['task'] for r in rows}:
        selected=torch.tensor([r['task']==task for r in rows])[index]
        result[task]=(individual[selected].sum(),int(selected.sum()))
    return result

def evaluate(model,rows,pad):
    model.eval(); totals=defaultdict(float); counts=Counter()
    with torch.no_grad():
        for i in range(0,len(rows),BATCH):
            for task,(v,n) in losses(model,rows[i:i+BATCH],pad).items():
                totals[task]+=float(v);counts[task]+=n
    return {t:{'loss':totals[t]/counts[t],'perplexity':math.exp(totals[t]/counts[t]),'target_tokens':counts[t]} for t in totals}

def accuracy(model,tok,rows,labels):
    # Small actual free-generation test, not a business strategy evaluation.
    model.eval(); out=[]
    tok.padding_side='left'
    with torch.no_grad():
        for i in range(0,len(rows),4):
            batch=rows[i:i+4]
            encoded=tok([tok.apply_chat_template(prompt(r,labels),tokenize=False,add_generation_prompt=True) for r in batch],
                padding=True,return_tensors='pt',add_special_tokens=False)
            gen=model.generate(**encoded,do_sample=False,max_new_tokens=16,pad_token_id=tok.pad_token_id)
            decoded=tok.batch_decode(gen[:,encoded['input_ids'].shape[1]:],skip_special_tokens=True)
            for r,pred in zip(batch,decoded):
                normalized=' '.join(pred.strip().casefold().split()).strip('.')
                expected=r['industry'].casefold()
                out.append({'company_id':r['company_id'],'india':r['india'],'expected':r['industry'],
                    'prediction':pred[:250],'correct':normalized==expected})
    return {'rows':len(out),'correct':sum(x['correct'] for x in out),'accuracy':sum(x['correct'] for x in out)/len(out),
            'india_rows':sum(x['india'] for x in out),'india_correct':sum(x['correct'] and x['india'] for x in out),
            'predictions':out}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('base',type=Path);p.add_argument('industry',type=Path);p.add_argument('corpus',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--epochs',type=int,default=2);p.add_argument('--threads',type=int,default=6)
    a=p.parse_args()
    if not 1<=a.epochs<=5: raise ValueError('Epoch limit 1–5')
    a.output.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(a.threads);torch.set_num_interop_threads(1);torch.manual_seed(SEED)
    base=json.loads((a.base/'source.json').read_text())
    if base['model_id']!=MODEL_ID or base['revision']!=REVISION or base['license']!='apache-2.0':
        raise ValueError('Unexpected pinned model receipt')
    for file,digest in base['files'].items():
        if sha(a.base/file)!=digest: raise ValueError('Base checksum mismatch')
    dtype=torch.bfloat16 if torch.cpu._is_avx512_bf16_supported() else torch.float32
    tok=AutoTokenizer.from_pretrained(a.base,local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(a.base,local_files_only=True,trust_remote_code=False,torch_dtype=dtype)
    model.config.use_cache=False
    modules=inject(model)
    datasets,cases,labels,receipt=text_examples(tok,a.industry,a.corpus,a.output)
    trainable=[p for p in model.parameters() if p.requires_grad]
    count=sum(p.numel() for p in trainable)
    print('DATA',receipt['counts'],'trainable',count,'dtype',dtype,flush=True)
    optimizer=torch.optim.AdamW(trainable,lr=3e-4,weight_decay=.0)
    set_enabled(modules,False)
    baseline=evaluate(model,datasets['validation'],tok.pad_token_id)
    set_enabled(modules,True)
    print('BASELINE VALIDATION',baseline,flush=True)
    history=[];best=float('inf');best_epoch=None;bad=0;steps=0;t0=time.monotonic()
    for epoch in range(1,a.epochs+1):
        model.train(); rows=list(datasets['train']);random.Random(SEED+epoch).shuffle(rows)
        totals=defaultdict(float);counts=Counter()
        for j in range(0,len(rows),BATCH):
            optimizer.zero_grad(set_to_none=True)
            parts=losses(model,rows[j:j+BATCH],tok.pad_token_id)
            # Equal contribution per present task per batch (not per token across tasks).
            loss=sum(v/n for v,n in parts.values())/len(parts)
            if not torch.isfinite(loss):raise RuntimeError('Nonfinite loss')
            loss.backward();torch.nn.utils.clip_grad_norm_(trainable,1.0);optimizer.step();steps+=1
            for task,(v,n) in parts.items():
                totals[task]+=float(v.detach()); counts[task]+=n
            if steps%5==0:print(f'epoch={epoch} step={steps} loss={loss.item():.4f} seconds={time.monotonic()-t0:.1f}',flush=True)
        val=evaluate(model,datasets['validation'],tok.pad_token_id)
        score=sum(val[t]['loss'] for t in val)/len(val)
        entry={'epoch':epoch,'optimizer_steps':steps,'train_loss':{t:totals[t]/counts[t] for t in totals},
              'validation':val,'selection_loss':score}
        history.append(entry)
        print('EPOCH',json.dumps(entry),flush=True)
        if score<best-0.0001:
            best=score;best_epoch=epoch;bad=0
            save_file(adapter_state(modules),str(a.output/'adapter.safetensors'))
        else:
            bad+=1
        (a.output/'progress.json').write_text(json.dumps({'history':history,'best_epoch':best_epoch},indent=2))
        if bad>=1:break
    # Baseline and selected adapter only touch held-out data after selection.
    restore(modules,a.output/'adapter.safetensors')
    set_enabled(modules,False)
    pre_test=evaluate(model,datasets['test'],tok.pad_token_id)
    baseline_gen=accuracy(model,tok,cases['test'],labels)
    set_enabled(modules,True)
    post_test=evaluate(model,datasets['test'],tok.pad_token_id)
    final_gen=accuracy(model,tok,cases['test'],labels)
    metrics={'model_id':MODEL_ID,'revision':REVISION,'trainable_parameters':count,
      'base_plus_adapter_parameters':sum(p.numel() for p in model.parameters()),'rank':RANK,'alpha':ALPHA,
      'target_layers':TARGET_LAYERS,'target_modules':['q_proj','v_proj'],'dtype':str(dtype),'device':'cpu',
      'epochs_completed':len(history),'best_epoch':best_epoch,'optimizer_steps':steps,'learning_rate':3e-4,
      'baseline_validation':baseline,'history':history,'baseline_heldout_loss':pre_test,'adapter_heldout_loss':post_test,
      'baseline_company_generation':baseline_gen,'adapter_company_generation':final_gen,
      'elapsed_seconds':round(time.monotonic()-t0,2),'torch_version':torch.__version__,
      'transformers_version':transformers.__version__,'adapter_sha256':sha(a.output/'adapter.safetensors'),
      'production_approved':False,'limitations':['CPU pilot on 135M parameters, not planned Qwen 1.5B QLoRA.',
       'Book loss measures next-token prediction on selected contiguous held-out page blocks of the same book, not strategic correctness.',
       'Company exact generation uses 26 held-out rows; not independent founder queries or advice quality.',
       'Most books excluded due uncertain or restricted rights. No inference-provider change.']}
    (a.output/'metrics.json').write_text(json.dumps(metrics,indent=2))
    print('FINAL',json.dumps({k:v for k,v in metrics.items() if k not in ['history','baseline_company_generation','adapter_company_generation']}),flush=True)
    print('GENERATION',baseline_gen['accuracy'],final_gen['accuracy'],flush=True)

if __name__=='__main__':main()
