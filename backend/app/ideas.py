from uuid import UUID
from datetime import datetime
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session
from .db import get_session
from .auth import owner
from .models import BusinessIdea

router = APIRouter(prefix='/api/v1/ideas', tags=['ideas'])

class IdeaInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=10, max_length=10000)
    geography: str = Field(min_length=1, max_length=200)
    currency: Annotated[str, StringConstraints(pattern=r'^[A-Z]{3}$')]

class IdeaOutput(IdeaInput):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    created_at: datetime

@router.post('', response_model=IdeaOutput, status_code=201)
def create_idea(payload: IdeaInput, session: Session = Depends(get_session), owner_id: UUID | None = Depends(owner)):
    idea = BusinessIdea(owner_id=owner_id, **payload.model_dump())
    session.add(idea)
    session.commit()
    session.refresh(idea)
    return idea

@router.get('/{idea_id}', response_model=IdeaOutput)
def read_idea(idea_id: UUID, session: Session = Depends(get_session), owner_id: UUID | None = Depends(owner)):
    idea = session.get(BusinessIdea, idea_id)
    if idea is None or idea.owner_id != owner_id:
        raise HTTPException(404, 'Business idea not found')
    return idea
