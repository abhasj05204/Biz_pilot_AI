"""F09: immutable, presentation-independent reporting model. No model calls."""
from datetime import date
from decimal import Decimal, localcontext
from hashlib import sha256
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .plans import BusinessPlan

ReportType = Literal['comprehensive','executive','financial','market','strategy','investor','risk']
SectionKey = Literal['summary','business','customers','models','market','finance','projections','scenarios','strategy','risk','roadmap']
TITLES = dict(comprehensive='Comprehensive business plan', executive='Executive business summary',
              financial='Financial feasibility report',market='Market research report',
              strategy='Business strategy and growth report',investor='Investor-oriented business brief',
              risk='Scenario and risk assessment report')
GROUPS = {
    'comprehensive':set(SectionKey.__args__), 'executive':{'summary','business','finance','roadmap'},
    'financial':{'summary','finance','projections','scenarios','risk'},
    'market':{'summary','business','market','customers','strategy'},
    'strategy':{'summary','business','customers','models','strategy','risk','roadmap'},
    'investor':{'summary','business','customers','market','models','finance','projections','scenarios','risk','roadmap'},
    'risk':{'summary','finance','scenarios','risk','roadmap'}}
VERSION = '1.0'
NOT_AVAILABLE = 'Not supplied / not applicable'
class ReportOptions(BaseModel):
    model_config = ConfigDict(extra='forbid',str_strip_whitespace=True)
    report_type: ReportType = 'comprehensive'
    title: str | None = Field(default=None,min_length=1,max_length=200)
    sections: list[SectionKey] | None = Field(default=None,max_length=11)
    charts: bool = True
    detailed_tables: bool = True

class ReportChart(BaseModel):
    title: str
    unit: str
    labels: list[str]
    series: dict[str,list[str]]
    kind: Literal['line','bar'] = 'bar'

class ReportBlock(BaseModel):
    title: str = ''
    paragraphs: list[str] = Field(default_factory=list)
    headers: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    chart: ReportChart | None = None
    url: str | None = None

class ReportSection(BaseModel):
    key: str
    title: str
    blocks: list[ReportBlock]

class ReportDocument(BaseModel):
    schema_version: str = VERSION
    renderer_version: str = VERSION
    report_id: str
    snapshot_id: str | None
    snapshot_date: str | None
    generated_date: str
    report_type: ReportType
    title: str
    business_name: str
    geography: str
    currency: str
    sections: list[ReportSection]

def label(key): return key.replace('_',' ').capitalize()
def value(v):
    if v is None: return NOT_AVAILABLE
    if isinstance(v,bool): return 'Yes' if v else 'No'
    return format(v,'f') if isinstance(v,Decimal) else str(v)
def block(title='', *paragraphs, **kwargs): return ReportBlock(title=title,paragraphs=[value(v) for v in paragraphs],**kwargs)
def table(title, headers, rows):
    return ReportBlock(title=title,headers=headers,rows=[[value(x) for x in row] for row in rows])
def pairs(title, data): return table(title,['Item','Value'],[(label(k),v) for k,v in data.items()])
def chart(title, unit, labels, kind='bar', **series):
    return ReportBlock(chart=ReportChart(title=title,unit=unit,kind=kind,labels=[str(x) for x in labels],series={k:[value(x) for x in v] for k,v in series.items()}))

def compose_report(plan: BusinessPlan, options: ReportOptions | None = None, *, snapshot_id=None, snapshot_date=None):
    options = options or ReportOptions()
    # Prevent excessively large client-supplied content from exhausting the renderer.
    raw = plan.model_dump_json()
    if len(raw.encode('utf-8')) > 500_000:
        raise ValueError('Report input exceeds 500 KB limit')
    generated_date=date.today().isoformat()
    identity = sha256((raw+'\n'+options.model_dump_json()+'\n'+str(snapshot_id)+'\n'+generated_date+'\n'+VERSION).encode()).hexdigest()[:20]
    selected = set(options.sections) if options.sections is not None else GROUPS[options.report_type]
    selected |= {'summary'}
    sections=[]
    def add(key,title,blocks,mandatory=False):
        if mandatory or key in selected:
            sections.append(ReportSection(key=key,title=title,blocks=blocks or [block('', 'No supported information supplied.')]))
    a=plan.grounded.analysis; p=plan.projection; c=plan.currency
    advisory='Advisory recommendations and supplied analysis are hypotheses to validate; sources are not independently authenticated by this report.'
    add('summary','Executive summary',[block('',a.summary,advisory),table(f'{len(p.months)}-month operating projection ({c})',['Metric','Value'],[
        ('Total revenue',p.total_revenue),('Total operating cash flow',p.total_operating_cash_flow),('Closing cash',p.closing_cash)]),
        block('Decision gate',plan.decision_brief.decision.replace('_',' ') if plan.decision_brief else 'Validate the business concept and supplied demand assumptions before committing resources.')])
    overview=[block('Business concept',plan.request.idea),block('Constraints',plan.request.constraints or 'No constraints supplied.')]
    if plan.profile:
        overview.append(pairs('User-supplied business profile',plan.profile.model_dump(exclude={'question'})))
    add('business','Business overview',overview)
    add('customers','Customer intelligence',[block(x.segment,'Needs: '+'; '.join(x.needs),'Validation: '+x.validation_method) for x in a.audiences])
    add('models','Business models and pricing',[block('Selected model',plan.selected_model or NOT_AVAILABLE,'Rule scores are heuristic, not probabilities.'),
       *[block(x.model+' | Rule score: '+str(x.score),*x.reasons) for x in plan.strategies],
       *[block(x.revenue_model,x.pricing_approach,'Assumptions: '+'; '.join(x.assumptions)) for x in a.monetization]])
    markets=[block('Market evidence status','No current market statistics or competitor facts are inferred. Source excerpts below are supplied evidence, not verified sector totals.')]
    if plan.market_estimates_result:
        mr=plan.market_estimates_result
        for m in mr.get('results',[]):
            markets.extend([block(m['name'],f"{m['geography']} | {m['method']} | annual conditional estimate ({c})"),
                            pairs('TAM / SAM / SOM',m['estimates']),pairs('Sizing assumptions',m['assumptions'])])
            if options.charts:
                markets.append(chart(m['name']+' — annual market estimates',c,list(m['estimates']),Estimate=list(m['estimates'].values())))
            if m.get('evidence'):
                e=m['evidence']
                markets.append(block('Historical denominator',f"{e['evidence_id']} | {e['title']} | {e['country']} {e['year']} | {e['value']} {e['unit']}",url=e['url']))
        markets.append(block('Market limitations',*mr.get('limitations',[])))
    else: markets.append(block('Market sizing not available','Provide confirmed annual market or buyer assumptions to calculate TAM, SAM and SOM.'))
    add('market','Market opportunity and research',markets)
    ab=plan.advanced_finance_result
    finance=[pairs(f'Projection inputs ({c}; monthly growth is a fraction)',plan.financial_inputs.model_dump())]
    if ab:
        base=ab['base']
        finance += [pairs(f'Advanced base assumptions ({c}; percentages as labeled)',base['assumptions']),
                    pairs('Starting-month metrics unless otherwise labeled (currency '+c+'; ratios, units and months as labeled)',base['metrics']),
                    pairs('Milestones (month 0 = opening)',{k:base.get(k) for k in ('break_even_units','first_nonnegative_operating_month','first_negative_cash_month','startup_payback_month')}),
                    block('Advanced finance limitations',*ab.get('limitations',[]))]
    else:
        month=p.months[0]
        b=next((s for s in plan.scenarios if s.name.casefold()=='base'),None)
        finance += [pairs(f'Starting monthly operating results ({c})',{'revenue':month.revenue,'variable_cost':month.variable_cost,'fixed_cost':month.fixed_cost,'operating_cash_flow':month.operating_cash_flow,'break_even_units':b.break_even_units if b else None}),
                   block('Additional finance metrics not available','Use confirmed advanced inputs for net profit, CAC, LTV, ROI and runway.')]
    if options.charts and p.months:
        m=p.months[0]
        finance.append(chart('Starting monthly cost breakdown',c,['Variable cost','Fixed cost'],Cost=[m.variable_cost,m.fixed_cost]))
        threshold=ab['base'].get('break_even_units') if ab else next((s.break_even_units for s in plan.scenarios if s.name=='base'),None)
        if threshold is not None:
            finance.append(chart('Starting demand and break-even', 'units per month',['Starting demand','Break-even'],Units=[m.units,threshold]))
    add('finance','Financial feasibility',finance)
    with localcontext() as ctx:
        ctx.prec=60
        annual=[]
        for i in range(0,len(p.months),12):
            months=p.months[i:i+12]
            annual.append([i//12+1,sum(m.revenue for m in months),sum(m.variable_cost for m in months),sum(m.fixed_cost for m in months),sum(m.operating_cash_flow for m in months),months[-1].closing_cash])
        projections=[block('Forecast basis','Constant-price operating cash model; forecasts are conditional, not guaranteed.'),
          table(f'Annual operating summary ({c})',['Year','Revenue','Variable cost','Fixed cost','Cash flow','Closing cash'],annual)]
        if options.charts:
            labels=[m.month for m in p.months]
            projections.extend([chart('Revenue vs operating expenses',c,labels,kind='line',Revenue=[m.revenue for m in p.months],Expenses=[m.variable_cost+m.fixed_cost for m in p.months]),
                                chart('Operating cash flow and closing cash',c,labels,kind='line',**{'Cash flow':[m.operating_cash_flow for m in p.months],'Closing cash':[m.closing_cash for m in p.months]})])
        if options.detailed_tables:
            projections.append(table(f'Monthly projection ({c})',['Month','Units','Revenue','Variable cost','Fixed cost','Cash flow','Closing cash'],
                [[m.month,m.units,m.revenue,m.variable_cost,m.fixed_cost,m.operating_cash_flow,m.closing_cash] for m in p.months]))
    add('projections',f'{len(p.months)}-month financial projections',projections)
    scenario=[]
    if plan.scenarios:
        scenario.append(table(f'Starting-demand sensitivity ({c}; factors supplied or defaulted by plan)',['Case','Demand factor','Closing cash','Break-even units','First negative month'],
            [[s.name,f,s.projection.closing_cash,s.break_even_units,s.first_negative_cash_month] for s,f in zip(plan.scenarios,[plan.downside_sales_factor,1,plan.upside_sales_factor])]))
    if options.charts and plan.scenarios:
        scenario.append(chart('Starting-demand scenario closing cash',c,[s.name for s in plan.scenarios],**{'Closing cash':[s.projection.closing_cash for s in plan.scenarios]}))
    if ab:
        cases=ab.get('scenarios',[])
        if cases:
            scenario.append(table(f'Confirmed custom scenarios ({c})',['Case','Revenue','Closing cash','First negative month'],[[s['name'],s['projection']['total_revenue'],s['projection']['closing_cash'],s.get('first_negative_cash_month')] for s in cases]))
            for s in cases: scenario.append(pairs(s['name']+' assumptions',s['assumptions']))
            if options.charts:
                scenario.append(chart('Confirmed scenario closing cash',c,['Base']+[s['name'] for s in cases],**{'Closing cash':[p.closing_cash]+[s['projection']['closing_cash'] for s in cases]}))
        if options.charts and ab.get('sensitivity'):
            cases=ab['sensitivity']
            scenario.append(chart('Sensitivity: closing cash change',c,[s['name'] for s in cases],**{'Cash change':[s['closing_cash_delta'] for s in cases]}))
        for s in ab.get('sensitivity',[]):
            scenario.extend([pairs('Sensitivity: '+s['name'],{k:v for k,v in s.items() if k not in ('name','assumptions')}),pairs('Changed case inputs',s['assumptions'])])
    add('scenarios','Scenario and sensitivity analysis',scenario)
    strategy=[block('Competitive evidence gap','Validate actual alternatives, offers, prices, geography and sources. No named competitors are invented.'),
              *[block(x.action,'Channel: '+x.channel,'Measure: '+x.success_metric) for x in a.launch_steps]]
    risks=[block(x.category,x.description,'Likelihood: '+x.likelihood+' | Impact: '+x.impact,'Mitigation: '+x.mitigation) for x in a.risks]
    if ab: risks += [block(r['code'],r['message'],'Mitigation: '+r['mitigation']) for r in ab['base'].get('risks',[])]
    roadmap=[block('Validation questions',*a.validation_questions)]
    brief=plan.decision_brief
    if brief:
        strategy.append(block('Strategy decision and assumptions',brief.decision.replace('_',' '),*brief.assumptions))
        for s in brief.sections:
            target=risks if s.title=='Risk register' else roadmap if s.title=='Execution milestones' else strategy
            target.append(block(s.title))
            for row in s.rows:
                target.append(block(row.topic,row.action,row.decision,*[f'{label(k)}: {v}' for k,v in row.model_dump().items() if k not in ('topic','action','decision') and v is not None]))
        roadmap.append(block('Outstanding decisions',*brief.questions))
    else:
        roadmap.append(block('Execution roadmap not generated','Add a business profile and generate a strategy brief to obtain context-specific milestones.'))
    add('strategy','Go-to-market, pricing and strategic frameworks',strategy)
    add('risk','Risks and mitigations',risks)
    add('roadmap','Execution roadmap and recommendations',roadmap)
    sources=[block('Method and cautions',advisory,'Financial amounts use the saved calculation outputs and ISO currency codes; no currency conversion. Missing values are not zero.',
                   *plan.limitations,*a.assumptions)]
    for e in plan.grounded.evidence:
        sources.append(block(f'{e.evidence_id} | {e.title}',f'Source: {e.source_id} | word offset {e.word_offset} | cited: {e.evidence_id in plan.grounded.citations} | scope: {e.scope or "not supplied"}',e.excerpt,url=e.url))
    if brief:
        for e in brief.guidance: sources.append(block('Methodology: '+e.title,e.source_id,e.excerpt,url=e.url))
    if not plan.grounded.evidence: sources.append(block('Evidence unavailable','No source excerpts were attached to this plan.'))
    # Preserve the basis of the mandatory numerical summary even if users hide finance.
    if 'finance' not in selected:
        sources.append(pairs(f'Projection inputs ({c}; monthly growth is a fraction)',plan.financial_inputs.model_dump()))
        if ab: sources.append(pairs(f'Advanced base assumptions ({c})',ab['base']['assumptions']))
    if ab: sources.append(block('Financial methodology',*ab.get('limitations',[])))
    if plan.market_estimates_result: sources.append(block('Market methodology',*plan.market_estimates_result.get('limitations',[])))
    add('sources','Sources, assumptions and methodology',sources,mandatory=True)
    return ReportDocument(report_id=identity,snapshot_id=str(snapshot_id) if snapshot_id else None,
        snapshot_date=str(snapshot_date) if snapshot_date else None,generated_date=generated_date,
        report_type=options.report_type,title=options.title or TITLES[options.report_type],business_name=plan.title,
        geography=plan.request.geography,currency=c,sections=sections)
