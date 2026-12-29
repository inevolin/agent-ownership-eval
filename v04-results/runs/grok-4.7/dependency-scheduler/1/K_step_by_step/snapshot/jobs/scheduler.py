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
        self.jobs[job.name] = job

    def run(self):
        validate(self.jobs)
        results = {}
        pending = list(self.jobs)
        while pending:
            ready = [
                name for name in pending
                if all(dep in results for dep in self.jobs[name].depends)
            ]
            # Highest priority, then earliest insertion (pending stays in insertion order).
            name = max(ready, key=lambda n: (self.jobs[n].priority, -pending.index(n)))
            pending.remove(name)
            job = self.jobs[name]
            if any(results[dep].status != "success" for dep in job.depends):
                results[name] = Result("skipped")
            else:
                results[name] = execute(
                    job, self.sleep, self.base_delay, self.max_delay
                )
        return results
