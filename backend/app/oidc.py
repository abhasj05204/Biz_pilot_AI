"""Fixed-endpoint server-side Google and Apple OpenID Connect authorization flows.

One-time browser-bound state, nonce, Google S256 PKCE, verified signed provider ID
tokens, explicit account linking and browser handoff. No application bearer or
provider identity payload is placed in redirects.
"""
import base64
import hashlib
import hmac
import ipaddress
import json
import secrets
from datetime import timedelta
from urllib.parse import urlencode, parse_qs, urlsplit

import httpx
import jwt
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePrivateKey
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, SecretStr, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from .auth import bearer, authenticated, enabled, throttle, new_session, welcome_account, verify_password, SESSION_TTL
from .auth_support import token_hash, now_utc, delivery_email, public_origin
from .config import get_settings
from .db import get_session
from .models import OAuthAttempt, OAuthIdentity, UserAccount, LoginSession, OAuthHandoff
from .rate_limit import RateLimiter

router=APIRouter(prefix='/api/v1/auth/oauth',tags=['OAuth'])
oauth_limit=RateLimiter(15,60)
PROVIDERS={
    'google':{'authorize':'https://accounts.google.com/o/oauth2/v2/auth',
              'token':'https://oauth2.googleapis.com/token','jwks':'https://www.googleapis.com/oauth2/v3/certs',
              'issuers':['https://accounts.google.com','accounts.google.com']},
    'apple':{'authorize':'https://appleid.apple.com/auth/authorize',
             'token':'https://appleid.apple.com/auth/token','jwks':'https://appleid.apple.com/auth/keys',
             'issuers':['https://appleid.apple.com']},
}
CALLBACK='/api/v1/auth/oauth/{}/callback'
HANDOFF='bp_oauth_handoff'
EXCHANGE='/api/v1/auth/oauth/exchange'


def valid_secret(s):
    return bool(s and s.get_secret_value().strip())


def apple_key(s):
    return load_pem_private_key(s.apple_private_key.get_secret_value().replace('\\n','\n').encode(),password=None)


def provider_enabled(provider,s=None):
    s=s or get_settings()
    base=public_origin(s)
    if not s.auth_required or not base:
        return False
    if provider=='google':
        return bool(s.google_client_id and s.google_client_id.strip() and valid_secret(s.google_client_secret))
    if provider=='apple':
        host=urlsplit(base).hostname
        try:
            ipaddress.ip_address(host)
            return False
        except ValueError:
            pass
        if not (base.startswith('https://') and '.' in host and all((s.apple_client_id,s.apple_team_id,s.apple_key_id)) and valid_secret(s.apple_private_key)):
            return False
        try:
            key=apple_key(s)
            return isinstance(key,EllipticCurvePrivateKey) and key.curve.name=='secp256r1'
        except (TypeError,ValueError):
            return False
    return False


def origin_check(request,s):
    origin=request.headers.get('origin')
    # Cross-site JS cannot read a JSON result without CORS. Restrict present browser
    # Origin anyway; form_post callbacks use provider-specific state/cookie instead.
    if origin is not None and origin != public_origin(s):
        raise HTTPException(403,'Invalid request origin')


def callback_uri(provider,s):
    return public_origin(s)+CALLBACK.format(provider)


def client_id(provider,s):
    return s.google_client_id if provider=='google' else s.apple_client_id


def client_secret(provider,s):
    if provider=='google':
        return s.google_client_secret.get_secret_value()
    now=now_utc()
    return jwt.encode({'iss':s.apple_team_id,'sub':s.apple_client_id,'aud':'https://appleid.apple.com',
                       'iat':now,'exp':now+timedelta(minutes=5)},apple_key(s),algorithm='ES256',
                      headers={'kid':s.apple_key_id})


def b64url(value):
    return base64.urlsafe_b64encode(value).rstrip(b'=').decode()


def read_json(response):
    response.raise_for_status()
    if len(response.content)>128_000:
        raise ValueError('Provider payload too large')
    data=response.json()
    if not isinstance(data,dict):
        raise ValueError('Invalid provider response')
    return data


def validate_id_token(raw, keys, provider, s, nonce):
    if not isinstance(raw,str) or len(raw)>30_000:
        raise ValueError('Invalid identity token')
    header=jwt.get_unverified_header(raw)
    if header.get('alg')!='RS256' or not isinstance(header.get('kid'),str):
        raise ValueError('Unexpected identity token algorithm')
    candidates=[k for k in keys if isinstance(k,dict) and k.get('kid')==header['kid']
                and k.get('kty')=='RSA' and k.get('use','sig')=='sig' and k.get('alg','RS256')=='RS256']
    if len(candidates)!=1:
        raise ValueError('Unrecognized signing key')
    key=jwt.PyJWK.from_dict(candidates[0],algorithm='RS256').key
    claims=jwt.decode(raw,key,algorithms=['RS256'],audience=client_id(provider,s),
                      issuer=PROVIDERS[provider]['issuers'],leeway=30,
                      options={'require':['iss','aud','sub','iat','exp','nonce']})
    if not isinstance(claims.get('nonce'),str) or not hmac.compare_digest(claims['nonce'],nonce):
        raise ValueError('Invalid token nonce')
    if 'azp' in claims and claims['azp']!=client_id(provider,s):
        raise ValueError('Invalid authorized party')
    if isinstance(claims['aud'],list) and len(claims['aud'])>1 and claims.get('azp')!=client_id(provider,s):
        raise ValueError('Invalid multi-audience token')
    subject=claims['sub']
    if not isinstance(subject,str) or not subject or len(subject)>255 or not subject.isprintable():
        raise ValueError('Invalid subject')
    return claims


def exchange_identity(provider,s,code,nonce,pkce):
    data={'grant_type':'authorization_code','code':code,'client_id':client_id(provider,s),
          'client_secret':client_secret(provider,s),'redirect_uri':callback_uri(provider,s)}
    if pkce:
        data['code_verifier']=pkce
    # TLS fixed provider URLs, no redirects, bounded network wait.
    with httpx.Client(timeout=10,follow_redirects=False) as client:
        tokens=read_json(client.post(PROVIDERS[provider]['token'],data=data))
        keys=read_json(client.get(PROVIDERS[provider]['jwks'])).get('keys')
    if not isinstance(keys,list):
        raise ValueError('Provider signing keys missing')
    return validate_id_token(tokens.get('id_token'),keys,provider,s,nonce)


def provider_cookie(provider):
    return 'bp_oauth_'+provider


class StartPayload(BaseModel):
    link:bool=False
    password:SecretStr | None=Field(default=None,max_length=128)


@router.post('/{provider}/start')
def start(provider:str,payload:StartPayload,request:Request,response:Response,
          credentials:HTTPAuthorizationCredentials|None=Depends(bearer),session:Session=Depends(get_session)):
    enabled()
    throttle(request,oauth_limit)
    s=get_settings()
    origin_check(request,s)
    if not provider_enabled(provider,s):
        raise HTTPException(503,'Sign-in provider is not configured')
    link_hash=None
    if payload.link:
        user=authenticated(credentials,session)
        link_hash=token_hash(credentials.credentials)
        existing=session.get(LoginSession,link_hash)
        if user.password_hash:
            if not payload.password or not verify_password(payload.password.get_secret_value(),user.password_hash):
                raise HTTPException(403,'Confirm your current password to link a provider')
        elif existing.expires_at<now_utc()+SESSION_TTL-timedelta(minutes=5):
            raise HTTPException(403,'Sign in again before linking another provider')
    elif credentials:
        raise HTTPException(403,'Use account settings to link a sign-in provider')
    state,browser,nonce=[secrets.token_urlsafe(32) for _ in range(3)]
    verifier=secrets.token_urlsafe(48) if provider=='google' else None
    now=now_utc()
    session.execute(delete(OAuthAttempt).where(OAuthAttempt.expires_at<now))
    session.add(OAuthAttempt(state_hash=token_hash(state),provider=provider,browser_hash=token_hash(browser),
                             nonce=nonce,pkce_verifier=verifier,link_session_hash=link_hash,
                             expires_at=now+timedelta(minutes=10)))
    session.commit()
    params={'client_id':client_id(provider,s),'redirect_uri':callback_uri(provider,s),'response_type':'code',
            'scope':'openid email profile' if provider=='google' else 'name email','state':state,'nonce':nonce}
    if verifier:
        params.update(code_challenge=b64url(hashlib.sha256(verifier.encode()).digest()),code_challenge_method='S256')
    if provider=='apple':
        params['response_mode']='form_post'
    else:
        params['prompt']='select_account'
    response.set_cookie(provider_cookie(provider),browser,max_age=600,httponly=True,
                        secure=public_origin(s).startswith('https://'),
                        samesite='none' if provider=='apple' else 'lax',path=CALLBACK.format(provider))
    return {'authorization_url':PROVIDERS[provider]['authorize']+'?'+urlencode(params)}


def redirect(s,provider,result,handoff=None):
    # Fixed frontend path; no external open redirects or raw error data.
    response=RedirectResponse((public_origin(s) or '')+'/workspace?oauth='+result,status_code=303,
                              headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})
    response.delete_cookie(provider_cookie(provider),path=CALLBACK.format(provider),
                           secure=bool(public_origin(s) and public_origin(s).startswith('https://')),
                           httponly=True,samesite='none' if provider=='apple' else 'lax')
    if handoff:
        response.set_cookie(HANDOFF,handoff,path=EXCHANGE,max_age=120,httponly=True,samesite='strict',
                            secure=public_origin(s).startswith('https://'))
    return response


def safe_name(provider,claims,user_json):
    name=claims.get('name')
    if provider=='apple' and not name and user_json:
        try:
            raw=json.loads(user_json)
            parts=raw.get('name',{})
            name=' '.join(parts.get(k,'') for k in ('firstName','lastName') if isinstance(parts.get(k,''),str))
        except (AttributeError,TypeError,ValueError):
            return None
    if isinstance(name,str):
        return ''.join(c for c in name if c.isprintable()).strip()[:160] or None
    return None


def complete(provider,values,request,session):
    s=get_settings()
    if not provider_enabled(provider,s):
        return redirect(s,provider,'unavailable')
    state,code=values.get('state'),values.get('code')
    browser=request.cookies.get(provider_cookie(provider))
    if not state or not browser or len(state)>128 or len(browser)>128:
        return redirect(s,provider,'invalid')
    attempt=session.scalar(select(OAuthAttempt).where(OAuthAttempt.state_hash==token_hash(state)).with_for_update())
    if (not attempt or attempt.provider!=provider or attempt.expires_at<=now_utc() or
            not hmac.compare_digest(attempt.browser_hash,token_hash(browser))):
        return redirect(s,provider,'invalid')
    nonce,pkce,link_hash=attempt.nonce,attempt.pkce_verifier,attempt.link_session_hash
    session.delete(attempt)
    session.commit()  # consume even on cancellation/provider failure, never replay.
    if values.get('error'):
        return redirect(s,provider,'cancelled')
    if not code or len(code)>4096:
        return redirect(s,provider,'invalid')
    try:
        claims=exchange_identity(provider,s,code,nonce,pkce)
    except (httpx.HTTPError,jwt.PyJWTError,ValueError,TypeError,KeyError):
        return redirect(s,provider,'failed')
    email=None
    if claims.get('email_verified') is True or claims.get('email_verified')=='true':
        try:
            email=delivery_email(claims.get('email'))
        except ValueError:
            pass
    try:
        identity=session.get(OAuthIdentity,{'provider':provider,'subject':claims['sub']})
        name=safe_name(provider,claims,values.get('user'))
        if link_hash:
            link=session.get(LoginSession,link_hash)
            if not link or link.expires_at<=now_utc():
                return redirect(s,provider,'conflict')
            user=session.scalar(select(UserAccount).where(UserAccount.id==link.user_id).with_for_update())
            link=session.scalar(select(LoginSession).where(LoginSession.token_hash==link_hash).with_for_update().execution_options(populate_existing=True))
            if not link or link.expires_at<=now_utc() or not user or email!=user.email or (identity and identity.user_id!=user.id):
                return redirect(s,provider,'conflict')
            if not identity:
                prior=session.scalar(select(OAuthIdentity).where(OAuthIdentity.provider==provider,OAuthIdentity.user_id==user.id))
                if prior:
                    return redirect(s,provider,'conflict')
                session.add(OAuthIdentity(provider=provider,subject=claims['sub'],user_id=user.id,provider_email=email))
            user.email_verified_at=user.email_verified_at or now_utc()
            if name and not user.display_name:
                user.display_name=name
            session.delete(link)
        elif identity:
            user=session.get(UserAccount,identity.user_id)
            if user is None:
                return redirect(s,provider,'conflict')
        else:
            if not email:
                return redirect(s,provider,'unverified')
            if session.scalar(select(UserAccount).where(UserAccount.email==email)):
                return redirect(s,provider,'conflict')  # Never auto-merge based on email.
            user=UserAccount(email=email,password_hash='',email_verified_at=now_utc(),display_name=name)
            session.add(user)
            session.flush()
            session.add(OAuthIdentity(provider=provider,subject=claims['sub'],user_id=user.id,provider_email=email))
            welcome_account(session,user)
        handoff=secrets.token_urlsafe(32)
        now=now_utc()
        session.execute(delete(OAuthHandoff).where(OAuthHandoff.expires_at<now))
        session.add(OAuthHandoff(token_hash=token_hash(handoff),user_id=user.id,expires_at=now+timedelta(minutes=2)))
        session.commit()
    except IntegrityError:
        session.rollback()
        return redirect(s,provider,'conflict')
    return redirect(s,provider,'complete',handoff)


@router.get('/google/callback')
def google_callback(request:Request,session:Session=Depends(get_session)):
    throttle(request,oauth_limit)
    return complete('google',request.query_params,request,session)


@router.post('/apple/callback')
async def apple_callback(request:Request,session:Session=Depends(get_session)):
    throttle(request,oauth_limit)
    raw=await request.body()
    if len(raw)>32_000 or request.headers.get('content-type','').split(';')[0]!='application/x-www-form-urlencoded':
        return redirect(get_settings(),'apple','invalid')
    try:
        values={k:v[0] for k,v in parse_qs(raw.decode(),max_num_fields=20).items() if len(v)==1}
    except (ValueError,UnicodeDecodeError):
        return redirect(get_settings(),'apple','invalid')
    return await run_in_threadpool(complete,'apple',values,request,session)


@router.post('/exchange')
def handoff_exchange(request:Request,response:Response,session:Session=Depends(get_session)):
    enabled()
    throttle(request,oauth_limit)
    origin_check(request,get_settings())
    raw=request.cookies.get(HANDOFF)
    if not raw or len(raw)>128:
        raise HTTPException(401,'Sign-in link invalid or expired')
    row=session.scalar(select(OAuthHandoff).where(OAuthHandoff.token_hash==token_hash(raw)).with_for_update())
    if not row or row.expires_at<=now_utc():
        raise HTTPException(401,'Sign-in link invalid or expired')
    user=session.get(UserAccount,row.user_id)
    if user is None:
        raise HTTPException(401,'Sign-in link invalid or expired')
    session.delete(row)
    token=new_session(session,user,request)
    session.commit()
    response.delete_cookie(HANDOFF,path=EXCHANGE,httponly=True,samesite='strict',
                           secure=public_origin(get_settings()).startswith('https://'))
    return token
