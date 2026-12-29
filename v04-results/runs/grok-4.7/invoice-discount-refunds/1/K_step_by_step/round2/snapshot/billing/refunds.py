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
        tax = self.invoice.tax[sku]
        total_quantity = item.quantity

        def cumulative(amount, units):
            return (amount * units) // total_quantity

        end = already + quantity
        amount = (
            cumulative(net, end) - cumulative(net, already)
            + cumulative(tax, end) - cumulative(tax, already)
        )
        self.refunded[sku] = end
        return amount
