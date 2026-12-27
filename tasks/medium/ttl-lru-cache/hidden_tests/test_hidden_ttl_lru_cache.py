import pytest
from cachekit.cache import Cache
from cachekit.service import CacheService

class Clock:
    now = 0
    def __call__(self):
        return self.now

def test_namespaces_and_none():
    clock = Clock()
    c = Cache(5, 10, clock)
    c.set("users", "x", None)
    c.set("users/1", "x", 2)
    c.set("users2", "x", 3)
    s = CacheService(c)
    assert s.get_or_load("users","x",lambda: pytest.fail("unexpected load")) is None
    assert c.invalidate("users") == 2
    assert len(c) == 1
    assert c.get("users2","x") == 3

def test_purge_before_eviction():
    clock = Clock()
    c = Cache(3, 10, clock)
    c.set("n","a",1)
    clock.now = 2
    c.set("n","b",2)
    c.set("n","c",3)
    c.get("n","a")
    clock.now = 10
    c.set("n","d",4)
    assert len(c) == 3
    assert c.get("n","b") == 2
    c.set("n","b",20)
    clock.now = 19
    assert c.get("n","b") == 20
    assert c.invalidate("n") == 2

def test_loader_failure():
    c = Cache(1, 5, Clock())
    def fail():
        raise RuntimeError("load failed")
    with pytest.raises(RuntimeError):
        CacheService(c).get_or_load("n","k",fail)
    assert len(c) == 0

@pytest.mark.parametrize("capacity,ttl",[(0,1),(1,0),(-1,2),(True,1)])
def test_invalid_config(capacity,ttl):
    with pytest.raises(ValueError):
        Cache(capacity,ttl,Clock())
