import asyncio
import pytest
from flow.workflow import Workflow

def test_atomic_resources_and_backfill():
 async def main():
  w=Workflow()
  gate=asyncio.Event()
  order=[]
  async def first(args):
   order.append("first")
   await gate.wait()
  async def blocked(args):
   order.append("blocked")
  async def other(args):
   order.append("other")
   gate.set()
  w.add("first",first,resources=("b",))
  w.add("blocked",blocked,resources=("a","b"))
  w.add("other",other,resources=("a",))
  r=await asyncio.wait_for(w.run(limit=3),1)
  assert order[:2]==["first","other"]
  assert all(x["status"]=="success" for x in r.values())
 asyncio.run(main())

def test_reverse_failure_propagation():
 async def main():
  w=Workflow()
  async def fail(args): raise ValueError("bad")
  async def ok(args): return 1
  w.add("c",ok,deps=("b",))
  w.add("b",ok,deps=("a",))
  w.add("a",fail,retries=2)
  r=await w.run()
  assert r["a"]=={"status":"failed","result":None,"attempts":3}
  assert r["b"]["status"]==r["c"]["status"]=="skipped"
  assert r["c"]["attempts"]==0
 asyncio.run(main())

def test_retry_releases_resources():
 async def main():
  w=Workflow()
  events=[]
  async def a(args):
   events.append("a")
   if events.count("a")==1:
    raise ValueError()
   return 4
  async def b(args):
   events.append("b")
   return 5
  w.add("a",a,resources=("r",),retries=1)
  w.add("b",b,resources=("r",))
  r=await w.run(limit=1)
  assert events.count("a")==2 and events.count("b")==1
  assert r["a"]["attempts"]==2
 asyncio.run(main())

def test_cancel_pending_and_running():
 async def main():
  w=Workflow()
  started=asyncio.Event()
  async def a(args):
   started.set()
   await asyncio.Event().wait()
  async def b(args): return 1
  w.add("b2",b,deps=("b1",))
  w.add("b1",b,deps=("a",))
  w.add("a",a,resources=("r",))
  runner=asyncio.create_task(w.run())
  await started.wait()
  with pytest.raises(RuntimeError):
   w.add("x",b)
  with pytest.raises(RuntimeError):
   await w.run()
  assert w.cancel("a")
  r=await asyncio.wait_for(runner,1)
  assert r["a"]["status"]=="cancelled"
  assert r["b2"]["status"]=="skipped"
  with pytest.raises(RuntimeError):
   w.cancel("a")
 asyncio.run(main())

def test_validation_and_concurrency():
 async def main():
  w=Workflow()
  active=0
  peak=0
  async def a(args):
   nonlocal active,peak
   active+=1
   peak=max(peak,active)
   await asyncio.sleep(0)
   active-=1
   return 0
  for i in range(6):
   w.add(str(i),a)
  r=await w.run(limit=2)
  assert peak==2
  assert all(v["status"]=="success" for v in r.values())
  bad=Workflow()
  bad.add("a",a,deps=("b",))
  bad.add("b",a,deps=("a",))
  with pytest.raises(ValueError):
   await bad.run()
 asyncio.run(main())
