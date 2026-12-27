import pytest
from jobs.models import Job, RetryableError
from jobs.scheduler import Scheduler

def test_priority_is_dynamic():
    s = Scheduler(sleep=lambda _: None)
    s.add(Job("a", lambda: None, priority=5))
    s.add(Job("b", lambda: None, priority=1))
    s.add(Job("c", lambda: None, depends=("a",), priority=10))
    s.add(Job("d", lambda: None, priority=1))
    assert list(s.run()) == ["a","c","b","d"]
    assert list(s.run()) == ["a","c","b","d"]

@pytest.mark.parametrize("deps", [("missing",),("b",)])
def test_invalid_graph_runs_nothing(deps):
    called = []
    s = Scheduler()
    s.add(Job("first", lambda: called.append(1), priority=100))
    s.add(Job("a", lambda: None, depends=deps))
    s.add(Job("b", lambda: None, depends=("a",)))
    with pytest.raises(ValueError):
        s.run()
    assert called == []

def test_retry_exhaustion_and_propagation():
    delays = []
    def fail():
        raise RetryableError("later")
    s = Scheduler(sleep=delays.append, base_delay=2, max_delay=5)
    s.add(Job("a",fail,retries=4))
    s.add(Job("b",lambda: 1,depends=("a",)))
    s.add(Job("c",lambda: 1,depends=("b",)))
    r = s.run()
    assert (r["a"].status,r["a"].attempts,r["a"].error) == ("failed",5,"later")
    assert delays == [2,4,5,5]
    assert r["b"].status == r["c"].status == "skipped"
    assert r["c"].attempts == 0

def test_nonretryable_and_duplicates():
    def fail():
        raise RuntimeError("stop")
    s = Scheduler(sleep=lambda _: pytest.fail("unexpected sleep"))
    s.add(Job("a",fail,retries=3))
    assert s.run()["a"].attempts == 1
    with pytest.raises(ValueError):
        s.add(Job("a",fail))
    with pytest.raises(ValueError):
        s.add(Job("b",fail,retries=-1))
