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
        self._order = []
        self._cancelled = set()

    def cancel(self, name):
        if name not in self.jobs:
            raise ValueError("Unknown job")
        self._cancelled.add(name)

    def clear_cancelled(self):
        self._cancelled.clear()

    def add(self, job):
        if job.name in self.jobs:
            raise ValueError("Duplicate job")
        if isinstance(job.retries, bool) or not isinstance(job.retries, int) or job.retries < 0:
            raise ValueError("retries must be a nonnegative integer")
        self.jobs[job.name] = job
        self._order.append(job.name)

    def run(self):
        validate(self.jobs)
        results = {}
        finished = set()
        pending = list(self._order)
        while pending:
            ready = [
                name for name in pending
                if all(dep in finished for dep in self.jobs[name].depends)
            ]
            if not ready:
                raise ValueError("Dependency cycle")
            ready.sort(key=lambda name: -self.jobs[name].priority)
            name = ready[0]
            job = self.jobs[name]
            if name in self._cancelled:
                results[name] = Result("cancelled", attempts=0)
            elif any(results[dep].status != "success" for dep in job.depends):
                results[name] = Result("skipped")
            else:
                results[name] = execute(job, self.sleep, self.base_delay, self.max_delay)
            finished.add(name)
            pending.remove(name)
        return results
