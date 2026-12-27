from cache.backend import Backend
from cache.service import Service

def test_deleted_record_does_not_return():
    b = Backend()
    now = [0]
    s = Service(b, lambda: now[0])
    s.put("t", "a", {"x": 1})
    def remove():
        s.delete("t", "a")
    b.hook = remove
    s.get("t", "a")
    try:
        s.get("t", "a")
    except KeyError:
        pass
    else:
        raise AssertionError("Deleted record returned")

def test_basic_view():
    b = Backend()
    s = Service(b, lambda: 0)
    s.put("t", "a", [1])
    s.define_view("t", "v", [("record", "a")])
    assert s.view("t", "v") == [[1]]
    s.put("t", "a", [2])
    assert s.view("t", "v") == [[2]]
