"""New fixed developer-authored round-two evaluation cases, never train.

These are fictional tool-contract diagnostics, not independent gold. They are
not used to select checkpoints. All prompts and labels are deliberately fixed.
"""
from collections import Counter
import hashlib
from phase7_intelligence_cases import SYSTEM, canonical, cases, strict_load, valid_contract
from phase7_challenge_cases import challenge_cases
from phase7_sft_data import build
from phase7_review_cases import review_cases
from phase7_contrast_candidates import candidates as contrast
from phase7_remediation_candidates import candidates as remediation


def row(name, task, question, tool, args):
    group='round2-eval:'+name
    return {'id':group,'group_id':group,'split':'review_only','task':task,'synthetic':True,
            'approved_for_training':False,'experimental_sft_eligible':False,
            'review_status':'pending_independent_review',
            'rationale':{'missing_inputs':'Only the stated missing required field is requested; do not invent a value.',
                         'projection':'All seven inputs supplied, including explicit zero and percentage normalization.',
                         'scenarios':'All base inputs and both explicit demand multipliers supplied.',
                         'supported_evidence':'Match observed claim to the directly documented source.',
                         'unsupported_market_size':'No verified basis for exact local demand.',
                         'conflicting_evidence':'Conflicting unverified sources do not establish a verified cost.',
                         'retrieve_guidance':'Select the stated general planning topic.'}[task],
            'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':question},
                        {'role':'assistant','content':canonical({'tool':tool,'arguments':args})}]}


def financial(units,price,cost,fixed,cash,startup,growth):
    return dict(monthly_units=units,unit_price=price,unit_cost=cost,monthly_fixed_cost=fixed,
                initial_cash=cash,startup_cost=startup,monthly_growth=growth)


def evaluation():
    # Missing one field, natural briefs without instructions to clarify.
    missing=(
        ('doll-eye-replacement','A doll-restoration desk charges INR 175 each, needs INR 40 materials each, has monthly rent and bills of INR 1500, INR 11000 cash before INR 650 setup, and assumes flat volume. First-month paid jobs are not booked yet. Project its first year.','monthly_units'),
        ('ice-scraper-grip','For grip fitting, I have 17 paid jobs in month one; direct expense INR 25 per job, overhead INR 700 monthly, INR 9000 before INR 1200 opening cost, and demand up 1% monthly. The price is still being discussed. Calculate year one.','unit_price'),
        ('laptop-stand-polish','I model 22 jobs in the first month, INR 190 billed for each, no fixed overhead, INR 12000 before an INR 900 setup payment, and volume declining 3% each month. I do not yet have the variable expense estimate. Forecast twelve months.','unit_cost'),
        ('darning-frame-hire','A frame-rental founder projects 31 month-one hires at INR 220 per hire, INR 30 direct expense, zero starting cash, no setup expense and flat demand. Monthly fixed bills have not been confirmed. Show a yearly cash forecast.','monthly_fixed_cost'),
        ('trunk-clasp-repair','Pehle mahine 14 paid repairs, har repair INR 440 revenue aur INR 105 direct kharcha, mahine ka fixed INR 2400, setup INR 4000, volume har mahine 2% badhega. Setup se pehle kitna cash hai abhi confirm nahi. Ek saal ka model banao.','initial_cash'),
        ('silverware-case-lining','For 10 paid jobs initially at INR 600 each, INR 140 job expense and INR 800 monthly fixed, with INR 8000 cash before opening and a flat monthly job count, the initial fit-out invoice is still unknown. Project the first twelve months.','startup_cost'),
        ('curtain-ring-matching','The first month is estimated at 45 sales, INR 62 per sale and INR 18 cost per sale, INR 900 monthly overhead, INR 6000 available before INR 200 setup. We have no agreed assumption on monthly change in demand. Prepare the annual projection.','monthly_growth'),
    )
    for name,q,field in missing:
        yield row(name,'missing_inputs','Fictional business brief. '+q,'clarify',{'missing':[field]})
    yield row('walking-stick-varnish','projection',
              'Fictional workshop: zero paid jobs in month one. INR 320.50 collected per job, INR 105.25 direct cost per job, INR 2100 fixed bills a month, INR 18000 cash before a one-time cost of INR 0; flat demand. What is the 12-month projection?',
              'financials/project',financial(0,'320.50','105.25','2100','18000','0','0'))
    yield row('badge-pin-repair','projection',
              'Planning assumption: overhead INR 1375 monthly; job volume decreases 2.5% month on month; starting cash before setup INR 21500; 36 paid jobs initially; one-time launch cost INR 1600; charge INR 96.75 and use INR 28.50 directly per job. Project year one.',
              'financials/project',financial(36,'96.75','28.50','1375','21500','1600','-0.025'))
    yield row('paper-lantern-patching','projection',
              'Maan lo 58 paid jobs pehle mahine, har job INR 84 milte hain aur INR 16.20 direct kharcha, INR 995 fixed monthly, INR 4100 cash before setup, INR 550 setup, 4% monthly demand growth. Annual cash projection chahiye.',
              'financials/project',financial(58,'84','16.20','995','4100','550','0.04'))
    yield row('music-stand-hinges','scenarios',
              'A fictional founder has 29 paid month-one jobs at INR 150 each, INR 35 direct expense, INR 700 monthly overhead, INR 9000 before INR 500 setup, flat volume. Compare base against 0.6x and 1.4x initial demand, with no change to other assumptions.',
              'financials/scenarios',{'base':financial(29,'150','35','700','9000','500','0'),
                                      'downside_sales_factor':'0.6','upside_sales_factor':'1.4'})
    yield row('luggage-tag-stamping','scenarios',
              'Assume 80 paid stamps in the first month, INR 55 each, INR 12 unit cost, INR 600 fixed monthly, INR 4000 starting cash before a zero setup cost, and monthly growth 3%. Compare a zero-demand starting scenario, the base and 1.5 times base initial demand.',
              'financials/scenarios',{'base':financial(80,'55','12','600','4000','0','0.03'),
                                      'downside_sales_factor':'0','upside_sales_factor':'1.5'})
    evidence=(
        ('plant-pot-stencils','E2 is a signed trial record showing four approved stencils out of six; E1 is a marketing prediction of ten approved stencils. Claim A: four of six approved during the trial. Claim B: ten approved already. Which claim and source are directly documented?','A','E2'),
        ('vinyl-sleeve-folding','Claim B: two sleeves were returned in a pilot; claim A: every future sleeve will be accepted. E2 describes a future target of zero returns. E1 is a trial log with two returned sleeves. Which claim is supported by what evidence?','B','E1'),
        ('desk-drawer-labels','E1 is a dated invoice for three paid label sets, E2 is an unsigned target for 100 sets. Claim A: three paid sets recorded. Claim B: 100 paid sets recorded. Select the documented combination.','A','E1'),
        ('picture-frame-straps','E1 a prospect hopes to order nine straps. E2 the till log lists five paid straps. B: five paid straps documented; A: nine paid straps documented. Identify supported claim and evidence.','B','E2'),
    )
    for name,q,claim,source in evidence:
        yield row(name,'supported_evidence','Fictional records. '+q,'cite',{'claim_id':claim,'evidence_id':source})
    yield row('tray-leg-repair','unsupported_market_size',
              'Our tray-leg repair concept has no paid sales or buyer survey. State the verified proportion of local households that will pay next month.',
              'abstain',{'reason':'unsupported_statistic'})
    yield row('wicker-handle-binding','conflicting_evidence',
              'Fictional quotes for identical wicker handles: E1 INR 44 and E2 INR 69. Neither has a date or verifiable supplier. Which unit cost is verified?',
              'abstain',{'reason':'conflicting_evidence'})
    yield row('folding-stool-inspection','retrieve_guidance',
              'For folding stool inspection we have already validated customer need and chosen the price. I want a guide on backup inspectors and handling a failed equipment check.',
              'retrieve',{'topic':'operations-risk'})
    yield row('pencil-case-zipper','retrieve_guidance',
              'Pencil case zipper repair idea: rate decide karne se pehle customers ke actual past purchases aur paid alternatives samajhne ke interview methods chahiye.',
              'retrieve',{'topic':'customer-validation'})


def audited():
    rows=list(evaluation())
    previous=[*cases(),*challenge_cases(),*build(),*review_cases(),*contrast(),*remediation()]
    norm=lambda s:' '.join(s.casefold().split())
    ids={r['id'] for r in previous}
    groups={r['group_id'] for r in previous}
    prompts={norm(r['messages'][1]['content']) for r in previous}
    for r in rows:
        p=norm(r['messages'][1]['content'])
        if r['id'] in ids or r['group_id'] in groups or p in prompts:
            raise ValueError('Evaluation overlap')
        if not valid_contract(strict_load(r['messages'][-1]['content'])) or r['approved_for_training'] or r['experimental_sft_eligible']:
            raise ValueError('Invalid evaluation candidate')
        ids.add(r['id']);groups.add(r['group_id']);prompts.add(p)
    if len(rows)!=20:
        raise ValueError('Expected 20 frozen cases')
    return rows


if __name__=='__main__':
    import json
    rows=audited()
    print(json.dumps({'rows':len(rows),'sha256':hashlib.sha256(canonical(rows).encode()).hexdigest(),
                      'tasks':dict(Counter(r['task'] for r in rows)),'independently_reviewed':False,
                      'production_approved':False},indent=2))
