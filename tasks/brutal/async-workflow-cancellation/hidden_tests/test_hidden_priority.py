import asyncio
import pytest
from flow.workflow import Workflow

def test_inherited_priority_and_cancelled_dependent():
 async def main():
  w=Workflow()
  order=[]
  def make(n):
   async def f(args):
    order.append(n)
    if n=="first":
     w.cancel("cancel_high")
     w.set_priority("change",20)
   return f
  w.add("first",make("first"),priority=100)
  w.add("normal",make("normal"),priority=1)
  w.add("base",make("base"))
  w.add("middle",make("middle"),deps=("base",))
  w.add("end",make("end"),deps=("middle",),priority=10)
  w.add("cancelled_base",make("cancelled_base"))
  w.add("cancel_high",make("cancel_high"),deps=("cancelled_base",),priority=50)
  w.add("change",make("change"))
  await w.run(limit=1)
  assert order == ["first","change","base","middle","end","normal","cancelled_base"]
 asyncio.run(main())

def test_shared_exclusive_atomic():
 async def main():
  w=Workflow()
  both=asyncio.Event()
  started=[]
  async def reader(args):
   started.append("r")
   if started.count("r")==2:
    both.set()
   await both.wait()
  async def writer(args):
   assert both.is_set()
   started.append("w")
  w.add("r1",reader,shared=("db",))
  w.add("r2",reader,shared=("db",))
  w.add("w",writer,resources=("db",))
  r=await asyncio.wait_for(w.run(limit=3),1)
  assert all(x["status"]=="success" for x in r.values())
  assert started==["r","r","w"]
  with pytest.raises(ValueError):
   w.add("bad",writer,resources=("db",),shared=("db",))
  with pytest.raises(ValueError):
   w.add("bad2",writer,priority=True)
  with pytest.raises(RuntimeError):
   w.set_priority("r1",1)
 asyncio.run(main())
