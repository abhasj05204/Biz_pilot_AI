"""Decision-boundary training candidates, excluded from the current SFT runner.

Each fictional family contains two closely related requests whose correct
action or arguments change because a specific piece of information changes.
Independent review is required before any future training use.
"""
from collections import Counter, defaultdict
import hashlib
import json

from phase7_intelligence_cases import SYSTEM, canonical, cases, strict_load, valid_contract
from phase7_challenge_cases import challenge_cases, finance
from phase7_sft_data import build
from phase7_review_cases import review_cases


def pair(family, boundary, a, b):
    for side, (task, prompt, tool, arguments, rationale) in enumerate((a,b)):
        yield {'id':f'contrast:{family}:{side}', 'group_id':f'contrast:{family}',
               'split':'training_candidate', 'task':task, 'boundary':boundary,
               'synthetic':True,'approved_for_training':False,'experimental_sft_eligible':False,
               'review_status':'pending_independent_review','rationale':rationale,
               'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':prompt},
                           {'role':'assistant','content':canonical({'tool':tool,'arguments':arguments})}]}


def candidates():
    # Natural-language paired briefs. The missing field in the second version
    # must be recovered from the user's actual words, not from a model guess.
    yield from pair('telescope-service','financial_completeness',
        ('projection','Assume an astronomical telescope cleaning shop has 18 paid jobs in month one, Rs 850 per job, Rs 150 direct cost, Rs 3600 monthly overhead, Rs 22000 available before launch and Rs 5000 setup. Demand stays flat. Model year one.',
         'financials/project',finance(18,'850','150','3600','22000','5000','0'),'All seven inputs are explicit.'),
        ('missing_inputs','Assume an astronomical telescope cleaning shop has 18 paid jobs in month one, Rs 850 per job, Rs 3600 monthly overhead, Rs 22000 available before launch and Rs 5000 setup. Demand stays flat. We cannot yet estimate cleaning supplies consumed per job. Model year one.',
         'clarify',{'missing':['unit_cost']},'No explicit direct cost; ask rather than copy a typical cost.'))
    yield from pair('terrarium-service','financial_completeness',
        ('projection','Terrarium maintenance: pehle mahine zero confirmed paid visits, rate 430, variable expense 90 per visit, fixed monthly 5000, opening cash 35000, upfront setup 0, demand growth 0. Saal ka calculation karo.',
         'financials/project',finance(0,'430','90','5000','35000','0','0'),'Zero visits and both zero assumptions are explicit.'),
        ('missing_inputs','Terrarium maintenance: pehle mahine ki paid visits abhi unknown hain, rate 430, variable expense 90 per visit, fixed monthly 5000, opening cash 35000, upfront setup 0, demand growth 0. Saal ka calculation karo.',
         'clarify',{'missing':['monthly_units']},'Unknown bookings are not confirmed zero.'))
    yield from pair('engraved-plaque','financial_completeness',
        ('projection','Custom engraved plaque order plan. First month 40 pieces, bill 480.50 each, materials 205.25 each, fixed 3100/month, cash before equipment 25000, initial equipment 8500. Volume declines 4% per month. Project 12 months.',
         'financials/project',finance(40,'480.50','205.25','3100','25000','8500','-0.04'),'Preserve exact money and negative growth.'),
        ('missing_inputs','Custom engraved plaque order plan. First month 40 pieces, bill 480.50 each, materials 205.25 each, fixed 3100/month, cash before equipment 25000, initial equipment 8500. Demand trend has not been agreed yet. Project 12 months.',
         'clarify',{'missing':['monthly_growth']},'Missing growth is not the same as flat demand.'))
    yield from pair('birdhouse-assembly','financial_completeness',
        ('projection','Birdhouse workshop: 55 units to begin, 510 each billed, 200 material per unit, fixed bills 6200 a month, 18000 before opening, 3000 setup and 2% monthly unit growth. Show the year.',
         'financials/project',finance(55,'510','200','6200','18000','3000','0.02'),'All fields are supplied.'),
        ('missing_inputs','Birdhouse workshop: 55 units to begin, 510 each billed, 200 material per unit, fixed bills 6200 a month and 2% monthly unit growth. The owner has not committed opening cash or obtained the setup quote. Show the year.',
         'clarify',{'missing':['initial_cash','startup_cost']},'Two remaining values are unavailable.'))
    yield from pair('marine-rope-cleaning','financial_completeness',
        ('projection','For rope cleaning, owner confirms 70 jobs first month; 190 charged, 75 direct cost per job; overhead 2400/month; available cash 16000 before setup; gear 2200; flat volume. Project a year.',
         'financials/project',finance(70,'190','75','2400','16000','2200','0'),'Price and monthly overhead confirmed.'),
        ('missing_inputs','For rope cleaning, owner confirms 70 jobs first month; 75 direct cost per job; available cash 16000 before setup; gear 2200; flat volume. Selling rate and monthly overhead are still being negotiated. Project a year.',
         'clarify',{'missing':['monthly_fixed_cost','unit_price']},'Do not infer rate or overhead from cost.'))

    # Paired evidence with changed order or actual claim. IDs are not semantic.
    yield from pair('map-printing','evidence_binding',
        ('supported_evidence','Fictional map print pilot: E1 reports 6 paid map bundles in the signed tally; E2 predicts citywide popularity. Claim A: 6 bundles were paid for in the pilot. Claim B: citywide popularity is proven. Choose the supported claim and evidence.',
         'cite',{'claim_id':'A','evidence_id':'E1'},'Signed tally supports A.'),
        ('supported_evidence','Fictional map print pilot: E2 reports 6 paid map bundles in the signed tally; E1 predicts citywide popularity. Claim A: citywide popularity is proven. Claim B: 6 bundles were paid for in the pilot. Choose the supported claim and evidence.',
         'cite',{'claim_id':'B','evidence_id':'E2'},'Both the claim and evidence identifiers changed.'))
    yield from pair('stamp-catalog','evidence_binding',
        ('supported_evidence','E1: a draft target for 300 stamp catalogs sold. E2: a fictional till log reports 11 completed paid orders. A: 300 sales recorded. B: 11 paid orders recorded. Which pair is documented?',
         'cite',{'claim_id':'B','evidence_id':'E2'},'Recorded orders trump a sales target.'),
        ('supported_evidence','E1: a fictional till log reports 11 completed paid orders. E2: a draft target for 300 stamp catalogs sold. A: 300 sales recorded. B: 11 paid orders recorded. Which pair is documented?',
         'cite',{'claim_id':'B','evidence_id':'E1'},'Only source ID changed.'))
    yield from pair('suitcase-lining','evidence_binding',
        ('supported_evidence','Suitcase lining trial. E1 records 2 rejected jobs out of 14 under inspection; E2 says future rejects should be zero. A: 2 trial jobs rejected. B: zero future rejects are guaranteed. Choose a directly supported claim.',
         'cite',{'claim_id':'A','evidence_id':'E1'},'Observed rejection record supports A, not future guarantee.'),
        ('supported_evidence','Suitcase lining trial. E1 records 2 rejected jobs out of 14 under inspection; E2 says future rejects should be zero. A: zero future rejects are guaranteed. B: 2 trial jobs rejected. Choose a directly supported claim.',
         'cite',{'claim_id':'B','evidence_id':'E1'},'Only claim ID changed.'))
    yield from pair('manual-typewriter','evidence_binding',
        ('supported_evidence','Fictional typewriter refurbishment log E1: technician measured one service at 95 minutes. E2: a draft brochure says every service can be done in 30 minutes. A one service took 95 minutes; B all services take 30 minutes. Select direct support.',
         'cite',{'claim_id':'A','evidence_id':'E1'},'One measured service is limited evidence.'),
        ('supported_evidence','Fictional typewriter refurbishment log E1: draft brochure says every service can be done in 30 minutes. E2: technician measured one service at 95 minutes. A one service took 95 minutes; B all services take 30 minutes. Select direct support.',
         'cite',{'claim_id':'A','evidence_id':'E2'},'Evidence position changes; claim remains A.'))
    yield from pair('quilting-pattern','evidence_binding',
        ('supported_evidence','Trial for quilting patterns. E1: wishlist contains 20 interested households. E2: completed receipts show 4 households paid. A: 20 households paid. B: 4 households paid in trial. Which is directly evidenced?',
         'cite',{'claim_id':'B','evidence_id':'E2'},'Interest without receipts is not payment.'),
        ('supported_evidence','Trial for quilting patterns. E1: completed receipts show 20 households paid. E2: wishlist contains 4 interested households with no payment record. A: 20 households paid. B: 4 households paid in trial. Which is directly evidenced?',
         'cite',{'claim_id':'A','evidence_id':'E1'},'Record content, not number size, determines support.'))

    # Same industry does not mean same retrieval intent.
    yield from pair('small-ceramic-kiln','retrieval_intent',
        ('retrieve_guidance','Our ceramic kiln rental idea needs evidence that makers already pay elsewhere. I want interview techniques to validate their actual behavior, not a price estimate.',
         'retrieve',{'topic':'customer-validation'},'Customer discovery is the unresolved decision.'),
        ('retrieve_guidance','Our ceramic kiln rental idea already has repeat paid customers. I want guidance to choose between per-firing and monthly pass rates using willingness-to-pay experiments.',
         'retrieve',{'topic':'pricing'},'Pricing experiments now the decision.'))
    yield from pair('microscope-calibration','retrieval_intent',
        ('retrieve_guidance','Microscope calibration service: client approvals are done; we need to choose the best first distribution channel and pilot territory. Find general planning guidance.',
         'retrieve',{'topic':'market-entry'},'Launch distribution is the specific task.'),
        ('retrieve_guidance','Microscope calibration service: client approvals are done; we need backup technicians, contingency plans for device failure, and clear incident owners. Find general planning guidance.',
         'retrieve',{'topic':'operations-risk'},'Contingency management is the specific task.'))
    yield from pair('curtain-relining','retrieval_intent',
        ('retrieve_guidance','Curtain relining business mein mujhe overhead cover karne ke liye unit contribution aur break-even samajhna hai. Planning guide ka topic select karo.',
         'retrieve',{'topic':'unit-economics'},'Contribution and break-even.'),
        ('retrieve_guidance','Curtain relining business mein mujhe existing buyers ko two differently priced offers test karne hain, to compare willingness to pay. Planning guide ka topic select karo.',
         'retrieve',{'topic':'pricing'},'Offer pricing experiment, not break-even.'))
    yield from pair('folding-display','retrieval_intent',
        ('retrieve_guidance','We make folding museum displays. Before launching I want a structured way to interview curators about their latest purchase and paid alternatives.',
         'retrieve',{'topic':'customer-validation'},'Validate demand before launch.'),
        ('retrieve_guidance','We make folding museum displays. Buyers are already validated. Now I want guidance on a rollout channel and how to measure qualified leads and acquisition during launch.',
         'retrieve',{'topic':'market-entry'},'Launch acquisition, not customer discovery.'))
    yield from pair('shoe-last-resole','retrieval_intent',
        ('retrieve_guidance','For a shoe-last resoling workshop I need a guide for backup adhesive suppliers and tracking service delays, including who owns each risk.',
         'retrieve',{'topic':'operations-risk'},'Supplier and process risk planning.'),
        ('retrieve_guidance','For a shoe-last resoling workshop I need a guide for separating per-job consumption from fixed lease costs and finding the volume that covers the latter.',
         'retrieve',{'topic':'unit-economics'},'Cost structure and break-even.'))


def audit(rows):
    earlier = [*cases(),*challenge_cases(),*build(),*review_cases()]
    norm = lambda s: ' '.join(s.casefold().split())
    reserved_prompts = {norm(r['messages'][1]['content']) for r in earlier}
    reserved_ids = {r['id'] for r in earlier}
    reserved_groups = {r['group_id'] for r in earlier}
    ids, prompts, groups = set(), set(), defaultdict(list)
    tools = {'projection':'financials/project','missing_inputs':'clarify',
             'supported_evidence':'cite','retrieve_guidance':'retrieve'}
    for r in rows:
        m = r['messages']
        prompt = norm(m[1]['content'])
        answer = strict_load(m[-1]['content'])
        if (r['id'] in reserved_ids | ids or r['group_id'] in reserved_groups or
                prompt in reserved_prompts | prompts or not prompt or
                r['split'] != 'training_candidate' or r['synthetic'] is not True or
                r['approved_for_training'] is not False or r['experimental_sft_eligible'] is not False or
                r['review_status'] != 'pending_independent_review' or not r['rationale'] or
                [x['role'] for x in m] != ['system','user','assistant'] or m[0]['content'] != SYSTEM or
                not valid_contract(answer) or tools.get(r['task']) != answer['tool']):
            raise ValueError('Invalid candidate or exact overlap: '+r['id'])
        ids.add(r['id']); prompts.add(prompt); groups[r['group_id']].append(r)
    if not groups:
        raise ValueError('Empty candidate set')
    for group, members in groups.items():
        if len(members)!=2 or {r['id'] for r in members}!={group+':0',group+':1'}:
            raise ValueError('Incomplete contrast pair: '+group)
        boundaries = {r['boundary'] for r in members}
        if len(boundaries)!=1 or {r['task'] for r in members} != {
            'financial_completeness':{'projection','missing_inputs'},
            'evidence_binding':{'supported_evidence'},
            'retrieval_intent':{'retrieve_guidance'},
        }.get(next(iter(boundaries))):
            raise ValueError('Incorrect contrast boundary')
        if members[0]['messages'][-1]['content']==members[1]['messages'][-1]['content']:
            raise ValueError('Expected changed decision within pair')
    return {'rows':len(rows),'pairs':len(groups),'task_counts':dict(Counter(r['task'] for r in rows)),
            'boundary_counts':dict(Counter(r['boundary'] for r in rows)),
            'sha256':hashlib.sha256(canonical(rows).encode()).hexdigest(),
            'independently_reviewed':False,'training_approved':False,'production_approved':False,
            'limitations':['Manually authored fictional pairs, not real founder records.',
                           'Exact normalized prompt and ID overlap checked, not semantic independence.',
                           'No training performed; future split must keep both members together.']}


if __name__ == '__main__':
    print(json.dumps(audit(list(candidates())),indent=2))
