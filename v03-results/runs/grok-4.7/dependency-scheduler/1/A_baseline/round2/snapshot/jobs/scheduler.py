import time
from .graph import validate
from .models import Result
from .retry import execute


class Scheduler:
    def __init__(self, sleep=time.sleep, base_delay=1, max_delay=8):
        self.jobs = {}
        self.order = []
        self.sleep = sleep
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.cancelled = set()

    def add(self, job):
        if job.name in self.jobs:
            raise ValueError("Duplicate job")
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
            finished = set(results)
            ready = [
                name for name in pending
                if all(dep in finished for dep in self.jobs[name].depends)
            ]
            selected = max(
                ready,
                key=lambda name: (self.jobs[name].priority, -self.order.index(name)),
            )
            job = self.jobs[selected]
            # A job already executing is not re-checked; cancel only applies
            # before start. Cancellation wins over a failed dependency.
            if selected in self.cancelled:
                results[selected] = Result("cancelled", attempts=0)
            elif any(results[dep].status != "success" for dep in job.depends):
                results[selected] = Result("skipped")
            else:
                results[selected] = execute(
                    job, self.sleep, self.base_delay, self.max_delay
                )
            pending.remove(selected)
        return results
