import pytest
from cachekit.cache import Cache
from cachekit.service import CacheService

class Clock:
    now = 0
    def __call__(self):
        return self.now

def test_custom_ttl_touch_peek():
    t = Clock()
    c = Cache(2, 10, t)
    c.set("n","a",1,ttl=3)
    c.set("n","b",2)
    t.now = 2
    assert c.touch("n","a")
    t.now = 4
    assert c.peek("n","a") == 1
    c.set("n","c",3)
    assert c.get("n","b") is None
    t.now = 5
    assert not c.touch("n","a")
    assert c.peek("n","a","gone") == "gone"

def test_peek_does_not_promote():
    t = Clock()
    c = Cache(2,10,t)
    c.set("n","a",1)
    c.set("n","b",2)
    assert c.peek("n","a") == 1
    c.set("n","c",3)
    assert c.get("n","a") is None

def test_service_and_validation():
    t = Clock()
    c = Cache(2,10,t)
    s = CacheService(c)
    assert s.get_or_load("n","a",lambda: 5,ttl=2) == 5
    with pytest.raises(ValueError):
        c.set("n","a",9,ttl=0)
    assert c.get("n","a") == 5
    t.now = 2
    assert c.get("n","a") is None
