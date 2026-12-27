import asyncio
from flow.workflow import Workflow

def test_priority():
 async def main():
  w = Workflow()
  order = []
  def make(name):
   async def action(args):
    order.append(name)
   return action
  w.add("low", make("low"))
  w.add("high", make("high"), priority=5)
  await w.run(limit=1)
  assert order == ["high", "low"]
 asyncio.run(main())
