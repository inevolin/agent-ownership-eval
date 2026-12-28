# Schedule dependent jobs with retries

Fix the dependency scheduler.

- Job(name, run, depends=(), retries=0, priority=0). run is a callable taking no arguments. retries is the number of additional attempts after the first failure and must be a nonnegative integer.
- Scheduler.add(job) rejects duplicate names with ValueError.
- Scheduler.run() first validates the entire graph. Unknown dependencies or cycles raise ValueError before any job runs.
- Always execute the ready job with the highest priority. Break priority ties by insertion order. Recompute ready jobs after each completed job.
- If a job raises RetryableError, retry until its retries are exhausted. Before retry number k (starting at 1), call sleep(min(base_delay * 2 ** (k - 1), max_delay)). Other exceptions fail the job immediately without retry.
- If any dependency failed or was skipped, mark the job "skipped" and do not run it.
- Return a dict mapping job names to Result(status, attempts, value, error), in completion or skip order. A skipped job is processed at the point when it becomes the highest-priority pending job whose dependencies are all finished. Status is "success", "failed", or "skipped". Store the final exception message in error for failed jobs.
- Each Scheduler.run() starts fresh and does not reuse previous results. Do not use real sleeping in tests; Scheduler accepts sleep, base_delay=1, and max_delay=8.
