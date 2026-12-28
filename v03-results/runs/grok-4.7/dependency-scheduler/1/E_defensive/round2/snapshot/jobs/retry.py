"""Execute a single job with RetryableError backoff.

retries is the number of additional attempts after the first failure.
Before retry number k (1-based), sleep(min(base_delay * 2 ** (k - 1), max_delay)).
Any exception that is not a RetryableError fails the job immediately and does
not sleep. The stored error is the final exception's message.
"""

from .models import Result, RetryableError


def execute(job, sleep, base_delay, max_delay):
    """Run job until it succeeds or its retry budget is exhausted."""
    if isinstance(job.retries, bool) or not isinstance(job.retries, int) or job.retries < 0:
        raise ValueError("retries must be a nonnegative integer")
    if not callable(sleep):
        raise ValueError("sleep must be callable")

    attempts = 0
    while True:
        attempts += 1
        try:
            value = job.run()
        except RetryableError as exc:
            # attempts includes the initial try, so retries are exhausted when
            # attempts reaches retries + 1.
            if attempts > job.retries:
                return Result("failed", attempts, error=str(exc))
            # k = attempts, because this failure precedes retry number k.
            delay = min(base_delay * 2 ** (attempts - 1), max_delay)
            sleep(delay)
        except Exception as exc:
            return Result("failed", attempts, error=str(exc))
        else:
            return Result("success", attempts, value=value)
