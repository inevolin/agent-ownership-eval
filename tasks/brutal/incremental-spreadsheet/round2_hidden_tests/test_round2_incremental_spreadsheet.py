import pytest
from sheet.workbook import Workbook
from sheet.parser import formula

def test_transactions():
 w=Workbook()
 w.set("a",1)
 w.set("b",formula("a*2"))
 seen=[]
 w.subscribe("b",lambda n,o,v:seen.append((o,v)))
 with w.transaction():
  w.set("a",2)
  assert w.get("b")==4
  try:
   with w.transaction():
    w.set("a",9)
    raise RuntimeError()
  except RuntimeError:
   pass
  assert w.get("b")==4
  w.set("a",3)
  assert seen==[]
 assert seen==[(2,6)]
 with pytest.raises(RuntimeError):
  with w.transaction():
   w.delete("a")
   assert w.get("a") is None
   raise RuntimeError()
 assert w.get("b")==6
 assert seen==[(2,6)]
 with w.transaction():
  w.set("a",4)
  w.set("a",3)
 assert seen==[(2,6)]
