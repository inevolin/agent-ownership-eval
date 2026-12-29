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
        self._check_retries(job)
        self.jobs[job.name] = job
        self._order.append(job.name)

    def run(self):
        for job in self.jobs.values():
            self._check_retries(job)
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

            chosen = ready[0]
            chosen_priority = self.jobs[chosen].priority
            for name in ready[1:]:
                priority = self.jobs[name].priority
                if priority > chosen_priority:
                    chosen = name
                    chosen_priority = priority

            job = self.jobs[chosen]
            blocked = any(results[dep].status != "success" for dep in job.depends)
            if chosen in self._cancelled:
                results[chosen] = Result("cancelled")
            elif blocked:
                results[chosen] = Result("skipped")
            else:
                results[chosen] = execute(
                    job, self.sleep, self.base_delay, self.max_delay
                )
            finished.add(chosen)
            pending.remove(chosen)

        return results

    @staticmethod
    def _check_retries(job):
        retries = job.retries
        if type(retries) is not int or retries < 0:
            raise ValueError("retries must be a nonnegative integer")
