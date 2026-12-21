"""Experimental adapter training; deterministic finance remains authoritative."""
import argparse
import json
from pathlib import Path

def main():
    p=argparse.ArgumentParser()
    p.add_argument('dataset',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--resume',default=None)
    p.add_argument('--steps',type=int,default=125)
    a=p.parse_args()
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig, Trainer, TrainingArguments
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA required')
    model_id='Qwen/Qwen2.5-1.5B-Instruct'
    revision='989aa7980e4cf806f80c7fef2b1adb7bc71aa306'
    rows=[json.loads(line) for line in a.dataset.read_text().splitlines()]
    if not rows or any(r['split']!='train' for r in rows):
        raise ValueError('Only training split allowed')
    tok=AutoTokenizer.from_pretrained(model_id,revision=revision,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(model_id,revision=revision,trust_remote_code=False,device_map={'':0},quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16))
    model=prepare_model_for_kbit_training(model, gradient_checkpointing_kwargs={'use_reentrant': False})
    model=get_peft_model(model,LoraConfig(r=16,lora_alpha=32,lora_dropout=0.05,target_modules=['q_proj','k_proj','v_proj','o_proj'],task_type='CAUSAL_LM'))
    model.config.use_cache=False
    model.enable_input_require_grads()
    model.print_trainable_parameters()
    if not any(p.requires_grad for p in model.parameters()):
        raise RuntimeError('No trainable adapter parameters')
    examples=[]
    for row in rows:
        prefix=tok.apply_chat_template(row['messages'][:-1],tokenize=True,add_generation_prompt=True)
        full=tok.apply_chat_template(row['messages'],tokenize=True,add_generation_prompt=False)
        if full[:len(prefix)]!=prefix or len(full)<=len(prefix) or len(full)>512:
            raise ValueError('Unexpected token boundary or length')
        examples.append({'input_ids':full,'attention_mask':[1]*len(full),'labels':[-100]*len(prefix)+full[len(prefix):]})
    def collate(batch):
        n=max(len(x['input_ids']) for x in batch)
        return {k:torch.tensor([x[k]+[pad]*(n-len(x[k])) for x in batch]) for k,pad in [('input_ids',tok.pad_token_id),('attention_mask',0),('labels',-100)]}
    args=TrainingArguments(output_dir=str(a.output),max_steps=a.steps,per_device_train_batch_size=2,gradient_accumulation_steps=8,learning_rate=2e-4,fp16=True,gradient_checkpointing=True,gradient_checkpointing_kwargs={'use_reentrant': False},logging_steps=10,save_steps=25,save_total_limit=2,report_to='none',seed=42,optim='paged_adamw_8bit')
    trainer=Trainer(model=model,args=args,train_dataset=examples,data_collator=collate)
    trainer.train(resume_from_checkpoint=a.resume)
    trainer.save_model(str(a.output/'adapter'))
    tok.save_pretrained(str(a.output/'adapter'))

if __name__=='__main__':
    main()
