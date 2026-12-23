"""Offline verification of a round-two result; no deserialization or inference."""
import argparse
import json
from pathlib import Path
import zipfile

from phase6_verify_gpu_result import require, read_json, verify_adapter
from phase7_round2_plan import prepare_files
from phase7_round2_train import RESULT_MEMBERS,summarize,validation_summary
from phase7_gpu_compare import digest
from phase7_candidate_gpu_eval import WEIGHTS_SHA256
from phase7_intelligence_cases import canonical


def verify_metrics(metrics,receipt,evals):
    require(canonical(metrics['config'])==canonical(receipt),'Training receipt mismatch')
    require(metrics['production_approved'] is False and metrics['training_performed'] is True,
            'Unexpected run flags')
    require(metrics['trainable_parameters']==18464768 and metrics['epochs_completed']==receipt['settings']['epochs'],
            'Unexpected trainable parameter count or incomplete epochs')
    summary=validation_summary(metrics['history'])
    require(canonical(summary)==canonical(metrics['validation']),'Validation mismatch')
    computed=summarize(evals,metrics['predictions'])
    require(canonical(computed)==canonical(metrics['cohorts']),'Prediction score mismatch')
    return {'validation':summary,'cohorts':computed}


def verify(archive,contrast,remediation):
    return verify_prepared(archive,prepare_files(contrast,remediation))


def verify_prepared(archive,prepared):
    _,_,evals,receipt=prepared
    require(archive.is_file() and archive.stat().st_size<=128*1024**2,'Missing or oversized result')
    with zipfile.ZipFile(archive) as z:
        require(len(z.infolist())==len(RESULT_MEMBERS) and set(z.namelist())==set(RESULT_MEMBERS),
                'Unexpected/duplicate result members')
        require(sum(info.file_size for info in z.infolist())<=128*1024**2,'Oversized uncompressed result')
        require(canonical(read_json(z,'run_receipt.json'))==canonical(receipt),'Incorrect run receipt')
        checked=verify_metrics(read_json(z,'metrics.json'),receipt,evals)
        adapter=verify_adapter(z)
        require(adapter['parameter_count']==18464768,'Unexpected adapter parameter count')
        require(adapter['sha256']!=WEIGHTS_SHA256,'Returned adapter unchanged from initialization')
        require(z.testzip() is None,'Invalid ZIP CRC')
    return {'result_sha256':digest(archive),'adapter':adapter,'config':receipt,**checked,
            'verification':{'scores_recomputed':True,'inference_reproduced':False,'gpu_attested':False},
            'production_approved':False,
            'limitations':['Result consistency only, not independent evidence of training or GPU execution.',
                           'Both round-one and round-two predictions are recorded by the submitted run.',
                           'Developer-authored evaluation labels require independent review.']}


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('archive','contrast_review','remediation_review','output'):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    result=verify(a.archive,a.contrast_review,a.remediation_review)
    with a.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False)
