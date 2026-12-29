from .graph import validate
from .models import Result
from .retry import execute


def _valid_retries(retries):
    return not isinstance(retries, bool) and isinstance(retries, int) and retries >= 0


class Scheduler:
    def __init__(self, sleep=None, base_delay=1, max_delay=8):
        if sleep is None:
            import time
            sleep = time.sleep
        self.jobs = {}
        self.order = []
        self.sleep = sleep
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.cancelled = set()

    def add(self, job):
        if job.name in self.jobs:
            raise ValueError("Duplicate job")
        if not _valid_retries(job.retries):
            raise ValueError("retries must be a nonnegative integer")
        self.jobs[job.name] = job
        self.order.append(job.name)

    def cancel(self, name):
        if name not in self.jobs:
            raise ValueError("Unknown job")
        self.cancelled.add(name)

    def clear_cancelled(self):
        self.cancelled.clear()

    def run(self):
        validate(self.jobs)
        results = {}
        pending = list(self.order)
        while pending:
            ready = [
                name for name in pending
                if all(dep in results for dep in self.jobs[name].depends)
            ]
            chosen = max(ready, key=lambda name: self.jobs[name].priority)
            pending.remove(chosen)
            job = self.jobs[chosen]
            if chosen in self.cancelled:
                results[chosen] = Result("cancelled", attempts=0)
            elif any(results[dep].status != "success" for dep in job.depends):
                results[chosen] = Result("skipped", attempts=0)
            else:
                results[chosen] = execute(
                    job, self.sleep, self.base_delay, self.max_delay
                )
        return results
