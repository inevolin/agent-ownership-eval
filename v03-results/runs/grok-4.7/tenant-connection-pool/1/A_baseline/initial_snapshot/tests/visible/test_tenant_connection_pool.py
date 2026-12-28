import pytest
from pooling.pool import Pool
from pooling.session import Session

def test_atomic_acquisition():
    p = Pool(2, {"a":2,"b":2})
    lease = p.acquire("a",1)
    with pytest.raises(TimeoutError):
        p.acquire("b",2,timeout=0)
    assert p.stats()["available"] == 1
    lease.release()
    assert p.stats()["available"] == 2

def test_session_releases_on_error():
    p = Pool(1,{"a":1})
    def fail(_):
        raise ValueError("bad")
    with pytest.raises(ValueError):
        Session(p).run("a",1,fail)
    assert p.stats()["available"] == 1
