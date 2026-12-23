"""Prepare and check a private human-review packet without granting release approval.

A reviewer explicitly records a disposition and rationale for each immutable
candidate. A receipt is an attestation, not proof of reviewer independence.
No existing training runner consumes this receipt automatically.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

from phase7_intelligence_cases import canonical, strict_load
from phase7_contrast_candidates import candidates, audit as audit_contrasts
from phase7_review_cases import review_cases, audit as audit_review
from phase7_remediation_candidates import candidates as remediation, audit as audit_remediation
from phase7_round2_eval_cases import audited as round2_evaluation


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def dataset(cohort):
    if cohort == 'contrast_training':
        rows = list(candidates())
        audit_contrasts(rows)
    elif cohort == 'remediation_training':
        rows = list(remediation())
        audit_remediation(rows)
    elif cohort == 'round2_evaluation':
        rows = round2_evaluation()
    elif cohort == 'review_evaluation':
        rows = review_cases()
        audit_review(rows)
    else:
        raise ValueError('Unknown cohort')
    return rows


def packet(cohort):
    rows = dataset(cohort)
    return {
        'schema':1, 'cohort':cohort, 'dataset_sha256':digest(rows),
        'reviewer':'', 'independence_attested':False,
        'instructions':[
            'Review the prompt, exact tool arguments and rationale; verify missing versus explicit zero, source boundaries and intended action.',
            'Use accept only for unambiguous correct labels; reject unsupported or ambiguous labels; request_revision for correctable issues.',
            'Record a specific rationale. Do not rewrite the immutable candidate in this packet.',
            'Do not claim independence unless you are independent of the candidate author.',
            ('All members of each remediation group must pass; review_evaluation can never be training data.'
             if cohort == 'remediation_training' else
             'Round-two evaluation rows can never be training data.' if cohort == 'round2_evaluation' else
             'Both training contrast members must pass; review_evaluation can never be training data.'),
        ],
        'entries':[{'id':r['id'],'row_sha256':digest(r),'candidate':r,
                    'decision':'pending','review_notes':''} for r in rows],
    }


def check(review):
    if not isinstance(review,dict) or set(review) != {'schema','cohort','dataset_sha256','reviewer',
                                                      'independence_attested','instructions','entries'}:
        raise ValueError('Unexpected packet structure')
    cohort = review['cohort']
    rows = dataset(cohort)
    original = packet(cohort)
    if type(review['schema']) is not int or review['schema']!=1 or review['dataset_sha256']!=digest(rows):
        raise ValueError('Dataset receipt mismatch')
    if review['instructions']!=original['instructions']:
        raise ValueError('Review instructions changed')
    reviewer=review['reviewer']
    if not isinstance(reviewer,str) or len(reviewer)>200 or type(review['independence_attested']) is not bool:
        raise ValueError('Invalid reviewer attestation')
    expected = {r['id']:r for r in rows}
    entries = review['entries']
    if not isinstance(entries,list) or len(entries)!=len(rows):
        raise ValueError('Incomplete review entries')
    decisions, groups = {}, defaultdict(list)
    for part in entries:
        if not isinstance(part,dict) or set(part)!={'id','row_sha256','candidate','decision','review_notes'}:
            raise ValueError('Unexpected review entry')
        id_=part['id']
        if not isinstance(id_,str) or id_ not in expected or id_ in decisions:
            raise ValueError('Unknown or duplicate review ID')
        row=expected[id_]
        if part['row_sha256']!=digest(row) or canonical(part['candidate'])!=canonical(row):
            raise ValueError('Candidate modified after export')
        disposition=part['decision']; note=part['review_notes']
        if disposition not in ('pending','accept','reject','request_revision') or not isinstance(note,str) or len(note)>4000:
            raise ValueError('Invalid review decision')
        if disposition!='pending' and (not reviewer.strip() or len(note.strip())<12):
            raise ValueError('Completed disposition requires reviewer and specific notes')
        decisions[id_]=disposition
        groups[row['group_id']].append(id_)
    counts=Counter(decisions.values())
    complete=counts['pending']==0
    accepted_groups=sorted(g for g, members in groups.items() if all(decisions[i]=='accept' for i in members))
    attested=bool(reviewer.strip() and review['independence_attested'])
    # No partial packet can be exported into an experimental run.
    eligible = sorted(i for g in accepted_groups for i in groups[g]) if complete and attested and cohort in ('contrast_training','remediation_training') else []
    return {'cohort':cohort,'dataset_sha256':digest(rows),'review_packet_sha256':digest(review),
            'rows':len(rows),'decision_counts':{k:counts[k] for k in ('pending','accept','reject','request_revision')},
            'complete':complete,'independence_attested':attested,
            'accepted_groups':accepted_groups,'experimental_training_candidate_ids':eligible,
            'training_performed':False,'production_approved':False,
            'limitations':['Reviewer identity and independence are self-attested, not verified.',
                           'Acceptance is not automatic training or release approval.',
                           'Review-evaluation rows always remain excluded from training.']}


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest='command',required=True)
    export=sub.add_parser('export')
    export.add_argument('cohort',choices=('contrast_training','remediation_training','review_evaluation','round2_evaluation'))
    export.add_argument('output',type=Path)
    verify=sub.add_parser('check')
    verify.add_argument('input',type=Path)
    args=parser.parse_args()
    if args.command=='export':
        with args.output.open('x') as f:
            json.dump(packet(args.cohort),f,indent=2,ensure_ascii=False,allow_nan=False)
    else:
        if args.input.stat().st_size>4*1024*1024:
            raise ValueError('Oversized review packet')
        print(json.dumps(check(strict_load(args.input.read_text())),indent=2))
