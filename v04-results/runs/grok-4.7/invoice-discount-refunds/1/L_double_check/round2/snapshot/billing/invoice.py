from billing.discounts import allocate
from billing.models import check_int, percent


class Invoice:
    def __init__(self, items, order_discount=0, coupon=0, tax_rates=None):
        order_discount = check_int(order_discount, 0, 100)
        coupon = check_int(coupon, 0)
        items = list(items)
        seen = set()
        for item in items:
            if item.sku in seen:
                raise ValueError("Duplicate SKU")
            seen.add(item.sku)
        if tax_rates is None:
            tax_rates = {}
        else:
            try:
                tax_items = list(tax_rates.items())
            except AttributeError:
                raise ValueError("Invalid tax rates") from None
            for sku, rate in tax_items:
                if sku not in seen:
                    raise ValueError("Unknown SKU")
                check_int(rate, 0, 100)
        self.items = {item.sku: item for item in items}
        self._tax_rates = {item.sku: tax_rates.get(item.sku, 0) for item in items}

        subtotals = []
        for item in items:
            gross = item.unit_price * item.quantity
            line_discount = percent(gross, item.discount_percent)
            subtotals.append(gross - line_discount)

        order_disc = percent(sum(subtotals), order_discount)
        after_order = [subtotal - share for subtotal, share in zip(subtotals, allocate(order_disc, subtotals))]
        coupon_amount = min(coupon, sum(after_order))
        nets = [amount - share for amount, share in zip(after_order, allocate(coupon_amount, after_order))]
        self.net = {item.sku: net for item, net in zip(items, nets)}
        self.tax = {sku: percent(net, self._tax_rates[sku]) for sku, net in self.net.items()}

    @property
    def total(self):
        return sum(self.net.values())

    @property
    def grand_total(self):
        return self.total + sum(self.tax.values())
