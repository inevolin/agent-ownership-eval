import copy
import pytest
from replica.replica import Replica
from replica.errors import ConflictError

def test_concurrent_resets_and_deltas():
 a=Replica("a")
 b=Replica("b")
 a.add("x",10)
 b.sync(a)
 a.reset("x",3)
 b.add("x",4)
 b.reset("y",1)
 b.reset("x",7)
 a.sync(b)
 b.sync(a)
 assert a.stock("x")==b.stock("x")==7
 assert a.export()==b.export()

 c=Replica("c")
 d=Replica("d")
 c.add("x",2)
 c.reset("x",5)
 d.sync(c)
 c.reset("x",8)
 d.add("x",3)
 c.sync(d)
 d.sync(c)
 assert c.stock("x")==d.stock("x")==11

def test_tie_and_order_independence():
 a=Replica("a")
 z=Replica("z")
 e1=a.reset("x",1)
 e2=z.reset("x",2)
 for events in ([e1,e2],[e2,e1],[e2,e1,e2]):
  r=Replica("r")
  r.receive(events)
  assert r.stock("x")==2

def test_atomic_conflicts():
 a=Replica("a")
 e=a.add("x",1)
 r=Replica("r")
 r.receive([e])
 f=a.add("x",2)
 bad=copy.deepcopy(e)
 bad["amount"]=9
 with pytest.raises(ConflictError):
  r.receive([f,bad])
 assert r.stock("x")==1
 invalid=copy.deepcopy(f)
 invalid["amount"]=True
 with pytest.raises(ValueError):
  r.receive([f,invalid])
 assert r.stock("x")==1

def test_copies_and_restored_node():
 a=Replica("a")
 e=a.add("x",3)
 e["amount"]=100
 exported=a.export()
 exported[0]["amount"]=200
 assert a.stock("x")==3
 restored=Replica("a")
 restored.sync(a)
 restored.add("x",2)
 assert restored.stock("x")==5
 assert len(restored.export())==2

def test_concurrent_negative_and_transfer():
 a=Replica("a")
 b=Replica("b")
 a.add("x",3)
 b.sync(a)
 a.remove("x",3)
 b.transfer("x","y",2)
 a.sync(b)
 assert a.stock("x")==-2
 assert a.stock("y")==2
 with pytest.raises(ValueError):
  a.remove("x",1)
