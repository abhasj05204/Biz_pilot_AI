import hashlib
import hmac
import secrets
from datetime import datetime, timezone, timedelta
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .config import get_settings
from .db import get_session
from .models import UserAccount, LoginSession

from .rate_limit import RateLimiter

login_limit=RateLimiter(10,60)
register_limit=RateLimiter(5,60)

def throttle(request, limiter):
    key=request.client.host if request.client else 'unknown'
    if not limiter.allow(key):
        raise HTTPException(429,'Too many account requests',headers={'Retry-After':'60'})

router=APIRouter(prefix='/api/v1/auth',tags=['authentication'])
bearer=HTTPBearer(auto_error=False)

def hash_password(password, salt=None):
    salt=secrets.token_bytes(16) if salt is None else salt
    digest=hashlib.scrypt(password.encode(),salt=salt,n=32768,r=8,p=1,maxmem=64*1024*1024)
    return salt.hex()+':'+digest.hex()

def verify_password(password, stored):
    try:
        return hmac.compare_digest(hash_password(password,bytes.fromhex(stored.split(':')[0])),stored)
    except ValueError:
        return False

def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()

class Credentials(BaseModel):
    email: str=Field(min_length=3,max_length=254)
    password: str=Field(min_length=12,max_length=128)
    @field_validator('email')
    @classmethod
    def normalize_email(cls,value):
        value=value.strip().lower()
        if value.count('@')!=1 or any(c.isspace() for c in value) or not all(value.split('@')):
            raise ValueError('Invalid email identifier')
        return value

class Account(BaseModel):
    id: UUID
    email: str

class Token(BaseModel):
    access_token: str
    token_type: str='bearer'

def unauthorized():
    return HTTPException(401,'Invalid or expired credentials',headers={'WWW-Authenticate':'Bearer'})

def authenticated(credentials: HTTPAuthorizationCredentials | None=Depends(bearer),session: Session=Depends(get_session)):
    if not credentials or len(credentials.credentials)>128:
        raise unauthorized()
    login=session.get(LoginSession,token_hash(credentials.credentials))
    if login is None or login.expires_at<=datetime.now(timezone.utc):
        raise unauthorized()
    user=session.get(UserAccount,login.user_id)
    if user is None:
        raise unauthorized()
    return user

def owner(credentials: HTTPAuthorizationCredentials | None=Depends(bearer),session: Session=Depends(get_session)):
    if not get_settings().auth_required:
        return None
    return authenticated(credentials,session).id

@router.post('/register',response_model=Account,status_code=201)
def register(payload: Credentials,request: Request,session: Session=Depends(get_session)):
    if not get_settings().auth_required:
        raise HTTPException(403,'Account mode disabled')
    throttle(request,register_limit)
    user=UserAccount(email=payload.email,password_hash=hash_password(payload.password))
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409,'Account cannot be created') from None
    session.refresh(user)
    return Account(id=user.id,email=user.email)

@router.post('/login',response_model=Token)
def login(payload: Credentials,request: Request,session: Session=Depends(get_session)):
    if not get_settings().auth_required:
        raise HTTPException(403,'Account mode disabled')
    throttle(request,login_limit)
    user=session.scalar(select(UserAccount).where(UserAccount.email==payload.email))
    stored=user.password_hash if user else '00'*16+':'+'00'*64
    valid=verify_password(payload.password,stored)
    if not user or not valid:
        raise unauthorized()
    token=secrets.token_urlsafe(32)
    session.add(LoginSession(token_hash=token_hash(token),user_id=user.id,expires_at=datetime.now(timezone.utc)+timedelta(hours=8)))
    session.commit()
    return Token(access_token=token)

@router.get('/me',response_model=Account)
def me(user: UserAccount=Depends(authenticated)):
    return Account(id=user.id,email=user.email)

@router.post('/logout',status_code=204,response_class=Response)
def logout(credentials: HTTPAuthorizationCredentials | None=Depends(bearer),session: Session=Depends(get_session)):
    if credentials and len(credentials.credentials)<=128:
        row=session.get(LoginSession,token_hash(credentials.credentials))
        if row:
            session.delete(row)
            session.commit()
    return Response(status_code=204)

@router.get('/mode')
def mode():
    return {'required':get_settings().auth_required}

async def require_account_if_enabled(credentials: HTTPAuthorizationCredentials | None=Depends(bearer)):
    if get_settings().auth_required:
        from .db import get_engine
        from starlette.concurrency import run_in_threadpool
        def check():
            with Session(get_engine()) as session:
                authenticated(credentials,session)
        await run_in_threadpool(check)
