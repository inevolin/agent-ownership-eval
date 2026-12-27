import pytest
from txstore.store import Store
from txstore.errors import ConflictError

def test_nested_savepoints():
    s = Store()
    tx = s.begin()
    tx.set("a",1)
    tx.savepoint("one")
    tx.set("a",2)
    tx.savepoint("two")
    tx.delete("a")
    tx.rollback_to("one")
    assert tx.get("a") == 1
    with pytest.raises(KeyError):
        tx.rollback_to("two")
    tx.set("b",3)
    tx.rollback_to("one")
    assert tx.get("b") is None
    tx.set("c",4)
    tx.release("one")
    with pytest.raises(KeyError):
        tx.release("one")
    tx.commit()
    assert s.begin().scan() == [("a",1),("c",4)]
    with pytest.raises(RuntimeError):
        tx.savepoint("late")

def test_reads_survive_rollback():
    s = Store()
    tx = s.begin()
    tx.savepoint("s")
    tx.scan("p:")
    tx.rollback_to("s")
    with s.transaction() as other:
        other.set("p:1",1)
    with pytest.raises(ConflictError):
        tx.commit()

@pytest.mark.parametrize("name",["",None,1])
def test_invalid_names(name):
    with pytest.raises(ValueError):
        Store().begin().savepoint(name)
