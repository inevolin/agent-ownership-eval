from .registry import Registry
from .graph import validate
from .scheduler import Scheduler

class Workflow(Registry):
    async def run(self, limit=2):
        if self.current is not None:
            raise RuntimeError("Workflow is already running")
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("Invalid limit")
        validate(self.tasks)
        scheduler = Scheduler(self.tasks, limit)
        self.current = scheduler
        try:
            return await scheduler.run()
        finally:
            self.current = None
