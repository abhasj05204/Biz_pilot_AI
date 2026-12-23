"""Private warm-start QLoRA experiment; requires reviewed training candidates.

No automatic deployment, no paid compute, no resume from pickle checkpoints.
GPU is required only after offline review admission and adapter verification.
"""
import argparse
import json
import math
from pathlib import Path
import tempfile
import time
import zipfile

from phase7_round2_plan import prepare_files, SETTINGS
from phase7_candidate_gpu_eval import unpack_verified, WEIGHTS_SHA256
from phase7_gpu_compare import MODEL, REVISION, generate_batch, report
from phase7_review_gate import digest
from phase7_sft_train import encode_row

RESULT_NAME='BizPilot_Phase7_Round2_Result.zip'
RESULT_MEMBERS=('adapter/adapter_config.json','adapter/adapter_model.safetensors','metrics.json','run_receipt.json')


def summarize(evals,predictions):
    if set(evals)!=set(predictions):
        raise ValueError('Evaluation cohorts differ')
    results={}
    for name,rows in evals.items():
        p=predictions[name]
        if set(p)!={'round1','round2'} or any(not isinstance(d,dict) or
             not all(isinstance(v,str) for v in d.values()) for d in p.values()):
            raise ValueError('Invalid prediction roles or responses')
        comparison=report(rows,p['round1'],p['round2'])
        comparison['round1']=comparison.pop('baseline')
        comparison['round2']=comparison.pop('prior_adapter')
        results[name]={'rows':len(rows),'sha256':digest(rows),**comparison}
    return results


def validation_summary(history):
    evaluations=[h for h in history if 'eval_loss' in h]
    if len(evaluations)!=SETTINGS['epochs']:
        raise ValueError('Expected one validation evaluation per epoch')
    steps=[h['step'] for h in evaluations]
    if any(type(s) is not int or s<=0 for s in steps) or steps!=sorted(set(steps)):
        raise ValueError('Invalid validation steps')
    if any(type(h['eval_loss']) not in (int,float) or not math.isfinite(h['eval_loss'])
           or h['eval_loss']<0 for h in evaluations):
        raise ValueError('Invalid validation loss')
    if any(type(h.get('epoch')) not in (int,float) or abs(h['epoch']-i)>1e-5
           for i,h in enumerate(evaluations,1)):
        raise ValueError('Validation not recorded at each completed epoch')
    best=min(evaluations,key=lambda h:h['eval_loss'])
    return {'best_checkpoint':f"checkpoint-{best['step']}",'best_validation_loss':best['eval_loss'],
            'final_step':steps[-1],'history':[{'step':h['step'],'epoch':h['epoch'],'loss':h['eval_loss']} for h in evaluations]}


def run(archive,contrast_review,remediation_review,output):
    return run_prepared(archive,output,prepare_files(contrast_review,remediation_review))


def run_prepared(archive,output,prepared):
    if output.exists():
        raise ValueError('Use a new private output folder')
    train,validation,evals,receipt=prepared
    s=SETTINGS
    started=time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        target=Path(tmp)/'initial_adapter'
        unpack_verified(archive,target)
        import torch
        import transformers
        import peft
        from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig,Trainer,TrainingArguments
        if not torch.cuda.is_available():
            raise RuntimeError('CUDA GPU required')
        torch.manual_seed(s['seed'])
        # T4 does not have native BF16 support; avoid emulated BF16.
        major,_=torch.cuda.get_device_capability(0)
        dtype=torch.bfloat16 if major>=8 and torch.cuda.is_bf16_supported() else torch.float16
        tokenizer=AutoTokenizer.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False)
        if tokenizer.pad_token_id is None:
            tokenizer.pad_token=tokenizer.eos_token
        train_tokens=[encode_row(r,tokenizer) for r in train]
        val_tokens=[encode_row(r,tokenizer) for r in validation]
        base=AutoModelForCausalLM.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False,
            use_safetensors=True,device_map={'':0},quantization_config=BitsAndBytesConfig(
                load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=dtype))
        base=peft.prepare_model_for_kbit_training(base,use_gradient_checkpointing=False)
        model=peft.PeftModel.from_pretrained(base,str(target),is_trainable=True)
        trainable=sum(p.numel() for p in model.parameters() if p.requires_grad)
        if trainable!=18464768:
            raise ValueError('Unexpected trainable parameter count')
        output.mkdir(parents=True,exist_ok=False)
        (output/'run_receipt.json').write_text(json.dumps(receipt,indent=2,allow_nan=False))
        print('Verified initial adapter:',WEIGHTS_SHA256,'training rows:',len(train),flush=True)
        def predict():
            tokenizer.padding_side='left'
            model.gradient_checkpointing_disable()
            model.config.use_cache=True
            model.eval()
            return {name:generate_batch(model,tokenizer,rows,torch,s['eval_batch_size'])
                    for name,rows in evals.items()}
        # Same hardware, quantization and evaluation procedure for both adapters.
        before=predict()
        tokenizer.padding_side='right'
        model.config.use_cache=False
        model.train()
        def collate(batch):
            n=max(len(x['input_ids']) for x in batch)
            return {k:torch.tensor([x[k]+[pad]*(n-len(x[k])) for x in batch])
                    for k,pad in [('input_ids',tokenizer.pad_token_id),('attention_mask',0),('labels',-100)]}
        args=TrainingArguments(output_dir=str(output/'checkpoints'),num_train_epochs=s['epochs'],
            per_device_train_batch_size=s['batch_size'],per_device_eval_batch_size=s['batch_size'],
            gradient_accumulation_steps=s['gradient_accumulation'],learning_rate=s['learning_rate'],
            lr_scheduler_type='cosine',warmup_ratio=.05,seed=s['seed'],data_seed=s['seed'],
            fp16=dtype==torch.float16,bf16=dtype==torch.bfloat16,
            gradient_checkpointing=True,gradient_checkpointing_kwargs={'use_reentrant':False},
            eval_strategy='epoch',save_strategy='epoch',save_total_limit=2,
            load_best_model_at_end=True,metric_for_best_model='eval_loss',greater_is_better=False,
            optim='paged_adamw_8bit',logging_steps=5,report_to='none',
            remove_unused_columns=False,label_names=['labels'])
        trainer=Trainer(model=model,args=args,train_dataset=train_tokens,eval_dataset=val_tokens,data_collator=collate)
        trainer.train()
        validated=validation_summary(trainer.state.log_history)
        if (not trainer.state.best_model_checkpoint or Path(trainer.state.best_model_checkpoint).name!=validated['best_checkpoint']
            or trainer.state.best_metric!=validated['best_validation_loss']
            or trainer.state.global_step!=validated['final_step']
            or abs(trainer.state.epoch-s['epochs'])>1e-5):
            raise RuntimeError('Unexpected checkpoint selection or incomplete training')
        trainer.save_model(str(output/'adapter'))
        after=predict()
        predictions={name:{'round1':before[name],'round2':after[name]} for name in evals}
        metrics={'config':receipt,'gpu':torch.cuda.get_device_name(0),'dtype':str(dtype),
                 'torch':torch.__version__,'transformers':transformers.__version__,'peft':peft.__version__,
                 'seconds':round(time.monotonic()-started,2),'training_performed':True,
                 'trainable_parameters':trainable,'epochs_completed':trainer.state.epoch,
                 'validation':validated,'history':trainer.state.log_history,
                 'cohorts':summarize(evals,predictions),'predictions':predictions,
                 'production_approved':False}
        (output/'metrics.json').write_text(json.dumps(metrics,indent=2,allow_nan=False))
        result=output/RESULT_NAME
        with zipfile.ZipFile(result,'x',zipfile.ZIP_DEFLATED) as z:
            for name in RESULT_MEMBERS:
                z.write(output/name,name)
        with zipfile.ZipFile(result) as z:
            if z.testzip() is not None:
                raise RuntimeError('Result integrity failed')
        print('RESULT',result,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('archive','contrast_review','remediation_review','output'):
        parser.add_argument(name,type=Path)
    a=parser.parse_args()
    run(a.archive,a.contrast_review,a.remediation_review,a.output)
