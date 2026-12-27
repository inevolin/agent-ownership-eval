import pytest
from jobs.models import Job
from jobs.scheduler import Scheduler

def test_cancel_during_run():
    s = Scheduler(sleep=lambda _: None)
    def first():
        s.cancel("a")
        s.cancel("b")
        return 1
    s.add(Job("a",first,priority=3))
    s.add(Job("b",lambda: pytest.fail("cancelled job ran"),priority=2))
    s.add(Job("c",lambda: 3,depends=("b",)))
    r = s.run()
    assert r["a"].status == "success"
    assert (r["b"].status,r["b"].attempts) == ("cancelled",0)
    assert r["c"].status == "skipped"
    assert s.run()["b"].status == "cancelled"
    s.clear_cancelled()
    s.cancel("c")
    r = s.run()
    assert r["c"].status == "cancelled"

def test_cancel_failed_dependency():
    def fail():
        raise ValueError("x")
    s = Scheduler()
    s.add(Job("a",fail))
    s.add(Job("b",lambda: None,depends=("a",)))
    s.cancel("b")
    assert s.run()["b"].status == "cancelled"
    with pytest.raises(ValueError):
        s.cancel("missing")
