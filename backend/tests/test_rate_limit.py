from app.rate_limit import RateLimiter

def test_window_and_capacity():
    now=[0]
    limiter=RateLimiter(2,60,max_keys=2,clock=lambda:now[0])
    assert limiter.allow('a')
    assert limiter.allow('a')
    assert not limiter.allow('a')
    assert limiter.allow('b')
    assert not limiter.allow('c')
    now[0]=60
    assert limiter.allow('c')
    assert limiter.allow('a')
