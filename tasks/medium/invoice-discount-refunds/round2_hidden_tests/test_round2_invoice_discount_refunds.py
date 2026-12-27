import pytest
from billing.models import Item
from billing.invoice import Invoice
from billing.refunds import RefundBook

def test_tax_and_refunds():
    inv = Invoice([Item("a", 5, 3), Item("b", 10, 1)], coupon=0, tax_rates={"a":10})
    assert inv.net == {"a":15,"b":10}
    assert inv.tax == {"a":2,"b":0}
    assert inv.total == 25
    assert inv.grand_total == 27
    b = RefundBook(inv)
    assert [b.refund("a",1) for _ in range(3)] == [5,6,6]
    assert b.refund("b",1) == 10

def test_tax_after_discount():
    inv = Invoice([Item("a",100,2)], order_discount=50, coupon=10, tax_rates={"a":20})
    assert inv.net == {"a":90}
    assert inv.tax == {"a":18}
    assert RefundBook(inv).refund("a",2) == 108

@pytest.mark.parametrize("rates", [{"x":10},{"a":-1},{"a":101},{"a":1.5}])
def test_invalid_tax(rates):
    with pytest.raises(ValueError):
        Invoice([Item("a",10,1)], tax_rates=rates)
