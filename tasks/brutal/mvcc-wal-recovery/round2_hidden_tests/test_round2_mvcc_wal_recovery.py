import pytest
from mvcc.db import Database
from mvcc.wal import Wal
from mvcc.errors import ConflictError

def put(db,k,v,e=None):
 t=db.begin()
 t.put(k,v,e)
 t.commit()

def test_restore_history():
 wal=Wal()
 db=Database(wal)
 put(db,"a","1","x")
 put(db,"b","2","y")
 db.checkpoint()
 t=db.begin()
 t.delete("a")
 t.put("b","3","x")
 t.commit()
 db=Database(wal)
 db.checkpoint()
 reader=db.begin()
 reader.by_email("x")
 db.restore_to(1)
 assert db.begin().get("a")=="1"
 assert db.begin().get("b") is None
 with pytest.raises(ConflictError):
  reader.commit()
 db=Database(wal)
 assert db.begin().by_email("x")=="a"
 db.restore_to(3)
 assert db.begin().get("b")=="3"
 db.restore_to(0)
 assert Database(wal).begin().get("a") is None

@pytest.mark.parametrize("seq",[-1,2,"1",True])
def test_invalid_restore(seq):
 db=Database()
 put(db,"a","1")
 with pytest.raises(ValueError):
  db.restore_to(seq)
