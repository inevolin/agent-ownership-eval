import pytest
from ratelimit.limiter import RateLimiter
from ratelimit.service import Service

def test_retry_after():
    r = RateLimiter(5, 10)
    assert r.retry_after("a", 0) == 0
    assert r.allow("a", 1, 2)
    assert r.allow("a", 4, 3)
    assert r.retry_after("a", 5, 1) == 6
    assert r.retry_after("a", 5, 3) == 9
    assert r.retry_after("a", 5, 5) == 9
    assert r.retry_after("a", 14, 5) == 0

def test_service_weighted():
    s = Service(RateLimiter(3, 10))
    assert s.handle("u", 0, cost=3) == {"allowed":True,"remaining":0,"retry_after":10}
    assert s.handle("u", 2) == {"allowed":False,"remaining":0,"retry_after":8}

def test_retry_validation():
    r = RateLimiter(2, 5)
    r.allow("a", 3)
    with pytest.raises(ValueError):
        r.retry_after("a", 2)
    with pytest.raises(ValueError):
        r.retry_after("a", 3, cost=3)
