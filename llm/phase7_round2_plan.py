"""Fail-closed candidate admission and reproducible replay/evaluation plan."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

from phase7_intelligence_cases import canonical, strict_load, FIN_FIELDS, valid_contract
from phase7_sft_data import build, audit
from phase7_review_gate import check, dataset, digest
from phase7_gpu_compare import MODEL, REVISION, cohorts
from phase7_candidate_gpu_eval import ZIP_SHA256, WEIGHTS_SHA256
from phase7_round2_eval_cases import audited

TRAINING_COHORTS=('contrast_training','remediation_training')
REPLAY_FAMILIES=10
SEED=42
SETTINGS={'epochs':2,'batch_size':2,'gradient_accumulation':8,'learning_rate':0.00005,
          'max_length':1024,'seed':SEED,'rank':16,'eval_batch_size':4,
          'evaluation_schedule':'epoch','checkpoint_selection':'minimum_validation_loss',
          'initialization':'verified_phase7_adapter','resume_supported':False}


def read_review(path):
    if not path.is_file() or path.stat().st_size>4*1024**2:
        raise ValueError('Missing or oversized review packet')
    return strict_load(path.read_text(encoding='utf-8'))


def replay(rows):
    groups=defaultdict(list)
    for r in rows:
        if r['split']=='train':
            groups[r['group_id']].append(r)
    # Fixed hash order, select full families, not the worst validation results.
    selected=sorted(groups,key=lambda key:hashlib.sha256(f'{SEED}:{key}'.encode()).hexdigest())[:REPLAY_FAMILIES]
    result=[r for key in selected for r in groups[key]]
    if len(result)!=400 or set(Counter(r['task'] for r in result).values())!={40}:
        raise ValueError('Replay coverage mismatch')
    return result


def evaluation_sets(rows):
    return {**cohorts(),'prior_same_template_test':[r for r in rows if r['split']=='test'],
            'prior_review_only':dataset('review_evaluation'),'round2_new_development':audited()}


def prepare(packets):
    if set(packets)!=set(TRAINING_COHORTS):
        raise ValueError('Both completed training review packets are required; evaluation packets are forbidden')
    fresh=[]
    reviews={}
    for name in TRAINING_COHORTS:
        checked=check(packets[name])
        if checked['cohort']!=name or not checked['complete'] or not checked['independence_attested']:
            raise ValueError('Completed independent review required: '+name)
        eligible=set(checked['experimental_training_candidate_ids'])
        if not eligible:
            raise ValueError('No eligible reviewed groups: '+name)
        fresh.extend(r for r in dataset(name) if r['id'] in eligible)
        # No reviewer name, decision notes or predictions in the receipt.
        reviews[name]={key:checked[key] for key in ('dataset_sha256','review_packet_sha256',
                      'decision_counts','complete','independence_attested','accepted_groups',
                      'experimental_training_candidate_ids')}
    return assemble(fresh,reviews)


def prepare_automated():
    from phase7_round2_auto_audit import audited_candidates
    fresh,auto_audit=audited_candidates()
    return assemble(fresh,{},auto_audit)


def assemble(fresh,reviews,auto_audit=None):
    missing=set(); binding=set()
    for r in fresh:
        a=strict_load(r['messages'][-1]['content'])
        if a['tool']=='clarify':
            missing.update(a['arguments']['missing'])
        if a['tool']=='cite':
            binding.add((a['arguments']['claim_id'],a['arguments']['evidence_id']))
    tasks=Counter(r['task'] for r in fresh)
    if missing!=FIN_FIELDS or binding!={(c,e) for c in ('A','B') for e in ('E1','E2')} or not {
        'projection','missing_inputs','supported_evidence','retrieve_guidance',
        'unsupported_market_size','conflicting_evidence'} <= set(tasks):
        raise ValueError('Reviewed group coverage insufficient; revise and review missing capabilities')
    rows=list(build())
    original=audit(rows)
    old=replay(rows)
    validation=[r for r in rows if r['split']=='validation']
    evals=evaluation_sets(rows)
    train=old+fresh
    norm=lambda r:' '.join(r['messages'][1]['content'].casefold().split())
    ids=set();groups=set();prompts=set()
    for r in train:
        if r['id'] in ids or norm(r) in prompts or not valid_contract(strict_load(r['messages'][-1]['content'])):
            raise ValueError('Invalid or duplicate training row')
        ids.add(r['id']);groups.add(r['group_id']);prompts.add(norm(r))
    reserved=[*validation,*[r for cohort in evals.values() for r in cohort]]
    if any(r['id'] in ids or r['group_id'] in groups or norm(r) in prompts for r in reserved):
        raise ValueError('Exact training/evaluation overlap')
    receipt={'schema':1,'model':MODEL,'revision':REVISION,
             'initial_adapter_archive_sha256':ZIP_SHA256,'initial_adapter_weights_sha256':WEIGHTS_SHA256,
             'settings':dict(SETTINGS),'original_dataset_sha256':original['sha256'],
             'reviews':reviews,'replay_rows':len(old),'reviewed_candidate_rows':len(fresh),'training_rows':len(train),
             'replay_families':sorted({r['group_id'] for r in old}),
             'replay_task_counts':dict(Counter(r['task'] for r in old)),
             'candidate_task_counts':dict(tasks),
             'training_sha256':digest(train),'validation_rows':len(validation),'validation_sha256':digest(validation),
             'evaluation':{n:{'rows':len(g),'sha256':digest(g)} for n,g in evals.items()},
             'production_approved':False,
             'limitations':['Reviewer identity and independence self-attested, not independently verified.',
                            'Replay is previously used, automatically audited synthetic data, not human-reviewed.',
                            'Evaluation cohorts are fictional development diagnostics, not independent gold.',
                            'Exact overlap checks do not prove semantic independence.']}
    if auto_audit is not None:
        receipt.update(admission_mode='automated_synthetic_experimental',independently_reviewed=False,
                       reviews={},reviewed_candidate_rows=0,automated_candidate_rows=len(fresh),
                       automated_audit=auto_audit)
        receipt['limitations'][0]='No independent human review; experimental automated admission only.'
    return train,validation,evals,receipt


def prepare_files(contrast,remediation):
    return prepare({'contrast_training':read_review(contrast),'remediation_training':read_review(remediation)})


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('contrast_review',type=Path)
    p.add_argument('remediation_review',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    _,_,_,receipt=prepare_files(a.contrast_review,a.remediation_review)
    with a.output.open('x') as f:
        json.dump(receipt,f,indent=2,allow_nan=False)
