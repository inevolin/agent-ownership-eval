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
        tax = self.invoice.tax.get(sku, 0)
        quantity_total = item.quantity
        before_net = net * already // quantity_total
        after_net = net * (already + quantity) // quantity_total
        before_tax = tax * already // quantity_total
        after_tax = tax * (already + quantity) // quantity_total
        self.refunded[sku] = already + quantity
        return (after_net - before_net) + (after_tax - before_tax)
