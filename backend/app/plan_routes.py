from fastapi import APIRouter, HTTPException, Response
from .plans import PlanInput, BusinessPlan, compose_plan
from .reports import render_report
from .report_model import ReportOptions, compose_report

router = APIRouter(prefix='/api/v1/plans', tags=['plans'])

def validated(payload):
    try:
        return compose_plan(payload)
    except ValueError:
        raise HTTPException(422, 'Invalid plan inputs or evidence references') from None

@router.post('', response_model=BusinessPlan)
def create_plan(payload: PlanInput):
    return validated(payload)

@router.post('/pdf', response_class=Response, responses={200:{'content':{'application/pdf':{}}}})
def export_plan(payload: PlanInput):
    plan=validated(payload)
    try:
        document=compose_report(plan, ReportOptions())
    except ValueError as exc:
        raise HTTPException(413, 'Report exceeds supported size or contains invalid report data') from exc
    return Response(render_report(document), media_type='application/pdf',
                    headers={'Content-Disposition':'attachment; filename="bizpilot-plan.pdf"',
                             'Cache-Control':'no-store', 'X-BizPilot-Report-Id':document.report_id})
