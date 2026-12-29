class RefundBook:
    def __init__(self, invoice):
        self.invoice = invoice
        self.refunded = {sku: 0 for sku in invoice.items}

    def refund(self, sku, quantity):
        item = self.invoice.items[sku]
        self.refunded[sku] += quantity
        return round(self.invoice.net[sku] / item.quantity) * quantity
