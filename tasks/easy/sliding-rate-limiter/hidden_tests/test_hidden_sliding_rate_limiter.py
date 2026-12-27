import pytest
from ratelimit.limiter import RateLimiter

def test_weighted_and_rejected():
    r = RateLimiter(5, 10)
    assert r.allow("a", 0, cost=3)
    assert not r.allow("a", 2, cost=3)
    assert r.remaining("a", 2) == 2
    assert r.allow("a", 3, cost=2)
    assert r.remaining("a", 10) == 3
    assert r.remaining("a", 13) == 5

def test_independent_keys():
    r = RateLimiter(1, 5)
    assert r.allow("a", 100)
    assert r.allow("b", 0)
    assert not r.allow("a", 100)

def test_invalid_time_is_atomic():
    r = RateLimiter(1, 5)
    assert r.allow("a", 10)
    assert not r.allow("a", 12)
    for now in [11, -1, float("nan"), float("inf")]:
        with pytest.raises(ValueError):
            r.allow("a", now)
    assert r.remaining("a", 12) == 0
    with pytest.raises(ValueError):
        r.allow("a", 20, cost=0)
    assert r.remaining("a", 12) == 0

@pytest.mark.parametrize("limit,window", [(0,1),(-1,1),(1,0),(1,float("inf")),(True,1),(1.5,1)])
def test_bad_config(limit, window):
    with pytest.raises(ValueError):
        RateLimiter(limit, window)

@pytest.mark.parametrize("cost", [0,-1,3,True,1.2])
def test_bad_cost(cost):
    with pytest.raises(ValueError):
        RateLimiter(2, 5).allow("a", 0, cost=cost)
