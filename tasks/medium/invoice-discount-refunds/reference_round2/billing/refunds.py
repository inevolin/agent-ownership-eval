from .models import check_int

class RefundBook:
    def __init__(self, invoice):
        self.invoice = invoice
        self.refunded = {sku: 0 for sku in invoice.items}

    def refund(self, sku, quantity):
        check_int(quantity, 1)
        if sku not in self.invoice.items:
            raise ValueError("Unknown SKU")
        item = self.invoice.items[sku]
        before = self.refunded[sku]
        after = before + quantity
        if after > item.quantity:
            raise ValueError("Refund exceeds purchased quantity")
        net = self.invoice.net[sku]
        self.refunded[sku] = after
        tax = self.invoice.tax[sku]
        return (net * after // item.quantity - net * before // item.quantity
                + tax * after // item.quantity - tax * before // item.quantity)
