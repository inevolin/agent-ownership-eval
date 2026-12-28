import pytest
from bank.ledger import Ledger

def test_batch_rollback():
    ledger = Ledger()
    ledger.open("a", 100)
    ledger.open("b", 0)
    with pytest.raises(ValueError):
        ledger.batch([("a","b",40),("b","a",80)], "k")
    assert ledger.snapshot() == {"a":100,"b":0}

def test_idempotent_transfer():
    ledger = Ledger()
    ledger.open("a",100)
    ledger.open("b",0)
    first = ledger.transfer("a","b",30,"k")
    assert ledger.transfer("a","b",30,"k") == first
    assert ledger.snapshot() == {"a":70,"b":30}
