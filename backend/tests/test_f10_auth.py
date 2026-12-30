"""Provider-independent tests: real signing and PostgreSQL, mocked network transport.

No external provider credentials, live delivery or third-party network calls.
"""
import json
import os
from datetime import timedelta
from uuid import uuid4
from urllib.parse import urlsplit,parse_qs,urlencode
import jwt
import pytest
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.asymmetric import rsa,ec
from cryptography.hazmat.primitives.serialization import Encoding,PrivateFormat,NoEncryption
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import auth,oidc
from app.auth_support import now_utc,token_hash,delivery_email
from app.config import get_settings,Settings
from app.db import get_engine
from app.main import create_app,AuthAccessLogFilter
from app.models import UserAccount,OAuthIdentity,AccountAction,EmailOutbox
from app.email_outbox import process_next,mail_enabled,build_message

ROOT='https://bizpilot.example.test'
BASE='/api/v1/auth/'
PASSWORD='a strong test password'
NEW_PASSWORD='a different test password'

def params(result):
    assert result.status_code==200,result.text
    return {k:v[0] for k,v in parse_qs(urlsplit(result.json()['authorization_url']).query).items()}

def signed_claims(provider='google',**changes):
    now=now_utc()
    claims=dict(iss=oidc.PROVIDERS[provider]['issuers'][0],aud=provider+'-client',sub='stable-subject',iat=now,
                exp=now+timedelta(minutes=5),nonce='browser-bound-nonce',email='founder@example.test',email_verified=True)
    claims.update(changes)
    return claims

def test_real_provider_id_token_signature_and_claims():
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    jwk=json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    jwk.update(kid='trusted',use='sig',alg='RS256')
    s=Settings(google_client_id='google-client',apple_client_id='apple-client')
    for provider in ('google','apple'):
        def token(**changes):
            return jwt.encode(signed_claims(provider,**changes),key,algorithm='RS256',headers={'kid':'trusted'})
        assert oidc.validate_id_token(token(),[jwk],provider,s,'browser-bound-nonce')['sub']=='stable-subject'
        for delta in ({'aud':'wrong-client'},{'iss':'https://wrong.invalid'},
                      {'nonce':'wrong'},{'exp':now_utc()-timedelta(minutes=10)},
                      {'iat':now_utc()+timedelta(minutes=10)},
                      {'aud':[provider+'-client','other']}, {'azp':'wrong'}):
            with pytest.raises((jwt.PyJWTError,ValueError)):
                oidc.validate_id_token(token(**delta),[jwk],provider,s,'browser-bound-nonce')
        bad_key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        with pytest.raises(jwt.PyJWTError):
            oidc.validate_id_token(jwt.encode(signed_claims(provider),bad_key,algorithm='RS256',headers={'kid':'trusted'}),
                                   [jwk],provider,s,'browser-bound-nonce')
        with pytest.raises(ValueError):
            oidc.validate_id_token(token(),[jwk,jwk],provider,s,'browser-bound-nonce')

def test_apple_client_secret_es256():
    key=ec.generate_private_key(ec.SECP256R1())
    secret=key.private_bytes(Encoding.PEM,PrivateFormat.PKCS8,NoEncryption()).decode()
    s=Settings(auth_required=True,auth_public_origin=ROOT,apple_client_id='app-id',apple_team_id='team-id',
               apple_key_id='key-id',apple_private_key=secret.replace('\n','\\n'))
    assert oidc.provider_enabled('apple',s)
    raw=oidc.client_secret('apple',s)
    assert jwt.get_unverified_header(raw)['kid']=='key-id'
    assert jwt.decode(raw,key.public_key(),algorithms=['ES256'],audience='https://appleid.apple.com',
                      issuer='team-id')['sub']=='app-id'
    assert not oidc.provider_enabled('apple',s.model_copy(update={'auth_public_origin':'http://localhost:5173'}))

def test_provider_and_mail_fail_closed():
    s=Settings(auth_required=True,auth_public_origin=ROOT)
    assert not oidc.provider_enabled('google',s)
    assert not oidc.provider_enabled('apple',s)
    assert not mail_enabled(s)
    assert not oidc.provider_enabled('google',Settings(auth_required=True,auth_public_origin='http://evil.example',
                                                        google_client_id='g',google_client_secret='gs'))

def test_single_mail_recipient():
    assert delivery_email('founder+pilot@example.test')=='founder+pilot@example.test'
    for invalid in ('first,other@example.test','first<@example.test','name@example.test,other','a..b@example.test','name@example.test\r\nBcc:test@example.test'):
        with pytest.raises(ValueError):
            delivery_email(invalid)


def test_access_log_redaction():
    import logging
    msg=logging.LogRecord('uvicorn.access',logging.INFO,'',0,'%s %s %s %s %s',
                          ('client','GET','/api/v1/auth/oauth/google/callback?code=SECRET&state=TOKEN','1.1',303),None)
    assert AuthAccessLogFilter().filter(msg)
    assert 'SECRET' not in msg.getMessage() and 'TOKEN' not in msg.getMessage()

@pytest.fixture
def client(monkeypatch):
    if not os.getenv('BIZPILOT_DATABASE_URL'):
        pytest.skip('Requires PostgreSQL')
    monkeypatch.setenv('BIZPILOT_AUTH_REQUIRED','true')
    monkeypatch.setenv('BIZPILOT_AUTH_PUBLIC_ORIGIN',ROOT)
    monkeypatch.setenv('BIZPILOT_EMAIL_WORKER_ENABLED','false')
    monkeypatch.setenv('BIZPILOT_GOOGLE_CLIENT_ID','google-client')
    monkeypatch.setenv('BIZPILOT_GOOGLE_CLIENT_SECRET','fake-secret')
    monkeypatch.setenv('BIZPILOT_APPLE_CLIENT_ID','apple-client')
    monkeypatch.setenv('BIZPILOT_APPLE_TEAM_ID','test-team')
    monkeypatch.setenv('BIZPILOT_APPLE_KEY_ID','test-key')
    monkeypatch.setenv('BIZPILOT_APPLE_PRIVATE_KEY',ec.generate_private_key(ec.SECP256R1()).private_bytes(
        Encoding.PEM,PrivateFormat.PKCS8,NoEncryption()).decode().replace('\n','\\n'))
    monkeypatch.setenv('BIZPILOT_SMTP_HOST','smtp.example.test')
    monkeypatch.setenv('BIZPILOT_SMTP_FROM','notify@example.test')
    monkeypatch.setenv('BIZPILOT_EMAIL_OUTBOX_KEY',Fernet.generate_key().decode())
    monkeypatch.setenv('BIZPILOT_REQUIRE_VERIFIED_EMAIL','false')
    for limiter in (auth.login_limit,auth.register_limit,auth.account_request_limit,auth.action_target_limit,auth.action_redeem_limit,oidc.oauth_limit):
        limiter.entries.clear()
    get_settings.cache_clear()
    try:
        with TestClient(create_app(),base_url=ROOT,follow_redirects=False) as c:
            yield c
    finally:
        get_settings.cache_clear()
        for limiter in (auth.login_limit,auth.register_limit,auth.account_request_limit,auth.action_target_limit,auth.action_redeem_limit,oidc.oauth_limit):
            limiter.entries.clear()

def email():
    return str(uuid4())+'@example.test'

def register(c,address):
    r=c.post(BASE+'register',json={'email':address,'password':PASSWORD})
    assert r.status_code==201,r.text
    return r.json()

def login(c,address,password=PASSWORD):
    r=c.post(BASE+'login',json={'email':address,'password':password})
    assert r.status_code==200,r.text
    return {'Authorization':'Bearer '+r.json()['access_token']}

def get_mail(address,kind):
    with Session(get_engine()) as s:
        row=s.scalar(select(EmailOutbox).where(EmailOutbox.recipient==address,EmailOutbox.kind==kind).order_by(EmailOutbox.created_at.desc()))
        assert row is not None
        payload=json.loads(Fernet(get_settings().email_outbox_key.get_secret_value()).decrypt(row.encrypted_payload.encode()))
        return row.idempotency_key,payload

def test_recovery_verification_outbox_and_reset(client):
    c=client
    address=email()
    user=register(c,address)
    assert c.get(BASE+'me').status_code==401  # explicit login preserved
    welcome,payload=get_mail(address,'welcome')
    verify=payload['token']
    with Session(get_engine()) as s:
        assert s.get(AccountAction,token_hash(verify)).purpose=='verify'
        assert s.get(AccountAction,verify) is None
        assert verify not in s.get(EmailOutbox,welcome).encrypted_payload
    headers=login(c,address)
    _,logged=get_mail(address,'login')
    assert 'when' in logged and 'browser' in logged
    assert c.get(BASE+'account',headers=headers).json()['email_verified'] is False
    assert c.post(BASE+'verify-email',json={'token':verify}).status_code==200
    assert c.post(BASE+'verify-email',json={'token':verify}).status_code==400
    assert c.get(BASE+'account',headers=headers).json()['email_verified'] is True
    unknown=c.post(BASE+'forgot-password',json={'email':email()})
    found=c.post(BASE+'forgot-password',json={'email':address})
    assert unknown.json()==found.json() and unknown.status_code==found.status_code==200
    _,reset=get_mail(address,'reset')
    # Second request invalidates old token.
    assert c.post(BASE+'forgot-password',json={'email':address}).status_code==200
    key,new_reset=get_mail(address,'reset')
    assert c.post(BASE+'reset-password',json={'token':reset['token'],'password':NEW_PASSWORD}).status_code==400
    assert c.post(BASE+'reset-password',json={'token':new_reset['token'],'password':NEW_PASSWORD}).status_code==200
    assert c.post(BASE+'reset-password',json={'token':new_reset['token'],'password':NEW_PASSWORD}).status_code==400
    assert c.get(BASE+'me',headers=headers).status_code==401
    assert c.post(BASE+'login',json={'email':address,'password':PASSWORD}).status_code==401
    new_headers=login(c,address,NEW_PASSWORD)
    assert c.get(BASE+'me',headers=new_headers).json()['id']==user['id']
    short=c.post(BASE+'login',json={'email':address,'password':'SECRET-ONE'})
    assert short.status_code==422 and 'SECRET-ONE' not in short.text

def test_outbox_mocked_delivery_retry_idempotency(client):
    address=email()
    register(client,address)
    key,payload=get_mail(address,'welcome')
    with Session(get_engine()) as s:
        # Isolate other test-created pending jobs from this transport test.
        selected=s.scalars(select(EmailOutbox).where(EmailOutbox.status=='pending',EmailOutbox.idempotency_key!=key)).all()
        for row in selected:row.next_attempt_at=now_utc()+timedelta(days=2)
        s.commit()
        captured=[]
        def bad(message,settings):
            captured.append(message)
            raise OSError('simulated network failure')
        assert process_next(s,transport=bad)
        row=s.get(EmailOutbox,key)
        assert row.status=='pending' and row.attempts==1
        row.next_attempt_at=now_utc()-timedelta(seconds=1)
        s.commit()
        assert process_next(s,transport=lambda m,settings:captured.append(m))
        row=s.get(EmailOutbox,key)
        assert row.status=='sent' and row.attempts==2 and row.encrypted_payload is None
        assert captured[0]['Message-ID']==captured[1]['Message-ID']
        assert captured[1]['To']==address and payload['token'] in captured[1].get_body(('plain',)).get_content()
        assert not process_next(s,transport=lambda m,settings:pytest.fail('Duplicate delivery'))

def test_google_pkce_state_replay_and_handoff(client,monkeypatch):
    c=client
    address=email();subject=str(uuid4())
    called=[]
    def exchange(provider,s,code,nonce,pkce):
        called.append((provider,code,nonce,pkce))
        return {'sub':subject,'email':address,'email_verified':True,'name':'Founder'}
    monkeypatch.setattr(oidc,'exchange_identity',exchange)
    start=c.post(BASE+'oauth/google/start',json={})
    p=params(start)
    assert p['code_challenge_method']=='S256'
    assert p['nonce'] and p['state']
    assert 'HttpOnly' in start.headers['set-cookie']
    # Other cookie jar cannot consume state, even when it knows the state value.
    with TestClient(create_app(),base_url=ROOT,follow_redirects=False) as other:
        r=other.get(BASE+'oauth/google/callback',params={'code':'fake','state':p['state']})
        assert r.headers['location'].endswith('oauth=invalid')
    r=c.get(BASE+'oauth/google/callback',params={'code':'fake','state':p['state']})
    assert r.status_code==303 and r.headers['location']==ROOT+'/workspace?oauth=complete'
    assert called[0][2]==p['nonce']
    import hashlib
    assert oidc.b64url(hashlib.sha256(called[0][3].encode()).digest())==p['code_challenge']
    assert 'bp_oauth_handoff' in r.headers.get_list('set-cookie')[-1]
    replay=c.get(BASE+'oauth/google/callback',params={'code':'fake','state':p['state']})
    assert replay.headers['location'].endswith('oauth=invalid')
    exchanged=c.post(BASE+'oauth/exchange',json={})
    assert exchanged.status_code==200,exchanged.text
    headers={'Authorization':'Bearer '+exchanged.json()['access_token']}
    data=c.get(BASE+'account',headers=headers).json()
    assert data['email']==address and data['email_verified'] and data['providers']==['google']
    assert not data['has_password']
    assert c.post(BASE+'oauth/exchange',json={}).status_code==401
    assert c.post(BASE+'login',json={'email':address,'password':PASSWORD}).status_code==401

def test_apple_form_post_private_relay_repeated_login(client,monkeypatch):
    c=client
    address=str(uuid4())+'@privaterelay.appleid.com';subject=str(uuid4())
    claims={'sub':subject,'email':address,'email_verified':'true'}
    monkeypatch.setattr(oidc,'exchange_identity',lambda *a: claims)
    result=c.post(BASE+'oauth/apple/start',json={})
    p=params(result)
    assert p['response_mode']=='form_post' and 'SameSite=none' in result.headers['set-cookie']
    r=c.post(BASE+'oauth/apple/callback',data={'code':'apple-code','state':p['state'],'user':json.dumps({'name':{'firstName':'First','lastName':'User'}})})
    assert r.headers['location'].endswith('oauth=complete')
    t=c.post(BASE+'oauth/exchange',json={}).json()
    info=c.get(BASE+'account',headers={'Authorization':'Bearer '+t['access_token']}).json()
    assert info['email']==address and info['display_name']=='First User'
    claims.pop('email')
    p=params(c.post(BASE+'oauth/apple/start',json={}))
    assert c.post(BASE+'oauth/apple/callback',data={'code':'next-code','state':p['state']}).headers['location'].endswith('oauth=complete')
    t=c.post(BASE+'oauth/exchange',json={}).json()
    later=c.get(BASE+'account',headers={'Authorization':'Bearer '+t['access_token']}).json()
    assert later['id']==info['id'] and later['display_name']=='First User'

def test_existing_account_no_automatic_merge_and_explicit_link(client,monkeypatch):
    c=client
    address=email();subject=str(uuid4())
    existing=register(c,address)
    claims={'sub':subject,'email':address,'email_verified':True}
    monkeypatch.setattr(oidc,'exchange_identity',lambda *a: claims)
    p=params(c.post(BASE+'oauth/google/start',json={}))
    r=c.get(BASE+'oauth/google/callback',params={'code':'test','state':p['state']})
    assert r.headers['location'].endswith('oauth=conflict')
    assert c.post(BASE+'oauth/exchange',json={}).status_code==401
    headers=login(c,address)
    assert c.post(BASE+'oauth/google/start',json={'link':True},headers=headers).status_code==403
    p=params(c.post(BASE+'oauth/google/start',json={'link':True,'password':PASSWORD},headers=headers))
    r=c.get(BASE+'oauth/google/callback',params={'code':'test','state':p['state']})
    assert r.headers['location'].endswith('oauth=complete')
    t=c.post(BASE+'oauth/exchange',json={}).json()
    info=c.get(BASE+'account',headers={'Authorization':'Bearer '+t['access_token']}).json()
    assert info['id']==existing['id'] and info['providers']==['google']
    assert c.get(BASE+'me',headers=headers).status_code==401

def test_oauth_cancel_origin_and_invalid_provider(client):
    c=client
    assert c.post(BASE+'oauth/google/start',json={},headers={'Origin':'https://evil.example'}).status_code==403
    assert c.post(BASE+'oauth/invalid/start',json={}).status_code==503
    p=params(c.post(BASE+'oauth/google/start',json={}))
    r=c.get(BASE+'oauth/google/callback',params={'error':'access_denied','state':p['state']})
    assert r.headers['location'].endswith('oauth=cancelled')
    assert c.post(BASE+'oauth/exchange',json={}).status_code==401
