import pytest
from cache.backend import Backend
from cache.service import Service

def setup():
    b = Backend()
    now = [0]
    return b, now, Service(b, lambda: now[0])

def test_negative_and_falsy_values():
    b, now, s = setup()
    for i, value in enumerate([None, False, 0, [], {}]):
        key = str(i)
        s.put("t", key, value)
        assert s.get("t", key) == value
        count = b.reads
        assert s.get("t", key) == value
        assert b.reads == count
    for _ in range(2):
        with pytest.raises(KeyError):
            s.get("t", "missing")
    count = b.reads
    with pytest.raises(KeyError):
        s.get("t", "missing")
    assert b.reads == count

def test_expiry_and_copies():
    b, now, s = setup()
    s.put("t", "a", [1])
    x = s.get("t", "a", ttl=5)
    x.append(2)
    assert s.get("t", "a") == [1]
    s.layers.l1.clear()
    now[0] = 4
    assert s.get("t", "a") == [1]
    b.write("t", "a", [3])
    now[0] = 5
    assert s.get("t", "a") == [3]
    with pytest.raises(ValueError):
        s.get("t", "a", ttl=0)

def test_transitive_views_and_isolation():
    b, now, s = setup()
    s.put("t", "a", 1)
    s.put("u", "a", 9)
    s.define_view("t", "z", [("record", "a")])
    s.define_view("t", "a", [("view", "z")])
    s.define_view("t", "b", [("view", "a")])
    assert s.view("t", "b") == [[[1]]]
    assert s.get("u", "a") == 9
    s.put("t", "a", 2)
    assert s.view("t", "b") == [[[2]]]
    assert s.get("u", "a") == 9

def test_reverse_definition_order():
    b, now, s = setup()
    s.put("t", "a", 1)
    s.define_view("t", "base", [("record", "a")])
    s.define_view("t", "middle", [("view", "base")])
    s.define_view("t", "top", [("view", "middle")])
    s.graph.views = dict(reversed(list(s.graph.views.items())))
    assert s.view("t", "top") == [[[1]]]
    s.delete("t", "a")
    assert s.view("t", "top") == [[[None]]]

def test_consistent_view_retry():
    b, now, s = setup()
    s.put("t", "a", 1)
    s.put("t", "b", 1)
    s.define_view("t", "v", [("record", "a"), ("record", "b")])
    s.get("t", "a")
    def change():
        s.put("t", "a", 2)
        s.put("t", "b", 2)
    b.hook = change
    assert s.view("t", "v") == [2, 2]
    assert s.view("t", "v") == [2, 2]

def test_events_and_clear():
    b, now, s = setup()
    s.put("t", "a", 1)
    s.get("t", "a")
    b.write("t", "a", 2)
    assert s.invalidate("t", "record", "a", 3)
    assert s.get("t", "a") == 2
    b.write("t", "a", 3)
    assert not s.invalidate("t", "record", "a", 2)
    assert not s.invalidate("t", "record", "a", 3)
    assert s.get("t", "a") == 2
    s.clear("t")
    b.hook = lambda: s.clear("t")
    assert s.get("t", "a") == 3
    b.write("t", "a", 4)
    assert s.get("t", "a") == 4
