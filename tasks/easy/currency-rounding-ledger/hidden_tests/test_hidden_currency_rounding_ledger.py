from decimal import Decimal
import pytest
from accounts.money import parse_amount, round_money
from accounts.ledger import Ledger
from accounts.split import split_bill

@pytest.mark.parametrize("value", [1.2, True, None, "abc", "NaN", "Infinity", Decimal("-Infinity")])
def test_invalid_amounts(value):
    with pytest.raises(ValueError):
        parse_amount(value)

def test_negative_and_zero():
    assert round_money("-2.345") == Decimal("-2.35")
    ledger = Ledger()
    assert ledger.export() == "0.00"
    ledger.add("-0.001")
    assert ledger.export() == "0.00"
    ledger.add("-1.249")
    assert ledger.export() == "-1.25"

def test_exact_storage_and_failed_add():
    ledger = Ledger()
    ledger.add("123456789012345678.123")
    with pytest.raises(ValueError):
        ledger.add(0.1)
    assert ledger.entries == [Decimal("123456789012345678.123")]

@pytest.mark.parametrize("total", ["0", "0.02", "-10.00", "7.775", "-0.005"])
def test_split_invariants(total):
    for n in range(1, 8):
        result = split_bill(total, n)
        assert len(result) == n
        assert sum(result) == round_money(total)
        assert result == [-x for x in split_bill(str(-Decimal(total)), n)]
        absolute = [abs(x) for x in result]
        assert absolute == sorted(absolute, reverse=True)
        assert max(absolute) - min(absolute) <= Decimal("0.01")

@pytest.mark.parametrize("parts", [0, -1, 1.5, True])
def test_bad_parts(parts):
    with pytest.raises(ValueError):
        split_bill("1", parts)
