import threading
import time
import pytest
from pooling.pool import Pool

def wait_for(p,n):
    end = time.monotonic()+3
    while time.monotonic()<end:
        if p.stats()["waiting"] == n:
            return
        time.sleep(.005)
    pytest.fail("Unexpected queue length")

def test_dynamic_quota():
    p = Pool(3,{"a":2})
    a1 = p.acquire("a")
    a2 = p.acquire("a")
    p.set_quota("a",1)
    p.set_quota("b",2)
    out = []
    def run():
        try:
            out.append(p.acquire("a",timeout=3))
        except Exception as e:
            out.append(e)
    t = threading.Thread(target=run,daemon=True)
    t.start()
    wait_for(p,1)
    a1.release()
    b = p.acquire("b",2,timeout=0)
    b.release()
    assert p.stats()["active"]["a"] == 1
    a2.release()
    t.join(3)
    assert out and not isinstance(out[0],Exception)
    out[0].release()

def test_raise_wakes_and_validation():
    p = Pool(2,{"a":2})
    held = p.acquire("a",2)
    out=[]
    t=threading.Thread(target=lambda: out.append(p.acquire("a",2,timeout=3)),daemon=True)
    t.start()
    wait_for(p,1)
    p.set_quota("a",1)
    held.release()
    assert p.stats()["available"] == 2
    p.set_quota("a",2)
    t.join(3)
    assert out
    out[0].release()
    with pytest.raises(ValueError):
        p.set_quota("a",0)
    p.close()
    with pytest.raises(RuntimeError):
        p.set_quota("a",1)
