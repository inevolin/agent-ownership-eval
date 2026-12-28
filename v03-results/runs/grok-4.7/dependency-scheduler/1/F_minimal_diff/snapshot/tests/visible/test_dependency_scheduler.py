from jobs.models import Job, RetryableError
from jobs.scheduler import Scheduler

def test_retry_and_dependency():
    calls = []
    delays = []
    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise RetryableError("temporary")
        return 4
    s = Scheduler(sleep=delays.append)
    s.add(Job("b", lambda: 8, depends=("a",)))
    s.add(Job("a", flaky, retries=2))
    result = s.run()
    assert list(result) == ["a", "b"]
    assert result["a"].attempts == 3
    assert result["b"].value == 8
    assert delays == [1, 2]

def test_failed_dependency():
    def fail():
        raise ValueError("bad")
    s = Scheduler(sleep=lambda _: None)
    s.add(Job("a", fail))
    s.add(Job("b", lambda: 1, depends=("a",)))
    assert s.run()["b"].status == "skipped"
