import asyncio
from flow.workflow import Workflow

def test_cancel_caller_cleans_up():
 async def main():
  w=Workflow()
  started=asyncio.Event()
  cleaned=[]
  async def action(args):
   started.set()
   try:
    await asyncio.Event().wait()
   finally:
    await asyncio.sleep(0)
    cleaned.append(True)
  w.add("a",action,resources=("db",))
  runner=asyncio.create_task(w.run())
  await started.wait()
  runner.cancel()
  try:
   await runner
  except asyncio.CancelledError:
   pass
  assert cleaned == [True]
 asyncio.run(main())

def test_success():
 async def main():
  w=Workflow()
  async def a(args): return 2
  async def b(args): return args["a"]+1
  w.add("a",a)
  w.add("b",b,deps=("a",))
  r=await w.run()
  assert r["b"]["result"]==3
 asyncio.run(main())
