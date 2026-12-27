from decimal import Decimal
from accounts.money import round_money
from accounts.ledger import Ledger
from accounts.split import split_bill

def test_half_up():
    assert round_money("1.005") == Decimal("1.01")

def test_total():
    ledger = Ledger()
    ledger.add("0.004")
    ledger.add("0.004")
    assert ledger.total() == Decimal("0.01")

def test_split():
    assert split_bill("10.00", 3) == [Decimal("3.34"), Decimal("3.33"), Decimal("3.33")]
