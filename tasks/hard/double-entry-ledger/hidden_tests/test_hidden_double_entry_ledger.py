import threading
from concurrent.futures import ThreadPoolExecutor
import pytest
from bank.ledger import Ledger

def make():
    l = Ledger()
    l.open("a",100)
    l.open("b",0)
    l.open("c",0)
    return l

def test_chain_and_conflicts():
    l = make()
    l.batch([("a","b",60),("b","c",50)],"k")
    assert l.snapshot() == {"a":40,"b":10,"c":50}
    with pytest.raises(ValueError):
        l.transfer("a","b",60,"k")
    with pytest.raises(KeyError):
        l.batch([("a","b",1),("a","missing",1)],"retry")
    assert l.transfer("a","b",1,"retry") == 5
    assert all(sum(delta for _,delta in e["postings"]) == 0 for e in l.journal())

@pytest.mark.parametrize("amount",[0,-1,True,1.5])
def test_invalid_amount(amount):
    l = make()
    before = l.journal()
    with pytest.raises(ValueError):
        l.transfer("a","b",amount,"x")
    assert l.journal() == before

def test_copies_and_invalid_accounts():
    l = make()
    j = l.journal()
    j[0]["postings"].clear()
    s = l.snapshot()
    s["a"] = -1
    assert l.journal()[0]["postings"]
    assert l.balance("a") == 100
    with pytest.raises(ValueError):
        l.open("a")
    with pytest.raises(ValueError):
        l.batch([],"empty")
    with pytest.raises(ValueError):
        l.transfer("a","a",1,"same")

def test_concurrent_transfers():
    l = make()
    barrier = threading.Barrier(8)
    def duplicate(_):
        barrier.wait()
        return l.transfer("a","b",10,"same")
    with ThreadPoolExecutor(max_workers=8) as pool:
        ids = list(pool.map(duplicate,range(8)))
    assert len(set(ids)) == 1
    def move(i):
        try:
            l.transfer("a","c",7,("m",i))
            return True
        except ValueError:
            return False
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(move,range(40)))
    assert sum(results) == 12
    assert l.snapshot() == {"a":6,"b":10,"c":84}
    assert [e["id"] for e in l.journal()] == list(range(1,len(l.journal())+1))
