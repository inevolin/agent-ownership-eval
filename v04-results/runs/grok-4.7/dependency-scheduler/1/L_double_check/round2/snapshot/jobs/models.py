from dataclasses import dataclass
from typing import Callable

class RetryableError(Exception):
    pass

@dataclass
class Job:
    name: str
    run: Callable
    depends: tuple = ()
    retries: int = 0
    priority: int = 0

    def __post_init__(self):
        if isinstance(self.retries, bool) or not isinstance(self.retries, int) or self.retries < 0:
            raise ValueError("retries must be a nonnegative integer")
        self.depends = tuple(self.depends)

@dataclass
class Result:
    status: str
    attempts: int = 0
    value: object = None
    error: str | None = None
