"""Experimental QLoRA on the audited synthetic tool-contract dataset.

Fresh adapter on pinned Qwen base (not Phase 6's different objective). Never
deploy or publish automatically. Checkpoints can resume within the owner's
private Drive using an exact dataset/settings receipt.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time
import zipfile

from phase7_gpu_compare import MODEL, REVISION, cohorts, report, generate_batch
from phase7_intelligence_cases import canonical
from phase7_sft_data import build, audit

SEED=42
MAX_LENGTH=1024


def encode_row(row, tokenizer):
    prefix=tokenizer.apply_chat_template(row['messages'][:-1],tokenize=True,add_generation_prompt=True)
    full=tokenizer.apply_chat_template(row['messages'],tokenize=True,add_generation_prompt=False)
    if full[:len(prefix)]!=prefix or len(full)<=len(prefix) or len(full)>MAX_LENGTH:
        raise ValueError('Invalid chat boundary or length: '+row['id'])
    if tokenizer.eos_token_id not in full[len(prefix):]:
        raise ValueError('Missing assistant EOS: '+row['id'])
    return {'input_ids':full,'attention_mask':[1]*len(full),
            'labels':[-100]*len(prefix)+full[len(prefix):]}


def receipt(rows, epochs, batch_size):
    return {'dataset':audit(rows),'model':MODEL,'revision':REVISION,'seed':SEED,
            'epochs':epochs,'batch_size':batch_size,'gradient_accumulation':8,
            'learning_rate':0.00015,'rank':16,'max_length':MAX_LENGTH,
            'production_approved':False,'initialization':'fresh_adapter'}


def setup_output(output, config, resume):
    path=output/'run_receipt.json'
    if resume:
        if not path.is_file() or json.loads(path.read_text())!=config:
            raise ValueError('Resume receipt differs; use a new output folder')
        checkpoint=Path(resume).resolve()
        if checkpoint.parent!=(output/'checkpoints').resolve() or not checkpoint.name.startswith('checkpoint-') or not checkpoint.is_dir():
            raise ValueError('Resume only a checkpoint in this private run')
        if (output/'BizPilot_Phase7_SFT_Result.zip').exists():
            raise ValueError('Completed run must not be overwritten')
    else:
        output.mkdir(parents=True,exist_ok=False)
        path.write_text(json.dumps(config,indent=2))


def run(output, epochs=3, batch_size=2, resume=None):
    if not 1<=epochs<=4 or batch_size not in (1,2):
        raise ValueError('Use 1-4 epochs and batch size 1 or 2')
    import torch
    import transformers
    import peft
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig, Trainer, TrainingArguments, EarlyStoppingCallback
    if not torch.cuda.is_available():
        raise RuntimeError('GPU required')
    rows=list(build())
    config=receipt(rows,epochs,batch_size)
    setup_output(output,config,resume)
    started=time.monotonic()
    torch.manual_seed(SEED)
    tokenizer=AutoTokenizer.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False)
    tokenizer.padding_side='right'
    if tokenizer.pad_token_id is None: tokenizer.pad_token=tokenizer.eos_token
    train=[encode_row(r,tokenizer) for r in rows if r['split']=='train']
    validation=[encode_row(r,tokenizer) for r in rows if r['split']=='validation']
    dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    model=AutoModelForCausalLM.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False,
        use_safetensors=True,device_map={'':0},quantization_config=BitsAndBytesConfig(
            load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=dtype))
    model=peft.prepare_model_for_kbit_training(model,gradient_checkpointing_kwargs={'use_reentrant':False})
    model=peft.get_peft_model(model,peft.LoraConfig(r=16,lora_alpha=32,lora_dropout=.05,
        target_modules=['q_proj','k_proj','v_proj','o_proj','gate_proj','up_proj','down_proj'],task_type='CAUSAL_LM'))
    trainable=sum(p.numel() for p in model.parameters() if p.requires_grad)
    model.config.use_cache=False
    def collate(batch):
        n=max(len(x['input_ids']) for x in batch)
        return {k:torch.tensor([x[k]+[pad]*(n-len(x[k])) for x in batch]) for k,pad in
            [('input_ids',tokenizer.pad_token_id),('attention_mask',0),('labels',-100)]}
    args=TrainingArguments(output_dir=str(output/'checkpoints'),num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,per_device_eval_batch_size=batch_size,
        gradient_accumulation_steps=8,learning_rate=1.5e-4,lr_scheduler_type='cosine',warmup_ratio=.04,
        bf16=dtype==torch.bfloat16,fp16=dtype==torch.float16,gradient_checkpointing=True,
        gradient_checkpointing_kwargs={'use_reentrant':False},eval_strategy='steps',save_strategy='steps',
        eval_steps=50,save_steps=50,save_total_limit=2,load_best_model_at_end=True,
        metric_for_best_model='eval_loss',greater_is_better=False,logging_steps=5,
        report_to='none',seed=SEED,optim='paged_adamw_8bit',max_grad_norm=.3,
        remove_unused_columns=False,label_names=['labels'])
    trainer=Trainer(model=model,args=args,train_dataset=train,eval_dataset=validation,data_collator=collate,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=3,early_stopping_threshold=.001)])
    print('GPU',torch.cuda.get_device_name(0),'train',len(train),'validation',len(validation),flush=True)
    trainer.train(resume_from_checkpoint=resume)
    if not trainer.state.best_model_checkpoint:
        raise RuntimeError('No validation checkpoint selected')
    adapter=output/'adapter'
    trainer.save_model(str(adapter))
    tokenizer.save_pretrained(str(adapter))
    model.gradient_checkpointing_disable()
    tokenizer.padding_side='left'
    model.eval()
    frozen=cohorts()
    evals={**frozen,'new_test':[r for r in rows if r['split']=='test']}
    results={}
    for name,group in evals.items():
        with model.disable_adapter():
            before=generate_batch(model,tokenizer,group,torch,4)
        after=generate_batch(model,tokenizer,group,torch,4)
        comparison=report(group,before,after)
        comparison['fresh_adapter']=comparison.pop('prior_adapter')
        results[name]={'rows':len(group),'sha256':hashlib.sha256(canonical(group).encode()).hexdigest(),
                       **comparison,'predictions':{'base':before,'adapter':after}}
        print(name,'base',comparison['baseline']['overall']['semantic_exact'],'new adapter',
              comparison['fresh_adapter']['overall']['semantic_exact'],flush=True)
    metrics={'config':config,'gpu':torch.cuda.get_device_name(0),'dtype':str(dtype),
        'torch':torch.__version__,'transformers':transformers.__version__,'peft':peft.__version__,
        'trainable_parameters':trainable,'epochs_completed':trainer.state.epoch,
        'global_steps':trainer.state.global_step,'best_validation_loss':trainer.state.best_metric,
        'best_checkpoint':Path(trainer.state.best_model_checkpoint).name,'history':trainer.state.log_history,
        'cohorts':results,'seconds':round(time.monotonic()-started,2),'production_approved':False,
        'limitations':['Synthetic task labels, not real-world strategy accuracy.',
                       'Fresh adapter is experimental and must not replace serving automatically.',
                       'Checkpoint selection uses validation loss, not test scores.']}
    (output/'metrics.json').write_text(json.dumps(metrics,indent=2,allow_nan=False))
    result=output/'BizPilot_Phase7_SFT_Result.zip'
    # Include only needed safetensors + config, not pickled training args or checkpoints.
    with zipfile.ZipFile(result,'x',zipfile.ZIP_DEFLATED) as z:
        for name in ('adapter/adapter_config.json','adapter/adapter_model.safetensors','metrics.json','run_receipt.json'):
            z.write(output/name,name)
    with zipfile.ZipFile(result) as z:
        if z.testzip() is not None: raise RuntimeError('Result integrity failed')
    print('RESULT',result,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--epochs',type=int,default=3)
    parser.add_argument('--batch-size',type=int,default=2)
    parser.add_argument('--resume')
    a=parser.parse_args()
    run(a.output,a.epochs,a.batch_size,a.resume)
