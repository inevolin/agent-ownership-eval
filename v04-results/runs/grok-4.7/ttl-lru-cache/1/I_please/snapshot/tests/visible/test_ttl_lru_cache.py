from cachekit.cache import Cache

class Clock:
    def __init__(self):
        self.now = 0
    def __call__(self):
        return self.now

def test_lru():
    c = Cache(2, 10, Clock())
    c.set("a", 1, "one")
    c.set("a", 2, "two")
    assert c.get("a", 1) == "one"
    c.set("a", 3, "three")
    assert c.get("a", 1) == "one"
    assert c.get("a", 2) is None

def test_expiry():
    clock = Clock()
    c = Cache(2, 10, clock)
    c.set("a", 1, "one")
    clock.now = 10
    assert c.get("a", 1) is None
