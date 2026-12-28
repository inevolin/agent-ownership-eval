"""Priority-aware dependency scheduler with bounded retries.

Each Scheduler.run() validates the full graph before invoking any job, then
repeatedly selects the ready job with the highest priority. Ties are broken
by insertion order (the order of successful add() calls). A previous run's
results are never reused.
"""

import time

from .graph import validate
from .models import Job, Result, validate_job_fields
from .retry import execute


class Scheduler:
    """Collect jobs and run them in dependency and priority order."""

    def __init__(self, sleep=time.sleep, base_delay=1, max_delay=8):
        """Create a scheduler.

        sleep is called before each retry with the computed backoff delay.
        Tests pass a fake sleep so no real time passes. base_delay and
        max_delay must be nonnegative finite numbers; the delay before retry
        k (1-based) is min(base_delay * 2 ** (k - 1), max_delay).
        """
        if not callable(sleep):
            raise ValueError("sleep must be callable")
        self.base_delay = _validate_delay(base_delay, "base_delay")
        self.max_delay = _validate_delay(max_delay, "max_delay")
        self.sleep = sleep
        # Insertion-ordered map from job name to Job.
        self.jobs = {}
        # Names cancelled for this run (if not yet started) and later runs.
        self.cancelled = set()

    def add(self, job):
        """Register a job. Duplicate names raise ValueError.

        Dependencies are not required to exist yet; the whole graph is
        checked when run() starts so jobs may be added in any order.
        """
        if not isinstance(job, Job):
            raise ValueError("add() expects a Job")
        # Re-check fields in case a job was mutated after construction.
        validate_job_fields(job.name, job.run, job.depends, job.retries, job.priority)
        if job.name in self.jobs:
            raise ValueError("Duplicate job")
        self.jobs[job.name] = job

    def cancel(self, name):
        """Mark a job cancelled until clear_cancelled().

        Unknown names raise ValueError. A job that has not started in the
        current run is cancelled when it is selected. A job that is already
        running is not interrupted; its result stays the actual execution
        result. The mark still applies to later runs.
        """
        if name not in self.jobs:
            raise ValueError("Unknown job: " + str(name))
        self.cancelled.add(name)

    def clear_cancelled(self):
        """Remove every cancellation mark, including ones set during a run."""
        self.cancelled.clear()

    def run(self):
        """Validate, then execute or skip every job.

        Returns a dict of name -> Result in the order jobs completed or were
        skipped. Unknown dependencies and cycles raise ValueError before any
        job runs. A job is skipped, without calling run, when any dependency
        failed, was skipped, or was cancelled. Skipped and cancelled jobs are
        recorded when they are the highest-priority pending job whose
        dependencies are all finished. A cancelled job is recorded as
        cancelled even if a dependency failed, and is not invoked.
        """
        # Fresh results every call. Do not consult anything stored previously.
        # Normalize dependencies before validation so a one-shot iterable cannot
        # be consumed by the cycle check and then look empty during execution.
        for job in self.jobs.values():
            job.depends = validate_job_fields(
                job.name, job.run, job.depends, job.retries, job.priority
            )
        validate(self.jobs)
        results = {}
        finished = set()
        # Copy names so later add() calls cannot change this run's graph,
        # and so removal does not disturb the original insertion order used
        # to build the ready list.
        pending = list(self.jobs)

        while pending:
            ready = [
                name
                for name in pending
                if all(dep in finished for dep in self.jobs[name].depends)
            ]
            # validate() already rejected cycles; this is a defensive guard.
            if not ready:
                raise ValueError("Dependency cycle")
            # ready is in insertion order. max() keeps the first maximum when
            # priorities tie, which is the earliest inserted job.
            chosen = max(ready, key=lambda name: self.jobs[name].priority)
            pending.remove(chosen)
            job = self.jobs[chosen]
            # Cancellation is checked at selection time so a job that cancels
            # itself while running still keeps its real result. Cancelled jobs
            # are not skipped even when a dependency failed.
            if chosen in self.cancelled:
                results[chosen] = Result(
                    status="cancelled", attempts=0, value=None, error=None
                )
            elif _blocked_by_dependency(job, results):
                # Never invoke run. attempts stays 0 because the job did not start.
                results[chosen] = Result(
                    status="skipped", attempts=0, value=None, error=None
                )
            else:
                results[chosen] = execute(
                    job, self.sleep, self.base_delay, self.max_delay
                )
            finished.add(chosen)
        return results


def _blocked_by_dependency(job, results) -> bool:
    """True when any dependency failed or was skipped in this run."""
    for dep in job.depends:
        status = results[dep].status
        if status != "success":
            return True
    return False


def _validate_delay(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a nonnegative finite number")
    if isinstance(value, float) and value != value:  # NaN
        raise ValueError(f"{label} must be a nonnegative finite number")
    if value < 0 or value == float("inf"):
        raise ValueError(f"{label} must be a nonnegative finite number")
    return value
