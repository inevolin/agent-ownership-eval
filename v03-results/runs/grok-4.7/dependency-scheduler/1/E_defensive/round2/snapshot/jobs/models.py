"""Job and result models for the dependency scheduler.

Assumptions:
- ``name`` is a hashable identifier (typically a string) and must be unique
  within a scheduler.
- ``depends`` names other jobs by those identifiers, not by Job instances.
- ``retries`` counts extra attempts after the first failure, so a job may run
  at most ``retries + 1`` times.
- ``priority`` is a finite number; larger values run first when several jobs
  are ready. Equal priorities keep insertion order.
"""

from dataclasses import dataclass
import math
from typing import Callable


class RetryableError(Exception):
    """Failure that may be retried until the job's retry budget is exhausted."""


def _is_hashable(value) -> bool:
    try:
        hash(value)
    except TypeError:
        return False
    return True


def validate_job_fields(name, run, depends, retries, priority) -> tuple:
    """Validate Job inputs and return a normalized dependency tuple.

    Raises ValueError when any field cannot be scheduled safely.
    """
    if name is None or not _is_hashable(name):
        raise ValueError("Job name must be a hashable value")
    if not callable(run):
        raise ValueError("Job run must be a callable that takes no arguments")
    # Strings are iterable, but they are names, not dependency lists.
    if depends is None or isinstance(depends, (str, bytes)):
        raise ValueError("Job depends must be a sequence of dependency names")
    try:
        normalized = tuple(depends)
    except TypeError as exc:
        raise ValueError("Job depends must be a sequence of dependency names") from exc
    for dep in normalized:
        if dep is None or not _is_hashable(dep):
            raise ValueError("Dependency names must be hashable")
    # bool is a subclass of int; reject it so True is not treated as one retry.
    if isinstance(retries, bool) or not isinstance(retries, int) or retries < 0:
        raise ValueError("retries must be a nonnegative integer")
    if isinstance(priority, bool) or not isinstance(priority, (int, float)):
        raise ValueError("priority must be a finite number")
    if isinstance(priority, float) and not math.isfinite(priority):
        raise ValueError("priority must be a finite number")
    return normalized


@dataclass
class Job:
    """A named unit of work with optional dependencies, retries, and priority."""

    name: str
    run: Callable
    depends: tuple = ()
    retries: int = 0
    priority: int = 0

    def __post_init__(self):
        self.depends = validate_job_fields(
            self.name, self.run, self.depends, self.retries, self.priority
        )


@dataclass
class Result:
    """Outcome of one job for a single Scheduler.run() call.

    status is "success", "failed", "skipped", or "cancelled".
    attempts is the number of times run was invoked (0 when skipped or cancelled).
    error is the final exception message for failed jobs, otherwise None.
    """

    status: str
    attempts: int = 0
    value: object = None
    error: str | None = None
