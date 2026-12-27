from ratelimit.limiter import RateLimiter
from ratelimit.service import Service

def test_boundary_burst():
    limiter = RateLimiter(2, 10)
    assert limiter.allow("a", 9)
    assert limiter.allow("a", 9.5)
    assert not limiter.allow("a", 10)
    assert limiter.allow("a", 19)

def test_service():
    service = Service(RateLimiter(2, 10))
    result = service.handle("a", 0)
    assert result["allowed"] is True
    assert result["remaining"] == 1
