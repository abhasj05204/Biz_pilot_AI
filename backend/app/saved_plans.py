from datetime import datetime
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_session
from .auth import owner
from .models import SavedPlan
from .plans import PlanInput, BusinessPlan
from .plan_routes import validated
from .reports import render_plan

router = APIRouter(prefix='/api/v1/saved-plans',tags=['saved plans'])

class PlanSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    geography: str
    currency: str
    schema_version: str
    created_at: datetime

class StoredPlan(PlanSummary):
    plan: BusinessPlan

def lookup(session, plan_id, owner_id):
    row = session.get(SavedPlan,plan_id)
    if row is None or row.owner_id != owner_id:
        raise HTTPException(404,'Saved plan not found')
    return row

def decode(row):
    if row.schema_version != '1':
        raise HTTPException(409,'Unsupported saved plan version')
    try:
        return BusinessPlan.model_validate(row.snapshot)
    except ValidationError:
        raise HTTPException(409,'Saved plan snapshot is invalid') from None

def detail(row):
    return StoredPlan(**PlanSummary.model_validate(row).model_dump(),plan=decode(row))

@router.post('',response_model=StoredPlan,status_code=201)
def save(payload: PlanInput, session: Session=Depends(get_session),owner_id: UUID | None=Depends(owner)):
    plan = validated(payload)
    row = SavedPlan(owner_id=owner_id,title=plan.title,geography=plan.request.geography,currency=plan.currency,
                    schema_version='1',snapshot=plan.model_dump(mode='json'))
    session.add(row)
    session.commit()
    session.refresh(row)
    return detail(row)

@router.get('',response_model=list[PlanSummary])
def history(limit: int=Query(20,ge=1,le=100),offset: int=Query(0,ge=0),session: Session=Depends(get_session),owner_id: UUID | None=Depends(owner)):
    return session.scalars(select(SavedPlan).where(SavedPlan.owner_id==owner_id).order_by(SavedPlan.created_at.desc(),SavedPlan.id.desc()).offset(offset).limit(limit)).all()

@router.get('/{plan_id}',response_model=StoredPlan)
def read(plan_id: UUID,session: Session=Depends(get_session),owner_id: UUID | None=Depends(owner)):
    return detail(lookup(session,plan_id,owner_id))

@router.get('/{plan_id}/pdf',response_class=Response)
def pdf(plan_id: UUID,session: Session=Depends(get_session),owner_id: UUID | None=Depends(owner)):
    return Response(render_plan(decode(lookup(session,plan_id,owner_id))),media_type='application/pdf',
        headers={'Content-Disposition':'attachment; filename="bizpilot-plan.pdf"','Cache-Control':'no-store'})

@router.delete('/{plan_id}',status_code=204,response_class=Response)
def remove(plan_id: UUID,session: Session=Depends(get_session),owner_id: UUID | None=Depends(owner)):
    session.delete(lookup(session,plan_id,owner_id))
    session.commit()
    return Response(status_code=204)
