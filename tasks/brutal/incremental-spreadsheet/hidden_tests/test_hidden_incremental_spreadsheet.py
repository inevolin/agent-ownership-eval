import pytest
from sheet.workbook import Workbook
from sheet.parser import formula
from sheet.errors import EvalError, CycleError

def test_cutoff_and_dynamic_dependencies():
 w=Workbook()
 w.batch({"a":1,"b":10,"c":formula("choose(a, 1, b)"),"d":formula("c * 2")})
 assert w.get("d")==2
 counts=(w.evaluate_count("c"),w.evaluate_count("d"))
 w.set("b",11)
 assert w.get("d")==2
 assert (w.evaluate_count("c"),w.evaluate_count("d"))==counts
 w.set("a",2)
 assert w.get("d")==2
 assert w.evaluate_count("c")==counts[0]+1
 assert w.evaluate_count("d")==counts[1]
 w.set("a",0)
 assert w.get("d")==22
 w.set("b",12)
 assert w.get("d")==24

def test_cycles_and_errors():
 w=Workbook()
 w.batch({"a":formula("choose(b, c, 3)"),"b":0,"c":formula("a+1")})
 assert w.get("a")==3
 w.set("b",1)
 with pytest.raises(CycleError):
  w.get("a")
 w.set("b",0)
 assert w.get("a")==3
 w.set("x",formula("1 / b"))
 with pytest.raises(EvalError):
  w.get("x")
 n=w.evaluate_count("x")
 with pytest.raises(EvalError):
  w.get("x")
 assert w.evaluate_count("x")==n
 w.set("b",2)
 assert w.get("x")==0.5

def test_atomic_batch():
 w=Workbook()
 w.set("a",1)
 with pytest.raises(ValueError):
  w.batch({"a":2,"b":formula("1 +")})
 assert w.get("a")==1
 assert w.get("b") is None
 w.delete("a")
 assert w.get("a") is None

def test_nested_notifications():
 w=Workbook()
 w.set("a",0)
 log=[]
 def first(n,o,v):
  log.append(("first",v))
  if v==1:
   w.set("a",2)
 def second(n,o,v):
  log.append(("second",v))
 w.subscribe("a",first)
 unsub=w.subscribe("a",second)
 w.set("a",1)
 assert log==[("first",1),("second",1),("first",2),("second",2)]
 unsub()
 w.set("a",3)
 assert log[-1]==("first",3)

def test_arithmetic():
 w=Workbook()
 w.batch({"a":8,"b":formula("a / 2 / 2"),"c":formula("sum(a, missing, -2)"),"d":formula("ref(c)")})
 assert [w.get(x) for x in "bcd"]==[2.0,6,6]
