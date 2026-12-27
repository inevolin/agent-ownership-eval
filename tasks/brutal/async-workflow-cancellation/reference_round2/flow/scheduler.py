import asyncio
from .model import State
from .resources import Resources
from .propagation import propagate, TERMINAL
from .execution import execute

class Scheduler:
    def __init__(self, tasks, limit):
        self.tasks = tasks
        self.states = {name: State() for name in tasks}
        self.resources = Resources(limit)
        self.running = {}
        self.released = set()
        self.cancelled = set()

    def release(self, name):
        if name not in self.released:
            self.resources.release(self.tasks[name].resources, owner=name)
            self.released.add(name)

    def set_priority(self, name, priority):
        if name not in self.tasks:
            raise KeyError(name)
        if isinstance(priority, bool) or not isinstance(priority, int):
            raise ValueError("Invalid priority")
        if self.states[name].status != "pending":
            return False
        self.tasks[name].priority = priority
        return True

    def cancel(self, name):
        if name not in self.states:
            raise KeyError(name)
        state = self.states[name]
        if state.status in TERMINAL:
            return False
        if name in self.running:
            self.cancelled.add(name)
            self.running[name].cancel()
        else:
            state.status = "cancelled"
        propagate(self.tasks, self.states)
        return True

    async def run(self):
        try:
            while True:
                propagate(self.tasks, self.states)
                from .priority import effective_priorities
                priorities = effective_priorities(self.tasks, self.states)
                ordered = sorted(self.tasks.items(), key=lambda item: -priorities[item[0]])
                for name, task in ordered:
                    state = self.states[name]
                    ready = all(self.states[d].status in TERMINAL for d in task.deps) if task.fallback else all(self.states[d].status == "success" for d in task.deps)
                    if state.status == "pending" and ready:
                        if self.resources.acquire(task.resources, task.shared, owner=name):
                            state.status = "running"
                            self.released.discard(name)
                            self.running[name] = asyncio.create_task(execute(task, state, self.states))
                if not self.running:
                    break
                done, _ = await asyncio.wait(self.running.values(), return_when=asyncio.FIRST_COMPLETED)
                retry = False
                for name, future in list(self.running.items()):
                    if future not in done:
                        continue
                    del self.running[name]
                    self.release(name)
                    state = self.states[name]
                    if future.cancelled() or name in self.cancelled:
                        state.status = "cancelled"
                    elif future.exception() is not None:
                        if state.attempts <= self.tasks[name].retries:
                            state.status = "pending"
                            retry = True
                        else:
                            state.status = "failed"
                    else:
                        state.status = "success"
                        state.result = future.result()
                if retry:
                    await asyncio.sleep(0)
            return {name: state.public() for name, state in self.states.items()}
        finally:
            active = list(self.running.items())
            for name, future in active:
                future.cancel()
            if active:
                await asyncio.gather(*(f for _, f in active), return_exceptions=True)
            for name, future in active:
                self.release(name)
                self.states[name].status = "cancelled"
            self.running.clear()
