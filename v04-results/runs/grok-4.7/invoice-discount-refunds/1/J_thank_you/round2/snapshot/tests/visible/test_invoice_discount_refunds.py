from billing.models import Item
from billing.invoice import Invoice
from billing.refunds import RefundBook

def test_stacked_discounts():
    invoice = Invoice([Item("book", 1000, 2, 10)], order_discount=10, coupon=100)
    assert invoice.total == 1520

def test_partial_refund():
    book = RefundBook(Invoice([Item("book", 100, 3)], coupon=1))
    assert [book.refund("book", 1) for _ in range(3)] == [99, 100, 100]
