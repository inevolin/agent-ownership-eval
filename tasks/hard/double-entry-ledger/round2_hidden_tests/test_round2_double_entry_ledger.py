import pytest
from concurrent.futures import ThreadPoolExecutor
from bank.ledger import Ledger

def test_reverse_and_idempotency():
    l = Ledger()
    l.open("a",100)
    l.open("b",0)
    l.open("c",0)
    e = l.batch([("a","b",60),("b","c",60)],"original")
    r = l.reverse(e,"undo")
    assert l.snapshot() == {"a":100,"b":0,"c":0}
    assert l.reverse(e,"undo") == r
    with pytest.raises(ValueError):
        l.reverse(e,"again")
    with pytest.raises(ValueError):
        l.reverse(r,"reverse-reversal")
    with pytest.raises(ValueError):
        l.reverse(1,"opening")
    with pytest.raises(ValueError):
        l.reverse(999,"missing")
    with pytest.raises(ValueError):
        l.transfer("a","b",1,"undo")

def test_reverse_failure_and_concurrency():
    l = Ledger()
    l.open("a",100)
    l.open("b",0)
    e = l.transfer("a","b",50,"t")
    spend = l.transfer("b","a",20,"spend")
    before = l.journal()
    with pytest.raises(ValueError):
        l.reverse(e,"undo")
    assert l.journal() == before
    l.reverse(spend,"undo-spend")
    def attempt(i):
        try:
            return l.reverse(e,("parallel",i))
        except ValueError:
            return None
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(attempt,range(6)))
    assert sum(x is not None for x in results) == 1
    assert l.snapshot() == {"a":100,"b":0}
