import asyncio
from flow.workflow import Workflow

def test_timeout_retry_and_fallback():
 async def main():
  w=Workflow()
  cleaned=[]
  async def slow(args):
   try:
    await asyncio.sleep(10)
   finally:
    await asyncio.sleep(0)
    cleaned.append(1)
  async def recover(args):
   assert len(cleaned)==2
   return [args["a"],args["b"]]
  async def skipped(args): return 1
  w.add("recover",recover,deps=("a","b"),resources=("r",),fallback=True)
  w.add("a",slow,resources=("r",),retries=1,timeout=0.01)
  w.add("b",skipped,deps=("a",))
  r=await asyncio.wait_for(w.run(),1)
  assert r["a"]["status"]=="failed"
  assert r["a"]["attempts"]==2
  assert r["b"]["status"]=="skipped"
  assert r["recover"]["result"]==[None,None]
 asyncio.run(main())

def test_timeout_then_success():
 async def main():
  w=Workflow()
  n=[0]
  async def a(args):
   n[0]+=1
   if n[0]==1:
    await asyncio.sleep(10)
   return 7
  w.add("a",a,retries=1,timeout=0.01)
  r=await w.run()
  assert r["a"]=={"status":"success","result":7,"attempts":2}
 asyncio.run(main())
