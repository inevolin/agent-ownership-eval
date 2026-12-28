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

@dataclass
class Result:
    status: str
    attempts: int = 0
    value: object = None
    error: str | None = None
