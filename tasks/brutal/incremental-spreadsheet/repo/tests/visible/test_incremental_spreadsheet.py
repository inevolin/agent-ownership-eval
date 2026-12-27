from sheet.workbook import Workbook
from sheet.parser import formula

def test_lazy_conditional():
 w=Workbook()
 w.set("a",formula("choose(1, 2, missing + 1)"))
 assert w.get("a")==2

def test_batch_notification():
 w=Workbook()
 w.set("a",1)
 w.set("b",1)
 w.set("total",formula("a+b"))
 seen=[]
 w.subscribe("total",lambda n,o,v:seen.append((o,v)))
 w.batch({"a":2,"b":3})
 assert seen==[(2,5)]
