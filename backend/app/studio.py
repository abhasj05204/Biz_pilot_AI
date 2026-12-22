"""Run trusted tools before retrieving context and requesting optional narrative."""
import re
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request
from pydantic import ConfigDict, Field
from .config import get_settings
from .finance import FinancialInputs
from .grounded_analysis import GroundedResponse
from .intelligence import AnalysisInput, BusinessAnalysis
from .llm import CompatibleProvider, ProviderError
from .plans import Options, PlanInput, compose_plan
from .rag_context import build_context, validate_citations, retrieve_plan_hits
from .rag_service import load_index
from .rate_limit import RateLimiter
from .scenarios import ScenarioInput, compare_scenarios
from .strategy import StrategyInput, recommend

router = APIRouter()
quota = RateLimiter(12, 60)
DEFAULT = Path(__file__).resolve().parents[2]/'rag/knowledge/manifest.json'


class Brief(Options):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    currency: str = Field(pattern='^[A-Z]{3}$')
    request: AnalysisInput
    strategy: StrategyInput
    financials: FinancialInputs
    use_ai: bool = False


# These are proposed experiments. The founder can correct the segment in the brief.
PLAYBOOKS = [
    ('meal|tiffin|lunch|food|bakery|cafe', 'regular lunch buyers', 'predictable pickup and fresh portions',
     'office and campus groups', 'Run a preorder window on a single route and weigh unsold portions'),
    ('saas|software|app|platform|automation|dashboard', 'teams doing the task manually',
     'less repetitive work', 'workflow demos', 'Replace one spreadsheet task and observe unaided repeat use'),
    ('fashion|clothing|store|shop|retail|commerce', 'buyers already shopping this category',
     'clear fit and reliable delivery', 'local pop-ups', 'Offer a small preorder batch and log returns by reason'),
    ('tutor|learning|education|course|students', 'learners preparing for a specific assessment',
     'feedback on weak topics', 'study groups', 'Run a sample lesson and compare independent work before and after'),
    ('clinic|hospital|health', 'clinic administrators', 'shorter intake queues', 'clinic manager interviews',
     'Simulate an appointment using fictional records and observe handoff delays'),
    ('freelance|agency|consulting|service', 'buyers outsourcing a recurring task',
     'predictable scope and deadlines', 'professional referrals', 'Deliver a fixed-scope paid trial and log revisions'),
]


def local(b, selected, case):
    geo, f, flags = b.request.geography, b.financials, b.strategy
    segment, need, channel, pilot = next((row[1:] for row in PLAYBOOKS
        if re.search(r'\b('+row[0]+r')s?\b', b.request.idea, re.I)),
        ('people paying for a workaround', 'lower effort or cost', 'customer referrals',
         'Deliver the core outcome manually before buying equipment or building automation'))
    margin = f.unit_price - f.unit_cost
    warning = ('Each sale fails to cover variable costs.' if margin <= 0 else
               f'Cash turns negative in month {case.first_negative_cash_month}.' if case.first_negative_cash_month is not None
               else 'Slower collections could consume available cash.')
    risks = [
        ('financial', warning, 'Test a higher quote or lower delivery cost before committing spend.'),
        ('market', f'{segment.capitalize()} may prefer their current workaround.', 'Request a paid reservation after the interview.'),
        ('operational', 'Unsold stock ties up cash.' if flags.has_inventory else 'Support work may exceed available hours.',
         'Track time and waste per order. Cap the pilot at reliable capacity.'),
        ('competitive', 'Customers may see no reason to switch.', 'Compare the last purchase with a trial on effort, time and price.'),
        ('regulatory', f'Local operating requirements in {geo} are unverified.', 'Check permissions and data handling with the relevant local authority before launch.')]
    buyer = 'procurement leads' if flags.serves_businesses else 'individual buyers'
    repeat = 'renewal' if flags.recurring_need else 'referral'
    return BusinessAnalysis(
        summary=f'Local planning draft for {b.title}. Test whether {segment} in {geo} will pay for {need}. {pilot}.',
        assumptions=[f'Proposed buyer: {buyer}. Confirm who authorizes payment.',
                     'Demand, price and growth are editable hypotheses. No local market size was verified.',
                     'Immediate settlement. Operating cash flow excludes taxes, financing and working capital.'],
        audiences=[dict(segment=f'{segment.capitalize()} in {geo}', needs=[need],
                        validation_method=f'Use {channel} to recruit buyers. Ask them to show their latest purchase.'),
                   dict(segment=f'{buyer.capitalize()} comparing alternatives', needs=['Evidence that switching is worth the effort'],
                        validation_method='Present a paid trial beside the current alternative. Record objections and decisions.')],
        monetization=[dict(revenue_model=selected,
            pricing_approach=f'Test {b.currency} {f.unit_price} per paid unit against a higher quote with identical scope. Compare contribution per qualified lead after refunds.',
            assumptions=[f'Contribution per unit: {b.currency} {margin}.',
                         'For commissions use the fee earned, for subscriptions use one paid account-month. Include support and processing costs.'])],
        risks=[dict(category=k, description=d, likelihood='unknown',
                    impact='high' if k=='financial' and (margin<=0 or case.first_negative_cash_month is not None) else 'unknown',
                    mitigation=m) for k,d,m in risks],
        launch_steps=[dict(action=a,channel=c,success_metric=s) for a,c,s in [
            ('Week 1 · Founder — interview buyers about the last time the problem occurred',channel,'Proceed when independent buyers describe the same costly workaround.'),
            ('Week 2 · Founder — '+pilot,channel,'Track paid commitments per offer. Revise the offer if interest does not convert.'),
            ('Weeks 3–4 · Operations — review objections and change one part of the offer','Follow-up calls',f'Compare {repeat} and contribution with the first cohort.'),
            ('Month 2 · Founder — repeat the pilot in an adjacent segment only after the first is sustainable','Partner introductions',
             'Expand only if acquisition costs fit contribution, cash stays positive and delivery times hold.')]],
        validation_questions=['What exact task is painful, and who pays to fix it?',f'What do buyers in {geo} pay today?',
                              'Which constraint would prevent another paid order?',f'What would trigger a {repeat}?'])


@router.post('/api/v1/studio')
def studio(b: Brief, request: Request):
    settings = get_settings()
    ranked = recommend(b.strategy)
    selected = b.selected_model or ranked[0].model
    if selected not in {item.model for item in ranked}:
        raise HTTPException(422, 'Choose one of the ranked models')
    cases = compare_scenarios(ScenarioInput(base=b.financials, downside_sales_factor=b.downside_sales_factor,
                                            upside_sales_factor=b.upside_sales_factor))
    evidence, citations, mode = [], [], 'Local rules'
    try:
        index = load_index(settings.rag_manifest or str(DEFAULT), settings.rag_retrieval_mode,
                           settings.rag_embedding_model_path, settings.rag_index_path)
        evidence = build_context(retrieve_plan_hits(index,b.request.idea,selected))
    except (OSError, ValueError, TypeError, KeyError, ImportError):
        mode += ' · knowledge library unavailable'
    analysis = local(b, selected, cases[1])
    if b.use_ai:
        if not quota.allow(request.client.host if request.client else 'unknown'):
            raise HTTPException(429, 'Try again in a minute or use local planning.')
        try:
            if not (settings.llm_base_url and settings.llm_api_key and settings.llm_model and evidence):
                raise ValueError()
            provider = CompatibleProvider(settings.llm_base_url, settings.llm_api_key.get_secret_value(), settings.llm_model)
            result = provider.analyze_grounded(b.request, evidence, tools={
                'brief': b.model_dump(mode='json', exclude={'request','use_ai'}),
                'chosen_model': selected, 'ranking': [r.model_dump() for r in ranked],
                'scenarios': [c.model_dump(mode='json', exclude={'projection':{'months'}}) for c in cases]})
            validate_citations(result.citations, evidence)
            if (not result.citations or re.search(r'\d', result.analysis.model_dump_json())
                    or len({r.category for r in result.analysis.risks}) != 5):
                raise ValueError()
            analysis, citations, mode = result.analysis, result.citations, 'AI with retrieved notes'
        except (ProviderError, ValueError):
            mode += ' · AI unavailable or failed validation'
    analysis.assumptions = [mode] + analysis.assumptions[:14]
    grounded = GroundedResponse(analysis=analysis, citations=citations, evidence=evidence)
    payload = PlanInput(**b.model_dump(exclude={'use_ai'}), grounded=grounded)
    return {'mode':mode, 'plan':compose_plan(payload)}
