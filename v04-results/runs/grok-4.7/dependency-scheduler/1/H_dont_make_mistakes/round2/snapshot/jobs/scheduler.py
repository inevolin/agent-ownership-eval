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

    def add(self, job):
        if job.name in self.jobs:
            raise ValueError("Duplicate job")
        self.jobs[job.name] = job
        self._order.append(job.name)

    def cancel(self, name):
        if name not in self.jobs:
            raise ValueError("Unknown job: " + str(name))
        self._cancelled.add(name)

    def clear_cancelled(self):
        self._cancelled.clear()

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
            # max() keeps the first maximum, which is insertion order.
            chosen = max(ready, key=lambda name: self.jobs[name].priority)
            pending.remove(chosen)
            job = self.jobs[chosen]
            # Cancellation is checked only when the job is selected, so a job
            # that cancels itself while running still keeps its real result.
            if chosen in self._cancelled:
                results[chosen] = Result("cancelled")
            elif any(results[dep].status != "success" for dep in job.depends):
                results[chosen] = Result("skipped")
            else:
                results[chosen] = execute(
                    job, self.sleep, self.base_delay, self.max_delay
                )
            finished.add(chosen)
        return results
