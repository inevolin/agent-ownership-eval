import threading
import time
import pytest
from pooling.pool import Pool

def wait_for(pool, count):
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        if pool.stats()["waiting"] == count:
            return
        time.sleep(0.005)
    pytest.fail("Waiting requests did not reach expected count")

def start(pool, tenant, count, output, timeout=3):
    def run():
        try:
            output.append(pool.acquire(tenant,count,timeout))
        except Exception as exc:
            output.append(exc)
    t = threading.Thread(target=run,daemon=True)
    t.start()
    return t

def test_quota_bypass_and_double_release():
    p = Pool(3,{"a":1,"b":3})
    a = p.acquire("a")
    out = []
    t = start(p,"a",1,out)
    wait_for(p,1)
    b = p.acquire("b",2,timeout=0)
    assert len(set(a.connections + b.connections)) == 3
    a.release()
    a.release()
    t.join(3)
    assert not t.is_alive()
    assert not isinstance(out[0],Exception)
    out[0].release()
    b.release()
    assert p.stats() == {"available":3,"active":{"a":0,"b":0},"waiting":0}

def test_global_fifo():
    p = Pool(2,{"a":2,"b":2})
    a = p.acquire("a")
    out = []
    t = start(p,"b",2,out)
    wait_for(p,1)
    with pytest.raises(TimeoutError):
        p.acquire("a",1,timeout=0)
    a.release()
    t.join(3)
    assert not isinstance(out[0],Exception)
    out[0].release()

def test_close_wakes_waiters():
    p = Pool(1,{"a":1})
    lease = p.acquire("a")
    out = []
    t = start(p,"a",1,out,timeout=None)
    wait_for(p,1)
    p.close()
    p.close()
    t.join(3)
    assert isinstance(out[0],RuntimeError)
    lease.release()
    assert p.stats()["waiting"] == 0
    with pytest.raises(RuntimeError):
        p.acquire("a")

def test_validation():
    p = Pool(2,{"a":1})
    with pytest.raises(KeyError):
        p.acquire("missing")
    for count in [0,2,True]:
        with pytest.raises(ValueError):
            p.acquire("a",count)
    with pytest.raises(ValueError):
        p.acquire("a",timeout=-1)
