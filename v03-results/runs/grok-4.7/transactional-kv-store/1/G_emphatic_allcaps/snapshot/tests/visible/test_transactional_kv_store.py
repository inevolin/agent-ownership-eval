import pytest
from txstore.store import Store
from txstore.errors import ConflictError

def test_snapshot_isolation():
    s = Store()
    with s.transaction() as tx:
        tx.set("a",1)
    first = s.begin()
    with s.transaction() as tx:
        tx.set("a",2)
    assert first.get("a") == 1

def test_write_skew():
    s = Store()
    a, b = s.begin(), s.begin()
    a.get("x")
    b.get("y")
    a.set("y",1)
    b.set("x",1)
    assert a.commit()
    with pytest.raises(ConflictError):
        b.commit()
