from billing.models import check_int


class RefundBook:
    def __init__(self, invoice):
        self.invoice = invoice
        self.refunded = {sku: 0 for sku in invoice.items}

    def refund(self, sku, quantity):
        if sku not in self.invoice.items:
            raise ValueError("Unknown SKU")
        quantity = check_int(quantity, 1)
        item = self.invoice.items[sku]
        already = self.refunded[sku]
        if already + quantity > item.quantity:
            raise ValueError("Refund exceeds remaining units")
        net = self.invoice.net[sku]
        tax = getattr(self.invoice, "tax", {}).get(sku, 0)
        total_qty = item.quantity
        before = (net * already) // total_qty
        after = (net * (already + quantity)) // total_qty
        before_tax = (tax * already) // total_qty
        after_tax = (tax * (already + quantity)) // total_qty
        self.refunded[sku] = already + quantity
        return (after - before) + (after_tax - before_tax)
