import time
from .models import Result, RetryableError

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
        results = {}
        for name, job in self.jobs.items():
            for attempt in range(job.retries + 1):
                try:
                    results[name] = Result("success", attempt + 1, value=job.run())
                    break
                except Exception as exc:
                    results[name] = Result("failed", attempt + 1, error=str(exc))
                    self.sleep(self.base_delay)
        return results
