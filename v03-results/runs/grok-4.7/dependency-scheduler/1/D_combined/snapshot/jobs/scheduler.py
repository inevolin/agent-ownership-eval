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

    def add(self, job):
        if job.name in self.jobs:
            raise ValueError("Duplicate job")
        if isinstance(job.retries, bool) or not isinstance(job.retries, int) or job.retries < 0:
            raise ValueError("retries must be a nonnegative integer")
        self.jobs[job.name] = job

    def run(self):
        validate(self.jobs)
        results = {}
        finished = set()
        pending = list(self.jobs)
        while pending:
            ready = [
                name for name in pending
                if all(dep in finished for dep in self.jobs[name].depends)
            ]
            if not ready:
                raise ValueError("Dependency cycle")
            # ready is insertion order; max keeps the first maximum on ties.
            chosen = max(ready, key=lambda name: self.jobs[name].priority)
            pending.remove(chosen)
            job = self.jobs[chosen]
            if any(results[dep].status != "success" for dep in job.depends):
                results[chosen] = Result("skipped")
            else:
                results[chosen] = execute(job, self.sleep, self.base_delay, self.max_delay)
            finished.add(chosen)
        return results
