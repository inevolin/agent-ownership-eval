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
        total_quantity = item.quantity

        def cumulative(units):
            return (net * units) // total_quantity

        amount = cumulative(already + quantity) - cumulative(already)
        self.refunded[sku] = already + quantity
        return amount
