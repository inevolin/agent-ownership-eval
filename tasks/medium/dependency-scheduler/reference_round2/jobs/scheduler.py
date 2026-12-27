import time
from .models import Result
from .graph import validate
from .retry import execute

class Scheduler:
    def __init__(self, sleep=time.sleep, base_delay=1, max_delay=8):
        self.jobs = {}
        self.cancelled = set()
        self.sleep = sleep
        self.base_delay = base_delay
        self.max_delay = max_delay

    def add(self, job):
        if job.name in self.jobs:
            raise ValueError("Duplicate job")
        if isinstance(job.retries, bool) or not isinstance(job.retries, int) or job.retries < 0:
            raise ValueError("Invalid retries")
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
        order = {name: i for i, name in enumerate(self.jobs)}
        while len(results) < len(self.jobs):
            ready = [job for name, job in self.jobs.items()
                     if name not in results and all(dep in results for dep in job.depends)]
            job = min(ready, key=lambda j: (-j.priority, order[j.name]))
            if job.name in self.cancelled:
                results[job.name] = Result("cancelled")
            elif any(results[dep].status != "success" for dep in job.depends):
                results[job.name] = Result("skipped")
            else:
                results[job.name] = execute(job, self.sleep, self.base_delay, self.max_delay)
        return results
