import time

from .graph import validate
from .models import Result
from .retry import execute


class Scheduler:
    def __init__(self, sleep=time.sleep, base_delay=1, max_delay=8):
        self.jobs = {}
        self.sleep = sleep
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.cancelled = set()

    def add(self, job):
        if job.name in self.jobs:
            raise ValueError("Duplicate job")
        self.jobs[job.name] = job

    def cancel(self, name):
        if name not in self.jobs:
            raise ValueError("Unknown job")
        self.cancelled.add(name)

    def clear_cancelled(self):
        self.cancelled.clear()

    def run(self):
        validate(self.jobs)
        results = {}
        order = list(self.jobs)
        pending = set(order)
        while pending:
            finished = set(results)
            ready = [
                name for name in order
                if name in pending and all(dep in finished for dep in self.jobs[name].depends)
            ]
            chosen = max(ready, key=lambda name: (self.jobs[name].priority, -order.index(name)))
            job = self.jobs[chosen]
            # Cancellation checked at selection time so a running job can cancel
            # itself without changing its own result, and so a cancelled job is
            # reported cancelled even when a dependency failed.
            if chosen in self.cancelled:
                results[chosen] = Result("cancelled")
            elif any(results[dep].status != "success" for dep in job.depends):
                results[chosen] = Result("skipped")
            else:
                results[chosen] = execute(job, self.sleep, self.base_delay, self.max_delay)
            pending.remove(chosen)
        return results
