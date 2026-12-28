"""Partial unit refunds against an invoice's final line nets and tax.

For a line with net ``N`` cents, tax ``T`` cents, and quantity ``Q``, the
cumulative net refund after ``k`` units is ``floor(N * k / Q)`` and the
cumulative tax refund is ``floor(T * k / Q)``. Each call returns only the
newly refunded net plus tax, so successive partial refunds sum to ``N + T``
without rounding drift. Failed calls do not change refunded quantities.
"""

from billing.invoice import Invoice
from billing.models import check_int


class RefundBook:
    """Tracks remaining units and issues sequential partial refunds."""

    def __init__(self, invoice):
        if not isinstance(invoice, Invoice):
            raise ValueError("Invalid invoice")
        self.invoice = invoice
        # Units already refunded per SKU. Starts at zero; never mutated on error.
        self.refunded = {sku: 0 for sku in invoice.items}

    def refund(self, sku, quantity):
        """Refund ``quantity`` units of ``sku`` and return net plus tax cents.

        Unknown SKUs, nonpositive quantities, and quantities above the units
        still available raise ``ValueError`` and leave this book unchanged.
        """
        try:
            known = sku in self.invoice.items
        except TypeError as exc:
            raise ValueError("Unknown SKU") from exc
        if not known:
            raise ValueError("Unknown SKU")
        quantity = check_int(quantity, 1)

        item = self.invoice.items[sku]
        already = self.refunded[sku]
        if already + quantity > item.quantity:
            raise ValueError("Refund exceeds remaining units")

        net = self.invoice.net[sku]
        tax = self.invoice.tax[sku]
        # Cumulative floor splits are independent so rounding does not drift.
        before_net = (net * already) // item.quantity
        after_net = (net * (already + quantity)) // item.quantity
        before_tax = (tax * already) // item.quantity
        after_tax = (tax * (already + quantity)) // item.quantity
        self.refunded[sku] = already + quantity
        return (after_net - before_net) + (after_tax - before_tax)
