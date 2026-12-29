from .models import Result, RetryableError

def execute(job, sleep, base_delay, max_delay):
    attempts = 0
    while True:
        attempts += 1
        try:
            value = job.run()
        except RetryableError as exc:
            if attempts > job.retries:
                return Result("failed", attempts, error=str(exc))
            sleep(min(base_delay * 2 ** (attempts - 1), max_delay))
        except Exception as exc:
            return Result("failed", attempts, error=str(exc))
        else:
            return Result("success", attempts, value=value)
