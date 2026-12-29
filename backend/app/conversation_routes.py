"""Authenticated project memory. A version lease protects every mutation."""
from uuid import UUID, uuid4
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request, Response, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select, update, delete
from sqlalchemy.orm import Session
from .auth import owner
from .db import get_session
from .models import ConversationProject, SavedPlan
from .conversation import State, ProjectInput, TurnInput, Turn, Answer, Assumptions, orchestrate, available_market, confirmed_market_request
from .studio import Brief, studio
from .plans import PlanInput, compose_plan
from .financial_analysis import projection_inputs
from .saved_plans import detail, lookup

router = APIRouter(prefix="/api/v1/conversations", tags=["project advisor"])


class Summary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    version: int
    created_at: datetime


class Project(Summary):
    state: State


class Revision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1, strict=True)


class Edit(Revision):
    project: ProjectInput


def get_project(session, pid, user):
    row = session.scalar(select(ConversationProject).where(
        ConversationProject.id==pid, ConversationProject.owner_id==user))
    if row is None:
        raise HTTPException(404,"Project not found.")
    return row


def decode(row):
    try:
        return State.model_validate(row.state)
    except ValidationError:
        raise HTTPException(409,"Conversation snapshot is unsupported or invalid.") from None


def view(row):
    return Project(**Summary.model_validate(row).model_dump(),state=decode(row))


def lease(row, version):
    if row.version != version:
        raise HTTPException(409,"Project changed in another tab. Reload before continuing.")


def persist(session, row, user, version, state):
    """Atomic compare-and-swap; no lock held during retrieval or provider work."""
    if len(state.model_dump_json().encode("utf-8")) > 4 * 1024 * 1024:
        session.rollback()
        raise HTTPException(409,"Project storage limit reached; save existing work and start another project.")
    result = session.execute(update(ConversationProject).where(
        ConversationProject.id==row.id, ConversationProject.owner_id==user,
        ConversationProject.version==version).values(
            version=version+1,title=state.project.title,state=state.model_dump(mode="json")))
    if result.rowcount != 1:
        session.rollback()
        raise HTTPException(409,"Project changed in another tab. Reload before continuing.")
    session.commit()
    session.refresh(row)
    return view(row)


@router.get("",response_model=list[Summary])
def projects(limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0),
             session:Session=Depends(get_session),user:UUID|None=Depends(owner)):
    return session.scalars(select(ConversationProject).where(ConversationProject.owner_id==user)
        .order_by(ConversationProject.created_at.desc(),ConversationProject.id.desc()).offset(offset).limit(limit)).all()


@router.post("",response_model=Project,status_code=201)
def create(payload:ProjectInput,session:Session=Depends(get_session),user:UUID|None=Depends(owner)):
    if payload.profile.budget_currency and payload.profile.budget_currency!=payload.currency:
        raise HTTPException(422,"Pilot budget must use project currency.")
    row=ConversationProject(owner_id=user,title=payload.title,version=1,state=State(project=payload).model_dump(mode="json"))
    session.add(row)
    session.commit()
    session.refresh(row)
    return view(row)


@router.get("/{pid}",response_model=Project)
def read(pid:UUID,session:Session=Depends(get_session),user:UUID|None=Depends(owner)):
    return view(get_project(session,pid,user))


@router.patch("/{pid}",response_model=Project)
def edit(pid:UUID,payload:Edit,session:Session=Depends(get_session),user:UUID|None=Depends(owner)):
    row=get_project(session,pid,user);lease(row,payload.version)
    state=decode(row)
    if payload.project.currency!=state.project.currency:
        raise HTTPException(422,"Create a new project to change currency; values are not converted.")
    if payload.project.profile.budget_currency and payload.project.profile.budget_currency!=state.project.currency:
        raise HTTPException(422,"Pilot budget must use project currency.")
    # Confirmed numbers remain explicit hypotheses. Old advice/evidence stays historical.
    if len(state.turns)>=60:
        raise HTTPException(409,"Project conversation is full; start a new project.")
    if payload.project.request.geography!=state.project.request.geography:
        state.advanced_market=None
        state.market_size=Assumptions()
    if payload.project.request.idea!=state.project.request.idea:
        state.advanced_finance=None
        state.financial=Assumptions()
        state.advanced_market=None
        state.market_size=Assumptions()
    state.project=payload.project
    state.turns.append(Turn(action="context_edit",query="",answer=Answer(note="Business context changed. Previous answers are historical; ask again to refresh recommendations.")))
    state.last_intents=[]
    state.last_fact_query=""
    return persist(session,row,user,payload.version,state)


@router.post("/{pid}/turns",response_model=Project)
def turn(pid:UUID,payload:TurnInput,request:Request,
         session:Session=Depends(get_session),user:UUID|None=Depends(owner)):
    row=get_project(session,pid,user);lease(row,payload.version)
    state=orchestrate(decode(row),payload,request)
    return persist(session,row,user,payload.version,state)


@router.post("/{pid}/plans",response_model=Project,status_code=201)
def save_plan(pid:UUID,payload:Revision,request:Request,
              session:Session=Depends(get_session),user:UUID|None=Depends(owner)):
    row=get_project(session,pid,user);lease(row,payload.version)
    state=decode(row);p=state.project
    # Never save a stale financial or market snapshot beside revised assumptions.
    if (state.advanced_finance is None or state.financial.pending or state.financial.issues
        or state.market_size.pending or state.market_size.issues or p.strategy is None):
        raise HTTPException(422,"Confirm complete advanced finance, resolve pending inputs and set business-model profile to save a plan.")
    if len(state.saved_plan_ids)>=20:
        raise HTTPException(409,"Project has reached its 20 linked snapshot limit.")
    fin=state.advanced_finance
    if (state.advanced_market or state.market_size.confirmed) and available_market(state) is None:
        raise HTTPException(422,"Market evidence is unavailable; refresh the market assumptions before saving.")
    b=Brief(title=p.title,currency=p.currency,request=p.request,strategy=p.strategy,
            profile=p.profile,financials=projection_inputs(fin.base),horizon=fin.horizon,use_ai=False)
    generated=studio(b,request)["plan"]
    plan=compose_plan(PlanInput(title=p.title,currency=p.currency,request=p.request,
        strategy=p.strategy,profile=p.profile,financials=b.financials,horizon=fin.horizon,
        grounded=generated.grounded,advanced_finance=fin,market_estimates=confirmed_market_request(state)))
    saved=SavedPlan(id=uuid4(),owner_id=user,title=plan.title,geography=plan.request.geography,
        currency=plan.currency,schema_version="1",snapshot=plan.model_dump(mode="json"))
    session.add(saved)
    state.saved_plan_ids.append(str(saved.id))
    # Flush the snapshot in the same transaction; a failed lease rolls it back.
    session.flush()
    return persist(session,row,user,payload.version,state)


@router.get("/{pid}/plans/{plan_id}")
def open_plan(pid:UUID,plan_id:UUID,session:Session=Depends(get_session),user:UUID|None=Depends(owner)):
    state=decode(get_project(session,pid,user))
    if str(plan_id) not in state.saved_plan_ids:
        raise HTTPException(404,"Plan not linked to this project.")
    return detail(lookup(session,plan_id,user))


@router.delete("/{pid}",status_code=204,response_class=Response)
def remove(pid:UUID,version:int=Query(ge=1),session:Session=Depends(get_session),user:UUID|None=Depends(owner)):
    row=get_project(session,pid,user);lease(row,version)
    result=session.execute(delete(ConversationProject).where(ConversationProject.id==pid,
        ConversationProject.owner_id==user,ConversationProject.version==version))
    if result.rowcount!=1:
        session.rollback()
        raise HTTPException(409,"Project changed; reload before deleting.")
    session.commit()
    return Response(status_code=204)
