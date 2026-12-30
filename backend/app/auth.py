import hashlib
import hmac
import secrets
from datetime import timedelta
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .auth_support import now_utc, normalize_email, delivery_email, token_hash
from .config import get_settings
from .db import get_session
from .models import UserAccount, LoginSession, OAuthIdentity, AccountAction
from .email_outbox import queue_email, mail_enabled, browser_hint
from .rate_limit import RateLimiter

login_limit=RateLimiter(10,60)
register_limit=RateLimiter(5,60)
account_request_limit=RateLimiter(10,60)
action_target_limit=RateLimiter(3,600)
action_redeem_limit=RateLimiter(15,60)
SESSION_TTL=timedelta(hours=8)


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
    except (ValueError, TypeError):
        return False


class EmailPayload(BaseModel):
    email: str=Field(min_length=3,max_length=254)
    @field_validator('email')
    @classmethod
    def clean_email(cls,value):
        return normalize_email(value)


class Credentials(EmailPayload):
    password: str=Field(min_length=12,max_length=128)


class Account(BaseModel):
    id: UUID
    email: str


class AccountStatus(Account):
    email_verified: bool
    display_name: str | None
    providers: list[str]
    has_password: bool


class Token(BaseModel):
    access_token: str
    token_type: str='bearer'


class ActionToken(BaseModel):
    token: str=Field(min_length=40,max_length=128)


class ResetPassword(ActionToken):
    password: str=Field(min_length=12,max_length=128)


def enabled():
    if not get_settings().auth_required:
        raise HTTPException(403,'Account mode disabled')


def unauthorized():
    return HTTPException(401,'Invalid or expired credentials',headers={'WWW-Authenticate':'Bearer'})


def authenticated(credentials: HTTPAuthorizationCredentials | None=Depends(bearer),session: Session=Depends(get_session)):
    if not credentials or len(credentials.credentials)>128:
        raise unauthorized()
    login=session.get(LoginSession,token_hash(credentials.credentials))
    if login is None or login.expires_at<=now_utc():
        raise unauthorized()
    user=session.get(UserAccount,login.user_id)
    if user is None:
        raise unauthorized()
    return user


def owner(credentials: HTTPAuthorizationCredentials | None=Depends(bearer),session: Session=Depends(get_session)):
    if not get_settings().auth_required:
        return None
    return authenticated(credentials,session).id


def new_session(session, user, request):
    """Create bearer session and login-email event atomically."""
    token=secrets.token_urlsafe(32)
    digest=token_hash(token)
    session.add(LoginSession(token_hash=digest,user_id=user.id,expires_at=now_utc()+SESSION_TTL))
    queue_email(session,key='login:'+digest,recipient=user.email,kind='login',
                payload={'name':user.display_name,'when':now_utc().isoformat(timespec='seconds'),'browser':browser_hint(request)})
    return Token(access_token=token)


def issue_action(session, user, purpose, kind=None):
    """Caller holds account row lock (new accounts are isolated in their transaction)."""
    if not mail_enabled():
        return
    try:
        delivery_email(user.email)
    except ValueError:
        return
    ttl=timedelta(minutes=30) if purpose=='reset' else timedelta(hours=24)
    session.execute(delete(AccountAction).where(AccountAction.user_id==user.id,AccountAction.purpose==purpose))
    token=secrets.token_urlsafe(32)
    digest=token_hash(token)
    session.add(AccountAction(token_hash=digest,user_id=user.id,purpose=purpose,expires_at=now_utc()+ttl))
    session.flush()
    key='welcome:'+str(user.id) if kind=='welcome' else purpose+':'+digest
    queue_email(session,key=key,recipient=user.email,kind=kind or purpose,
                payload={'token':token,'action_hash':digest,'name':user.display_name},ttl=ttl)


def welcome_account(session, user):
    if user.email_verified_at:
        queue_email(session,key='welcome:'+str(user.id),recipient=user.email,kind='welcome',payload={'name':user.display_name})
    else:
        issue_action(session,user,'verify','welcome')


@router.post('/register',response_model=Account,status_code=201)
def register(payload: Credentials,request: Request,session: Session=Depends(get_session)):
    enabled()
    throttle(request,register_limit)
    try:
        delivery_email(payload.email)
    except ValueError:
        raise HTTPException(422,'Check account request fields.') from None
    user=UserAccount(email=payload.email,password_hash=hash_password(payload.password))
    session.add(user)
    try:
        session.flush()
        welcome_account(session,user)
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409,'Account cannot be created') from None
    session.refresh(user)
    return Account(id=user.id,email=user.email)


@router.post('/login',response_model=Token)
def login(payload: Credentials,request: Request,session: Session=Depends(get_session)):
    enabled()
    throttle(request,login_limit)
    user=session.scalar(select(UserAccount).where(UserAccount.email==payload.email).with_for_update())
    stored=user.password_hash if user and user.password_hash else '00'*16+':'+'00'*64
    valid=verify_password(payload.password,stored)
    if not user or not user.password_hash or not valid:
        raise unauthorized()
    if get_settings().require_verified_email and not user.email_verified_at:
        raise HTTPException(403,'Email verification required')
    result=new_session(session,user,request)
    session.commit()
    return result


@router.get('/me',response_model=Account)
def me(user: UserAccount=Depends(authenticated)):
    return Account(id=user.id,email=user.email)


@router.get('/account',response_model=AccountStatus)
def account_status(user: UserAccount=Depends(authenticated),session: Session=Depends(get_session)):
    providers=session.scalars(select(OAuthIdentity.provider).where(OAuthIdentity.user_id==user.id)).all()
    return AccountStatus(id=user.id,email=user.email,email_verified=user.email_verified_at is not None,
                         display_name=user.display_name,providers=sorted(providers),has_password=bool(user.password_hash))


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
    # Stable v1 API contract. Capability metadata is separate.
    return {'required':get_settings().auth_required}


@router.get('/capabilities')
def capabilities():
    from .oidc import provider_enabled
    s=get_settings()
    return {'google':provider_enabled('google',s),'apple':provider_enabled('apple',s),
            'email':s.auth_required and mail_enabled(s),
            'require_verified_email':s.require_verified_email}


def request_action(payload,request,session,purpose):
    enabled()
    throttle(request,account_request_limit)
    # Same response for unknown accounts, duplicate requests and configuration-disabled mail.
    if mail_enabled() and action_target_limit.allow(purpose+':'+token_hash(payload.email)):
        user=session.scalar(select(UserAccount).where(UserAccount.email==payload.email).with_for_update())
        if user and ((purpose=='verify' and not user.email_verified_at) or (purpose=='reset' and bool(user.password_hash))):
            issue_action(session,user,purpose)
            session.commit()
    return {'message':'If an eligible account exists and email delivery is configured, instructions will be sent.'}


@router.post('/forgot-password')
def forgot_password(payload:EmailPayload,request:Request,session:Session=Depends(get_session)):
    return request_action(payload,request,session,'reset')


@router.post('/resend-verification')
def resend_verification(payload:EmailPayload,request:Request,session:Session=Depends(get_session)):
    return request_action(payload,request,session,'verify')


def consume_action(session, raw, purpose):
    digest=token_hash(raw)
    candidate=session.get(AccountAction,digest)
    if candidate is None or candidate.purpose!=purpose:
        raise HTTPException(400,'Invalid or expired link')
    # Lock account first, then reread token to serialize recovery and replacement.
    user=session.scalar(select(UserAccount).where(UserAccount.id==candidate.user_id).with_for_update())
    action=session.scalar(select(AccountAction).where(AccountAction.token_hash==digest).with_for_update()
                          .execution_options(populate_existing=True))
    if user is None or action is None or action.purpose!=purpose or action.expires_at<=now_utc():
        raise HTTPException(400,'Invalid or expired link')
    session.delete(action)
    return user


@router.post('/verify-email')
def verify_email(payload:ActionToken,request:Request,session:Session=Depends(get_session)):
    enabled()
    throttle(request,action_redeem_limit)
    user=consume_action(session,payload.token,'verify')
    user.email_verified_at=user.email_verified_at or now_utc()
    session.commit()
    return {'message':'Email verified successfully. Sign in to continue.'}


@router.post('/reset-password')
def reset_password(payload:ResetPassword,request:Request,session:Session=Depends(get_session)):
    enabled()
    throttle(request,action_redeem_limit)
    user=consume_action(session,payload.token,'reset')
    if not user.password_hash:
        raise HTTPException(400,'Invalid or expired link')
    user.password_hash=hash_password(payload.password)
    user.email_verified_at=user.email_verified_at or now_utc()
    session.execute(delete(LoginSession).where(LoginSession.user_id==user.id))
    session.execute(delete(AccountAction).where(AccountAction.user_id==user.id,AccountAction.purpose=='verify'))
    session.commit()
    return {'message':'Password reset successfully. Sign in with your new password.'}


async def require_account_if_enabled(credentials: HTTPAuthorizationCredentials | None=Depends(bearer)):
    if get_settings().auth_required:
        from .db import get_engine
        from starlette.concurrency import run_in_threadpool
        def check():
            with Session(get_engine()) as session:
                authenticated(credentials,session)
        await run_in_threadpool(check)
