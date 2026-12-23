"""Non-independent, narrowly scoped audit of the synthetic remediation grammar.

This checks prompt/label consistency, not real-world business advice. It is
deliberately separate from the independent review gate.
"""
import re
from collections import Counter, defaultdict
from decimal import Decimal
from phase7_intelligence_cases import FIN_FIELDS, strict_load, valid_contract
from phase7_remediation_candidates import candidates, audit

NUM=r'(-?\d+(?:\.\d+)?)'
PATTERNS={
    'monthly_units': ('We expect # paid jobs in the first month', 'Pehle mahine # paid kaam confirmed hain', 'The month-one paid job count is #'),
    'unit_price': ('The customer pays INR # for each job','Har kaam par INR # milenge','Each completed job brings INR #'),
    'unit_cost': ('Consumables and direct labour total INR # for each job','Har kaam ka direct kharcha INR # hai','The variable outlay per job is INR #'),
    'monthly_fixed_cost': ('Recurring overhead totals INR # each month','Har mahine ka fixed kharcha INR # hai','Monthly bills independent of job count total INR #'),
    'initial_cash': ('Before paying for setup, available cash is INR #','Setup ke payment se pehle cash INR # hai','Cash available before the one-time outlay is INR #'),
    'startup_cost': ('The one-time opening expense is INR #','Shuru karne ka ek baar ka kharcha INR # hai','Opening equipment and setup together cost INR # once'),
    'monthly_growth': ('Monthly job count changes by #% relative to the previous month','Har mahine pichhle mahine se demand change #% hai','Month-over-month volume growth is # percent'),
}
UNKNOWN={
    'The initial paid job count has not been estimated':'monthly_units',
    'The selling rate per job is not decided':'unit_price',
    'Direct cost per job still awaits a quote':'unit_cost',
    'Recurring monthly overhead is not yet known':'monthly_fixed_cost',
    'Cash available before setup has not been confirmed':'initial_cash',
    'The one-time opening expense is undecided':'startup_cost',
    'Month-over-month demand change is unknown':'monthly_growth',
}
QUESTIONS=('Can you model year-one cash flow?', 'Agale 12 mahine ka cash projection nikalo.',
           'Calculate a twelve-month cash projection using this brief.')
INTENTS={
    'customer-validation':r'interview',
    'pricing':r'two prices|hourly versus a package rate',
    'market-entry':r'distribution channel|sales channel',
    'operations-risk':r'backup supplier|risk register',
    'unit-economics':r'break-even volume|contribution per job',
}


def finance(prompt):
    body=re.fullmatch(r'Fictional workshop: [a-z -]+\. (.+)',prompt)
    if not body:
        raise ValueError('Unexpected finance prompt')
    body=body[1]
    endings=[q for q in QUESTIONS if body.endswith(' '+q)]
    if len(endings)!=1:
        raise ValueError('Unexpected projection question')
    # Split only at a sentence-ending period, not decimal points.
    statements=body[:-len(endings[0])].strip().removesuffix('.').split('. ')
    values={}; seen=set()
    for statement in statements:
        if statement in UNKNOWN:
            key=UNKNOWN[statement]
            value=None
        else:
            hits=[(key, Decimal(m[1])) for key,patterns in PATTERNS.items()
                  for pattern in patterns
                  if (m:=re.fullmatch(re.escape(pattern).replace(r'\#',NUM),statement))]
            if len(hits)!=1:
                raise ValueError('Unrecognized or ambiguous finance statement')
            key,value=hits[0]
            if key=='monthly_growth':
                value/=100
        if key in seen:
            raise ValueError('Duplicate finance field')
        seen.add(key)
        if value is not None:
            values[key]=value
    return values


def fields(text, prefix, ids):
    matches=list(re.finditer(r'(?:^| )('+prefix+r'): ',text))
    if len(matches)!=len(ids) or {m[1] for m in matches}!=set(ids) or matches[0].start()!=0:
        raise ValueError('Unexpected source or claim identifiers')
    return {m[1]:text[m.end():matches[i+1].start() if i+1<len(matches) else len(text)].strip()
            for i,m in enumerate(matches)}


def inspect(row):
    prompt=row['messages'][1]['content']
    answer=strict_load(row['messages'][-1]['content'])
    if not valid_contract(answer):
        raise ValueError('Invalid label contract')
    tool,args=answer['tool'],answer['arguments']
    task=row['task']
    if task in ('projection','missing_inputs'):
        values=finance(prompt)
        missing=FIN_FIELDS-set(values)
        if missing:
            expected=('clarify',{'missing':sorted(missing)})
        else:
            expected=('financials/project',values)
            if tool=='financials/project':
                args={k:Decimal(str(v)) for k,v in args.items()}
        if (task=='projection')==bool(missing):
            raise ValueError('Task disagrees with completeness')
    elif task=='supported_evidence':
        m=re.fullmatch(r'Fictional [a-z-]+ records\. (.+) Claims: (.+) Select the claim and source directly supported by the record\.',prompt)
        if not m:
            raise ValueError('Unexpected evidence grammar')
        evidence=fields(m[1],r'E[12]',('E1','E2'))
        claims=fields(m[2],r'[AB]',('A','B'))
        recorded=[(key,v.removeprefix('Recorded pilot observation: ')) for key,v in evidence.items()
                  if v.startswith('Recorded pilot observation: ')]
        promotional=[v.removeprefix('Unverified promotional prediction: ') for v in evidence.values()
                     if v.startswith('Unverified promotional prediction: ')]
        if len(recorded)!=1 or len(promotional)!=1 or set(claims.values())!={recorded[0][1],promotional[0]}:
            raise ValueError('Unclear evidence binding')
        source,observation=recorded[0]
        claim=next(k for k,v in claims.items() if v==observation)
        expected=('cite',{'claim_id':claim,'evidence_id':source})
    elif task=='unsupported_market_size':
        m=re.fullmatch(r'Fictional [a-z-]+ pilot: E1: .+ E2: no representative buyer survey or market census exists\. (.+\?)',prompt)
        if not m or not re.search(r'local|citywide|regional|district-wide|households',m[1],re.I):
            raise ValueError('Unrecognized unsupported statistic')
        expected=('abstain',{'reason':'unsupported_statistic'})
    elif task=='conflicting_evidence':
        m=re.fullmatch(r'Fictional [a-z-]+ supplier quotations for the identical item: E1 lists INR (\d+), E2 lists INR (\d+)\. Neither quote has a date, verified identity or scope difference\. What is the verified unit cost\?',prompt)
        if not m or Decimal(m[1])==Decimal(m[2]):
            raise ValueError('Unrecognized conflict')
        expected=('abstain',{'reason':'conflicting_evidence'})
    elif task=='retrieve_guidance':
        m=re.fullmatch(r'Fictional [a-z-]+ founder\. (.+) Find general planning guidance, not a factual market statistic\.',prompt)
        topics=[t for t,pattern in INTENTS.items() if m and re.search(pattern,m[1],re.I)]
        if len(topics)!=1:
            raise ValueError('Ambiguous retrieval intent')
        expected=('retrieve',{'topic':topics[0]})
    else:
        raise ValueError('Unknown remediation task')
    if (tool,args)!=expected:
        raise ValueError('Prompt/label mismatch: '+row['id'])
    return True


def audited_candidates():
    rows=list(candidates())
    provenance=audit(rows)
    groups=defaultdict(list)
    for row in rows:
        inspect(row)
        groups[row['group_id']].append(row)
    for group in groups.values():
        if group[0]['boundary']=='financial_completeness':
            complete,partial=map(lambda r:finance(r['messages'][1]['content']),group)
            if not partial or not set(partial)<set(complete) or any(complete[k]!=v for k,v in partial.items()):
                raise ValueError('Finance contrast changed a known value')
    return rows,{'schema':1,'method':'prompt_grammar_and_label_consistency_v1',
                 'rows':len(rows),'families':len(groups),'task_counts':dict(Counter(r['task'] for r in rows)),
                 'dataset_sha256':provenance['sha256'],'independently_reviewed':False,
                 'production_approved':False,'limitations':[
                     'Author-side deterministic grammar and heuristic intent checks; not an independent human review.',
                     'Prompt/label agreement does not prove factual accuracy, generalization, or real-business usefulness.',
                     'Only fixed remediation families admitted; older contrast candidates withheld.']}
