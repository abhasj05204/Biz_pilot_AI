"""Local English-language PDF export."""
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from .plans import BusinessPlan

def render_plan(plan: BusinessPlan) -> bytes:
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    story = []
    def add(value, style='BodyText'):
        # Escape user/provider markup; replace unsupported control characters.
        safe = ''.join(c if c.isprintable() or c in '\n\t' else ' ' for c in str(value))
        story.append(Paragraph(escape(safe), styles[style]))
        story.append(Spacer(1, 5))
    def heading(value):
        add(value, 'Heading2')
    a = plan.grounded.analysis
    add('BIZPILOT AI | BUSINESS PLAN', 'Heading3')
    add(plan.title, 'Title')
    add('Draft for validation | ' + plan.request.geography)
    heading('Business idea and constraints')
    add(plan.request.idea)
    add(plan.request.constraints or 'No constraints supplied.')
    heading('Executive summary')
    add(a.summary)
    heading('Assumptions')
    for item in a.assumptions: add(item)
    heading('Target customers')
    for item in a.audiences:
        add(item.segment, 'Heading3')
        add('; '.join(item.needs))
        add('Validation: ' + item.validation_method)
    heading('Business model comparison')
    if plan.selected_model:
        add('Selected model: ' + plan.selected_model)
    for item in plan.strategies:
        add(f'{item.model} | Rule score: {item.score}', 'Heading3')
        add('; '.join(item.reasons))
    heading('Monetization and pricing')
    for item in a.monetization:
        add(item.revenue_model, 'Heading3')
        add(item.pricing_approach)
        add('Assumptions: ' + '; '.join(item.assumptions))
    heading('Risks and mitigations')
    for item in a.risks:
        add(f'{item.category} | likelihood: {item.likelihood} | impact: {item.impact}', 'Heading3')
        add(item.description)
        add('Mitigation: ' + item.mitigation)
    heading('Go-to-market')
    for i, item in enumerate(a.launch_steps, 1):
        add(f'{i}. {item.action} | Channel: {item.channel} | Measure: {item.success_metric}')
    if plan.decision_brief:
        brief = plan.decision_brief
        heading('Strategy decisions')
        add(brief.decision.replace('_', ' '))
        for line in brief.assumptions + brief.questions:
            add(line)
        add('Competitor evidence unavailable. Use the positioning worksheet to verify each alternative.')
        for block in brief.sections:
            heading(block.title)
            for row in block.rows:
                add(row.topic, 'Heading3')
                add(row.action)
                add(row.decision)
                for field in ('likelihood','impact','indicator','contingency','priority','dependency','kpi'):
                    value = getattr(row, field)
                    if value:
                        add(f'{field.capitalize()}: {value}')
        for key, value in brief.financial_metrics.items():
            if value is not None:
                add(f'{key.replace("_", " ")}: {value}')
        for source in brief.guidance:
            add(f'Methodology: {source.title} | {source.source_id} | {source.url}')
    heading('Financial assumptions (' + plan.currency + ')')
    for key, value in plan.financial_inputs.model_dump().items():
        add(f'{key.replace("_", " ")}: {value}')
    heading(f'{len(plan.projection.months)}-month cash projection')
    rows = [['Month','Units','Revenue','Cash flow','Closing cash']]
    for m in plan.projection.months:
        rows.append([str(m.month),str(m.units),str(m.revenue),str(m.operating_cash_flow),str(m.closing_cash)])
    # Paragraph cells wrap even for large valid projections.
    table = Table([[Paragraph(escape(v),styles['BodyText']) for v in row] for row in rows],
                  colWidths=[45,90,115,115,115], repeatRows=1)
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dce8f5')),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f3f6fa')]),
        ('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
    story.append(table)
    add(f'Total revenue: {plan.projection.total_revenue} {plan.currency}')
    add(f'Closing cash: {plan.projection.closing_cash} {plan.currency}')
    add(f'Total operating cash flow: {plan.projection.total_operating_cash_flow} {plan.currency}')
    add(f'Total variable costs: {sum(m.variable_cost for m in plan.projection.months)} | Fixed costs: {sum(m.fixed_cost for m in plan.projection.months)}')
    if plan.scenarios:
        heading('Starting demand scenarios')
        for case, factor in zip(plan.scenarios, [plan.downside_sales_factor,1,plan.upside_sales_factor]):
            add(f'{case.name.title()} x{factor} | Closing cash {case.projection.closing_cash} | Break-even units {case.break_even_units if case.break_even_units is not None else "unreachable"} | First negative month {case.first_negative_cash_month if case.first_negative_cash_month is not None else "none"}')
    if plan.advanced_finance_result:
        advanced = plan.advanced_finance_result
        heading('Confirmed advanced financial analysis')
        for key,value in advanced['base']['metrics'].items():
            if value is not None: add(f'{key.replace("_"," ")}: {value}')
        for risk in advanced['base']['risks']: add(risk['message'] + ' ' + risk['mitigation'])
        for scenario in advanced['scenarios']:
            add(f"{scenario['name']}: closing cash {scenario['projection']['closing_cash']} {plan.currency}")
        for sensitivity in advanced['sensitivity']:
            add(f"{sensitivity['name']}: closing cash change {sensitivity['closing_cash_delta']} {plan.currency}")
        for limit in advanced['limitations']: add(limit)
    if plan.market_estimates_result:
        heading('Conditional annual market estimates')
        for market in plan.market_estimates_result['results']:
            add(f"{market['name']} | {market['geography']} | {market['method']}")
            for key,value in market['estimates'].items(): add(f"{key.upper()}: {value} {plan.currency}")
            for key,value in market['assumptions'].items():
                if value is not None: add(f"{key}: {value}")
            if market['evidence']:
                fact=market['evidence']
                add(f"{fact['evidence_id']} | {fact['title']} | {fact['country']} {fact['year']} | {fact['value']} {fact['unit']}")
                add(fact['url'])
        for limit in plan.market_estimates_result['limitations']: add(limit)
    heading('Validation questions')
    for q in a.validation_questions: add(q)
    heading('Evidence supplied with analysis')
    for item in plan.grounded.evidence:
        add(f'{item.evidence_id} | {item.title} | cited: {item.evidence_id in plan.grounded.citations}')
        add(item.url)
        add(item.excerpt)
    heading('Limitations')
    for item in plan.limitations: add(item)
    def footer(canvas, doc):
        canvas.setFont('Helvetica', 9)
        canvas.drawString(54, 30, 'BizPilot AI | Draft business plan')
        canvas.drawRightString(A4[0]-54, 30, str(doc.page))
    SimpleDocTemplate(buffer,pagesize=A4,leftMargin=54,rightMargin=54,topMargin=48,bottomMargin=48,
                      title='BizPilot AI business plan').build(story,onFirstPage=footer,onLaterPages=footer)
    return buffer.getvalue()
