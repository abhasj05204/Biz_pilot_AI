from fastapi import APIRouter, HTTPException, Response
from .plans import PlanInput, BusinessPlan, compose_plan
from .reports import render_plan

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
    return Response(render_plan(validated(payload)), media_type='application/pdf',
                    headers={'Content-Disposition':'attachment; filename="bizpilot-plan.pdf"',
                             'Cache-Control':'no-store'})
