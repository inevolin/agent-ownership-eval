import pytest
from concurrent.futures import ThreadPoolExecutor
from txstore.store import Store
from txstore.errors import ConflictError

def test_scan_phantom_and_deletes():
    s = Store()
    a = s.begin()
    assert a.scan("user:") == []
    with s.transaction() as b:
        b.set("other",1)
    with s.transaction() as b:
        b.set("user:1",None)
    with pytest.raises(ConflictError):
        a.commit()
    c = s.begin()
    assert c.get("user:1","missing") is None
    c.delete("user:1")
    assert c.get("user:1","missing") == "missing"
    assert c.scan() == [("other",1)]
    c.commit()
    with s.transaction() as d:
        assert d.scan() == [("other",1)]

def test_disjoint_and_atomic_conflict():
    s = Store()
    a,b = s.begin(),s.begin()
    a.set("a",1)
    b.set("b",2)
    assert a.commit() and b.commit()
    c,d = s.begin(),s.begin()
    c.delete("missing")
    d.delete("missing")
    d.set("new",3)
    c.commit()
    with pytest.raises(ConflictError):
        d.commit()
    with s.transaction() as e:
        assert e.get("new") is None
    d.rollback()
    with pytest.raises(RuntimeError):
        d.get("a")
    with pytest.raises(RuntimeError):
        c.rollback()

def test_context_rollback():
    s = Store()
    with pytest.raises(ValueError):
        with s.transaction() as tx:
            tx.set("a",1)
            raise ValueError("stop")
    assert s.begin().get("a") is None

def test_concurrent_increments():
    s = Store()
    with s.transaction() as tx:
        tx.set("n",0)
    def increment(_):
        while True:
            tx = s.begin()
            value = tx.get("n")
            tx.set("n",value+1)
            try:
                tx.commit()
                return
            except ConflictError:
                continue
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(increment,range(80)))
    assert s.begin().get("n") == 80
