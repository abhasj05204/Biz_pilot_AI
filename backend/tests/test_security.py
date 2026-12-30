from fastapi.testclient import TestClient
from app.main import create_app

def test_security_headers():
    r=TestClient(create_app()).get('/health')
    assert r.headers['x-content-type-options']=='nosniff'
    assert r.headers['x-frame-options']=='DENY'

def test_oversized_request():
    r=TestClient(create_app()).post('/api/v1/intelligence/analyze',content=b'x'*(2*1024*1024+1))
    assert r.status_code==413
    assert r.headers['cache-control']=='no-store'

def test_valid_request():
    r=TestClient(create_app()).post('/api/v1/strategies/recommend',json=dict(delivery='hybrid',recurring_need=False,has_inventory=False,serves_businesses=False,low_capital=False))
    assert r.status_code==200
    assert len(r.json())==5
    assert r.headers['cache-control']=='no-store'

def test_f10_security_header_policy_and_declared_oversize():
    c=TestClient(create_app())
    r=c.get('/health')
    assert r.headers['permissions-policy']=='camera=(), microphone=(), geolocation=()'
    assert r.headers['x-permitted-cross-domain-policies']=='none'
    # A small request that declares an oversized body must be stopped early.
    r=c.post('/api/v1/strategies/recommend',content=b'{}',headers={'content-length':str(2*1024*1024+1)})
    assert r.status_code==413 and r.headers['cache-control']=='no-store'
    r=c.post('/api/v1/strategies/recommend',content=b'{}',headers={'content-length':'-1'})
    assert r.status_code==400 and r.headers['cache-control']=='no-store'

def test_f10_chunked_body_still_bounded_without_length():
    c=TestClient(create_app())
    chunks=(b'x'*1024*1024 for _ in range(3))
    r=c.post('/api/v1/strategies/recommend',content=chunks)
    assert r.status_code==413
