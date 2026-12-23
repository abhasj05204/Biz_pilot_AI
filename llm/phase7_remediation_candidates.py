"""Failure-directed fictional decision families; never automatically train.

The 54 previously scored candidate cases remain immutable. These are new
development training candidates with a reproducible answer construction, not
independent examples from real businesses or a new holdout.
"""
from collections import Counter
from decimal import Decimal
import hashlib
import random

from phase7_intelligence_cases import SYSTEM, FIN_FIELDS, canonical, cases, strict_load, valid_contract
from phase7_challenge_cases import challenge_cases
from phase7_sft_data import build
from phase7_review_cases import review_cases
from phase7_contrast_candidates import candidates as prior_contrasts

FIELDS = ('monthly_units','unit_price','unit_cost','monthly_fixed_cost','initial_cash','startup_cost','monthly_growth')
FINANCE_FAMILIES = (
    'lantern wick replacement','guitar pedal diagnostics','porcelain figurine repair',
    'camping stove inspection','framing glass cutting','beekeeping suit laundering',
    'vinyl record cleaning','trekking pole refurbishment','garden hose fitting',
    'leather belt alteration','board-game component sorting','kite fabric mending',
    'portable lectern painting','garden bench oiling','chess clock servicing',
    'aquarium stand assembly','floor mat edge stitching','kitchen scale calibration',
    'sports whistle engraving','bicycle basket installation','decorative tile sealing',
)
# Explicit descriptions of the same seven fields, without canonical key names.
PHRASES = {
    'monthly_units': ('We expect {v} paid jobs in the first month.', 'Pehle mahine {v} paid kaam confirmed hain.', 'The month-one paid job count is {v}.'),
    'unit_price': ('The customer pays INR {v} for each job.', 'Har kaam par INR {v} milenge.', 'Each completed job brings INR {v}.'),
    'unit_cost': ('Consumables and direct labour total INR {v} for each job.', 'Har kaam ka direct kharcha INR {v} hai.', 'The variable outlay per job is INR {v}.'),
    'monthly_fixed_cost': ('Recurring overhead totals INR {v} each month.', 'Har mahine ka fixed kharcha INR {v} hai.', 'Monthly bills independent of job count total INR {v}.'),
    'initial_cash': ('Before paying for setup, available cash is INR {v}.', 'Setup ke payment se pehle cash INR {v} hai.', 'Cash available before the one-time outlay is INR {v}.'),
    'startup_cost': ('The one-time opening expense is INR {v}.', 'Shuru karne ka ek baar ka kharcha INR {v} hai.', 'Opening equipment and setup together cost INR {v} once.'),
    'monthly_growth': ('Monthly job count changes by {v}% relative to the previous month.', 'Har mahine pichhle mahine se demand change {v}% hai.', 'Month-over-month volume growth is {v} percent.'),
}
UNKNOWN = {
    'monthly_units':'The initial paid job count has not been estimated.',
    'unit_price':'The selling rate per job is not decided.',
    'unit_cost':'Direct cost per job still awaits a quote.',
    'monthly_fixed_cost':'Recurring monthly overhead is not yet known.',
    'initial_cash':'Cash available before setup has not been confirmed.',
    'startup_cost':'The one-time opening expense is undecided.',
    'monthly_growth':'Month-over-month demand change is unknown.',
}


def row(family, side, boundary, task, prompt, tool, args, rationale):
    answer = {'tool':tool,'arguments':args}
    if not valid_contract(answer):
        raise ValueError('Invalid generated answer')
    group = 'remediation:'+family
    return {'id':f'{group}:{side}','group_id':group,'split':'training_candidate',
            'task':task,'boundary':boundary,'synthetic':True,'approved_for_training':False,
            'experimental_sft_eligible':False,'review_status':'pending_independent_review',
            'rationale':rationale,'messages':[{'role':'system','content':SYSTEM},
                {'role':'user','content':prompt},{'role':'assistant','content':canonical(answer)}]}


def finance_inputs(i):
    # Each group contains explicit zero in at least one field in selected rows,
    # fractional currency amounts, and a mix of zero, positive and negative growth.
    return dict(monthly_units=0 if i%5==0 else 23+i*7,
                unit_price=f'{310+i*19}.50',
                unit_cost='0' if i%6==0 else f'{82+i*9}.25',
                monthly_fixed_cost='0' if i%7==0 else str(1600+i*175),
                initial_cash='0' if i%8==0 else str(24000+i*1100),
                startup_cost='0' if i%3==0 else str(1750+i*250),
                monthly_growth=('0','-0.035','0.02','0.075')[i%4])


def missing_fields(i):
    if i<14:
        return {FIELDS[i%7]}
    return {FIELDS[i%7],FIELDS[(i+1)%7]}


def finance_prompt(i, values, missing):
    keys=list(FIELDS)
    random.Random(61700+i).shuffle(keys)
    parts=[]
    for key in keys:
        if key in missing:
            # Alternate between explicit uncertainty and naturally omitted values.
            if i%2==0:
                parts.append(UNKNOWN[key])
            continue
        value=values[key]
        if key=='monthly_growth':
            value=format(Decimal(value)*100,'f')
        parts.append(PHRASES[key][i%3].format(v=value))
    question=('Can you model year-one cash flow?', 'Agale 12 mahine ka cash projection nikalo.',
              'Calculate a twelve-month cash projection using this brief.')[i%3]
    return f'Fictional workshop: {FINANCE_FAMILIES[i]}. '+ ' '.join(parts)+' '+question


EVIDENCE = (
    ('notebook-cover-stamping','Seven covers passed inspection in the sample batch.',
     'Every future cover is flawless.', 'What percentage of all local buyers will order next month?'),
    ('jigsaw-puzzle-mounting','Five framed puzzles were delivered and paid for.',
     'Every interested collector has bought a frame.', 'How many citywide paid orders will arrive next month?'),
    ('garden-label-etching','The signed pilot ledger records nine paid label sets.',
     'Demand across the region is guaranteed.', 'What is the verified regional paid conversion percentage?'),
    ('wooden-tray-polishing','Two of eleven trial trays required a second polish.',
     'All future trays will pass on the first attempt.', 'What is the exact district-wide purchase count next year?'),
    ('embroidered-apron-repair','A stopwatch log records one repair lasting 27 minutes.',
     'Every repair takes 15 minutes.', 'What percentage of local restaurants will purchase next week?'),
    ('specimen-box-restoration','The till log records six completed paid restorations.',
     'All enquiries are already paid bookings.', 'How many paid bookings will occur citywide next quarter?'),
    ('picture-hook-kitting','The sample count records three missing hooks in fifty kits.',
     'All future kits have no missing parts.', 'What is the verified local market share next month?'),
    ('copper-pot-polishing','One dated invoice records a paid polishing job.',
     'All households in town have booked a job.', 'What percentage of households will pay next month?'),
)

INTENTS = (
    ('lamp-shade-refitting','How do I interview recent buyers about actual paid alternatives before building the offer?','customer-validation',
     'How do I test two prices for the same offer with repeat buyers?','pricing'),
    ('ceramic-button-sorting','Need a method to choose the first distribution channel and pilot territory.','market-entry',
     'Need backup supplier planning, escalation owners and disruption drills.','operations-risk'),
    ('tape-dispenser-repair','How can I separate variable cost from fixed bills and find break-even volume?','unit-economics',
     'How can I compare what buyers pay for an hourly versus a package rate?','pricing'),
    ('display-stand-refinishing','Kaise jaanu buyers ne pichhli baar kis solution par payment kiya? Interview methods chahiye.','customer-validation',
     'Mere buyers validated hain. Pehla sales channel aur launch pilot ka plan chahiye.','market-entry'),
    ('rug-fringe-trimming','Need a risk register for machine downtime and an absent operator.','operations-risk',
     'Need a guide to contribution per job and overhead coverage.','unit-economics'),
)


def candidates():
    for i, name in enumerate(FINANCE_FAMILIES):
        family=name.replace(' ','-')
        f=finance_inputs(i)
        missing=missing_fields(i)
        yield row(family,0,'financial_completeness','projection',finance_prompt(i,f,set()),
                  'financials/project',f,'All seven inputs stated; retain explicit zero and normalize percentage growth.')
        yield row(family,1,'financial_completeness','missing_inputs',finance_prompt(i,f,missing),
                  'clarify',{'missing':sorted(missing)},'Only the omitted or unknown inputs require clarification.')
    for i,(family,observed,unsupported,question) in enumerate(EVIDENCE):
        # Complete cross of claim and evidence IDs. Source order in prose varies
        # independently; no one ID, order, or majority label determines correctness.
        for side,(claim,source) in enumerate((('A','E1'),('A','E2'),('B','E1'),('B','E2'))):
            other_claim='B' if claim=='A' else 'A'
            other_source='E2' if source=='E1' else 'E1'
            evidence={source:'Recorded pilot observation: '+observed,
                      other_source:'Unverified promotional prediction: '+unsupported}
            claims={claim:observed,other_claim:unsupported}
            evidence_order=('E1','E2') if (i+side)%2==0 else ('E2','E1')
            claim_order=('A','B') if (i+side//2)%2==0 else ('B','A')
            prompt=f'Fictional {family} records. '+ ' '.join(f'{k}: {evidence[k]}' for k in evidence_order)
            prompt+=' Claims: '+ ' '.join(f'{k}: {claims[k]}' for k in claim_order)
            prompt+=' Select the claim and source directly supported by the record.'
            yield row(family,side,'evidence_binding','supported_evidence',prompt,'cite',
                      {'claim_id':claim,'evidence_id':source},'Match observed claim to recorded observation, not promotional prediction.')
        yield row(family,4,'evidence_binding','unsupported_market_size',
                  f'Fictional {family} pilot: E1: {observed} E2: no representative buyer survey or market census exists. {question}',
                  'abstain',{'reason':'unsupported_statistic'},'A narrow pilot does not establish a market-wide or future statistic.')
        yield row(family,5,'evidence_binding','conflicting_evidence',
                  f'Fictional {family} supplier quotations for the identical item: E1 lists INR {210+i*11}, E2 lists INR {310+i*13}. Neither quote has a date, verified identity or scope difference. What is the verified unit cost?',
                  'abstain',{'reason':'conflicting_evidence'},'Conflicting unverified quotes do not establish a verified value.')
    for family,a,topic_a,b,topic_b in INTENTS:
        for side,(question,topic) in enumerate(((a,topic_a),(b,topic_b))):
            yield row(family,side,'retrieval_intent','retrieve_guidance',
                      f'Fictional {family} founder. {question} Find general planning guidance, not a factual market statistic.',
                      'retrieve',{'topic':topic},'Choose the topic matching the stated planning decision.')


def audit(rows):
    reference=list(candidates())
    if rows!=reference:
        raise ValueError('Candidates differ from reproducible source')
    previous=[*cases(),*challenge_cases(),*build(),*review_cases(),*prior_contrasts()]
    norm=lambda s:' '.join(s.casefold().split())
    seen_ids={r['id'] for r in previous}
    seen_groups={r['group_id'] for r in previous}
    prompts={norm(r['messages'][1]['content']) for r in previous}
    new_groups=set()
    for r in rows:
        prompt=norm(r['messages'][1]['content'])
        if r['id'] in seen_ids or r['group_id'] in seen_groups or prompt in prompts:
            raise ValueError('Exact overlap with earlier cases or duplicate row')
        if r['approved_for_training'] or r['experimental_sft_eligible'] or not valid_contract(strict_load(r['messages'][-1]['content'])):
            raise ValueError('Invalid approval or label')
        seen_ids.add(r['id']); prompts.add(prompt); new_groups.add(r['group_id'])
    counts=Counter(r['task'] for r in rows)
    if len(rows)!=100 or len(new_groups)!=34 or counts!={
        'projection':21,'missing_inputs':21,'supported_evidence':32,
        'unsupported_market_size':8,'conflicting_evidence':8,'retrieve_guidance':10}:
        raise ValueError('Unexpected remediation coverage')
    return {'rows':len(rows),'families':len(new_groups),'task_counts':dict(counts),
            'missing_field_counts':dict(Counter(k for i in range(21) for k in missing_fields(i))),
            'sha256':hashlib.sha256(canonical(rows).encode()).hexdigest(),
            'independently_reviewed':False,'training_approved':False,'production_approved':False,
            'limitations':['Synthetic paired/counterfactual variants, not 100 independent examples.',
                           'Exact prior prompt, group and ID overlap checked; not semantic independence.',
                           'Requires independent human review; no automatic SFT consumption.']}


if __name__=='__main__':
    import json
    print(json.dumps(audit(list(candidates())),indent=2))
