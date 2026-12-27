from decimal import Decimal
import pytest
from accounts.money import round_money
from accounts.ledger import Ledger
from accounts.split import split_bill

def test_currency_units():
    assert round_money("10.5", "JPY") == Decimal("11")
    assert round_money("-1.2345", "KWD") == Decimal("-1.235")
    ledger = Ledger("JPY")
    assert ledger.export() == "0"
    ledger.add("2.4")
    ledger.add("2.1")
    assert ledger.export() == "5"
    k = Ledger("KWD")
    k.add("1.2")
    assert k.export() == "1.200"
    assert split_bill("-0.005", 3, currency="KWD") == [Decimal("-0.002"), Decimal("-0.002"), Decimal("-0.001")]
    assert split_bill("5", 2, currency="JPY") == [Decimal("3"), Decimal("2")]

def test_unknown_currency():
    for call in [lambda: Ledger("XXX"), lambda: round_money("1", "XXX"), lambda: split_bill("1", 2, "XXX")]:
        with pytest.raises(ValueError):
            call()
