import copy
import pytest
from replica.replica import Replica

def test_recursive_concurrent_undo():
 a = Replica("a")
 e = a.add("x", 5)
 t = a.transfer("x", "y", 2)
 b = Replica("b")
 b.sync(a)
 u1 = a.undo(t["id"])
 u2 = b.undo(t["id"])
 a.sync(b)
 assert (a.stock("x"), a.stock("y")) == (5, 0)
 a.undo(u1["id"])
 assert (a.stock("x"), a.stock("y")) == (5, 0)
 a.undo(u2["id"])
 assert (a.stock("x"), a.stock("y")) == (3, 2)
 a.undo(e["id"])
 assert a.stock("x") == -2

def test_out_of_order_and_atomic_cycles():
 a = Replica("a")
 e = a.add("x", 4)
 u = a.undo(e["id"])
 b = Replica("b")
 b.receive([u])
 assert b.stock("x") == 0
 b.receive([e])
 assert b.stock("x") == 0
 c = Replica("c")
 x = c.add("z", 1)
 y = c.undo(x["id"])
 z = c.undo(y["id"])
 bad = copy.deepcopy(y)
 bad["id"] = "c:4"
 bad["counter"] = 4
 bad["ref"] = "c:5"
 bad2 = copy.deepcopy(bad)
 bad2["id"] = "c:5"
 bad2["counter"] = 5
 bad2["ref"] = "c:4"
 before = c.export()
 with pytest.raises(ValueError):
  c.receive([bad, bad2])
 assert c.export() == before
 reset = c.reset("z", 2)
 with pytest.raises(ValueError):
  c.undo(reset["id"])
 with pytest.raises(KeyError):
  c.undo("missing:1")
 c.undo(x["id"])
 assert c.stock("z") == 2
