import pytest
from billing.models import Item
from billing.invoice import Invoice
from billing.refunds import RefundBook

def test_allocation_and_ties():
    inv = Invoice([Item("a", 1, 1), Item("b", 1, 1), Item("c", 1, 1)], coupon=2)
    assert inv.net == {"a":0,"b":0,"c":1}
    inv = Invoice([Item("a", 5, 1, 10), Item("b", 15, 1)], order_discount=10)
    assert inv.net == {"a":4,"b":13}

def test_zero_empty_and_cap():
    assert Invoice([]).total == 0
    assert Invoice([Item("a", 0, 2)], 50, 10).net == {"a":0}
    assert Invoice([Item("a", 10, 2)], coupon=100).total == 0

def test_refund_errors_are_atomic():
    b = RefundBook(Invoice([Item("a", 101, 4)], order_discount=15, coupon=7))
    first = b.refund("a", 1)
    for sku, qty in [("a",4),("a",0),("missing",1),("a",True)]:
        with pytest.raises(ValueError):
            b.refund(sku, qty)
    assert first + b.refund("a", 3) == b.invoice.total

@pytest.mark.parametrize("kwargs", [
 {"unit_price":-1},{"quantity":0},{"discount_percent":101},{"unit_price":1.5},{"quantity":True}
])
def test_invalid_items(kwargs):
    data = dict(sku="a",unit_price=10,quantity=1)
    data.update(kwargs)
    with pytest.raises(ValueError):
        Item(**data)

def test_invalid_invoice():
    with pytest.raises(ValueError):
        Invoice([Item("a",1,1),Item("a",2,1)])
    with pytest.raises(ValueError):
        Invoice([], coupon=-1)
    with pytest.raises(ValueError):
        Invoice([], order_discount=101)
