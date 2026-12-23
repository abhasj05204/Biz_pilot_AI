"""Read-only comparison of base and verified Phase 7 adapter on new candidates.

The review-only cohort is not independently reviewed gold. The contrast cohort
is a prospective training set: scores are development diagnostics and must
never be presented as a future holdout score.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import time
import zipfile

from phase7_gpu_compare import MODEL, REVISION, report, semantic_matches, generate_batch, digest
from phase7_intelligence_cases import canonical
from phase7_verify_sft import verify as verify_sft
from phase7_review_cases import review_cases, audit as audit_review
from phase7_contrast_candidates import candidates, audit as audit_contrasts

ZIP_SHA256='a34c13af5cfe06ea656cfa4ad62248a259a6bb8fddfa0ef4f274354c97972ffa'
WEIGHTS_SHA256='6fe0ed3f2928cf33d30b2eb212908109ec96c77aa8fb70d05e076237f2a7e8c6'


def evaluation_sets():
    review=review_cases()
    contrast=list(candidates())
    audit_review(review)
    audit_contrasts(contrast)
    return {'review_candidates':review,'contrast_pretraining_diagnostic':contrast}


def unpack_verified(archive,target):
    if not archive.is_file() or archive.stat().st_size>128*1024**2 or digest(archive)!=ZIP_SHA256:
        raise ValueError('Expected the exact verified Phase 7 SFT result ZIP')
    verified=verify_sft(archive)
    if verified['adapter']['sha256']!=WEIGHTS_SHA256:
        raise ValueError('Adapter fingerprint mismatch')
    target.mkdir(exist_ok=False,parents=True)
    with zipfile.ZipFile(archive) as z:
        for name in ('adapter_config.json','adapter_model.safetensors'):
            with z.open('adapter/'+name) as src,(target/name).open('xb') as dst:
                for piece in iter(lambda:src.read(1024*1024),b''):
                    dst.write(piece)
    if digest(target/'adapter_model.safetensors')!=WEIGHTS_SHA256:
        raise ValueError('Extracted adapter checksum mismatch')


def paired_groups(rows,predictions):
    """For contrast families require both decisions, not merely one."""
    matches=semantic_matches(rows,predictions)
    groups={}
    for row in rows:
        groups.setdefault(row['group_id'],[]).append(matches[row['id']])
    if any(len(group)!=2 for group in groups.values()):
        raise ValueError('Expected complete contrast pairs')
    return {'pairs':len(groups),'both_correct':sum(all(group) for group in groups.values()),
            'one_correct':sum(sum(group)==1 for group in groups.values()),
            'neither_correct':sum(not any(group) for group in groups.values())}


def summarize(sets,predictions):
    if set(predictions)!=set(sets):
        raise ValueError('Unexpected evaluation cohorts')
    result={}
    for name,rows in sets.items():
        p=predictions[name]
        if set(p)!={'base','adapter'} or not all(isinstance(v,str) for d in p.values() for v in d.values()):
            raise ValueError('Invalid prediction roles or responses')
        scored=report(rows,p['base'],p['adapter'])
        scored['phase7_adapter']=scored.pop('prior_adapter')
        result[name]={'rows':len(rows),'sha256':hashlib.sha256(canonical(rows).encode()).hexdigest(),**scored}
        if name=='contrast_pretraining_diagnostic':
            result[name]['pair_scores']={key:paired_groups(rows,values) for key,values in p.items()}
    return result


def run(archive,output,batch_size=4):
    if type(batch_size) is not int or not 1<=batch_size<=8 or output.exists():
        raise ValueError('Choose a fresh output and batch size 1-8')
    sets=evaluation_sets()
    started=time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        target=Path(tmp)/'adapter'
        unpack_verified(archive,target)
        import torch
        import transformers
        import peft
        from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig
        if not torch.cuda.is_available():
            raise RuntimeError('CUDA GPU required for model comparison')
        torch.manual_seed(42)
        dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        tokenizer=AutoTokenizer.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False)
        tokenizer.padding_side='left'
        if tokenizer.pad_token_id is None:
            tokenizer.pad_token=tokenizer.eos_token
        model=AutoModelForCausalLM.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False,
            use_safetensors=True,device_map={'':0},
            quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',
                bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=dtype))
        model=peft.PeftModel.from_pretrained(model,str(target),is_trainable=False)
        model.eval()
        with model.disable_adapter():
            baseline={name:generate_batch(model,tokenizer,rows,torch,batch_size) for name,rows in sets.items()}
        adapted={name:generate_batch(model,tokenizer,rows,torch,batch_size) for name,rows in sets.items()}
    predictions={name:{'base':baseline[name],'adapter':adapted[name]} for name in sets}
    metrics={'model':MODEL,'revision':REVISION,'result_sha256':ZIP_SHA256,'weights_sha256':WEIGHTS_SHA256,
             'gpu':torch.cuda.get_device_name(0),'dtype':str(dtype),'torch':torch.__version__,
             'transformers':transformers.__version__,'peft':peft.__version__,
             'seconds':round(time.monotonic()-started,2),
             'decoding':{'batch_size':batch_size,'greedy':True,'max_new_tokens':192},
             'training_performed':False,'production_approved':False,'independently_reviewed':False,
             'cohorts':summarize(sets,predictions),'predictions':predictions,
             'limitations':['Developer-authored fictional labels awaiting independent review.',
                            'Contrast cases are prospective training candidates, never future holdout.',
                            'Structured action score, not business advice accuracy or GPU attestation.']}
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x') as f:
        json.dump(metrics,f,indent=2,ensure_ascii=False,allow_nan=False)
    print('RESULT',output,flush=True)
    for name,c in metrics['cohorts'].items():
        print(name,'base',c['baseline']['overall']['semantic_exact'],'adapter',
              c['phase7_adapter']['overall']['semantic_exact'],'/',c['rows'],flush=True)


def verify_report(metrics):
    if (metrics['model']!=MODEL or metrics['revision']!=REVISION or metrics['result_sha256']!=ZIP_SHA256
            or metrics['weights_sha256']!=WEIGHTS_SHA256 or metrics['training_performed'] is not False
            or metrics['production_approved'] is not False or metrics['independently_reviewed'] is not False):
        raise ValueError('Run metadata mismatch')
    decoding=metrics['decoding']
    if (decoding.get('greedy') is not True or decoding.get('max_new_tokens')!=192
            or type(decoding.get('batch_size')) is not int or not 1<=decoding['batch_size']<=8):
        raise ValueError('Unexpected decoding settings')
    computed=summarize(evaluation_sets(),metrics['predictions'])
    if canonical(computed)!=canonical(metrics['cohorts']):
        raise ValueError('Score or cohort mismatch')
    return {'model':MODEL,'revision':REVISION,'result_sha256':ZIP_SHA256,'weights_sha256':WEIGHTS_SHA256,
            'cohorts':computed,'training_performed':False,'production_approved':False,
            'independently_reviewed':False,
            'limitations':['Offline consistency check, not rerun inference or verified GPU use.',
                           'Review-only labels awaiting review; contrast metrics cannot be future holdout.']}


if __name__=='__main__':
    from phase7_intelligence_cases import strict_load
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest='command',required=True)
    evaluate=sub.add_parser('evaluate')
    evaluate.add_argument('archive',type=Path)
    evaluate.add_argument('output',type=Path)
    evaluate.add_argument('--batch-size',type=int,default=4)
    verify=sub.add_parser('verify')
    verify.add_argument('input',type=Path)
    verify.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.command=='evaluate':
        run(args.archive,args.output,args.batch_size)
    else:
        if args.input.stat().st_size>4*1024**2:
            raise ValueError('Oversized report')
        result=verify_report(strict_load(args.input.read_text()))
        with args.output.open('x') as f:
            json.dump(result,f,indent=2,allow_nan=False)
