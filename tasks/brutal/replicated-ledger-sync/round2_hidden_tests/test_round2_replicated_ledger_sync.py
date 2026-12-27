import copy
import pytest
from replica.replica import Replica
from replica.errors import ConflictError

def test_compaction():
 a=Replica("a")
 e=a.add("x",5)
 a.transfer("x","y",2)
 a.reset("x",1)
 a.compact()
 assert a.history_size()==2
 old=Replica("b")
 old.sync(a)
 a.reset("y",0)
 a.compact()
 assert a.history_size()==2
 b=Replica("c")
 b.receive([e])
 b.sync(a)
 a.sync(b)
 assert a.stock("x")==b.stock("x")==1
 assert a.stock("y")==b.stock("y")==0
 bad=copy.deepcopy(e)
 bad["amount"]=99
 with pytest.raises(ConflictError):
  a.receive([bad])
 restored=Replica("a")
 restored.sync(a)
 restored.add("x",4)
 assert restored.stock("x")==5
 assert len({e["id"] for e in restored.export()})==len(restored.export())
