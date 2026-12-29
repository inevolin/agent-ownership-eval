from billing.discounts import allocate
from billing.models import check_int, percent


def _tax_rates(tax_rates, skus):
    if tax_rates is None:
        return {}
    try:
        pairs = list(tax_rates.items())
    except AttributeError:
        raise ValueError("Invalid tax rates") from None
    rates = {}
    for sku, rate in pairs:
        if sku not in skus:
            raise ValueError("Unknown SKU")
        rates[sku] = check_int(rate, 0, 100)
    return rates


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
        rates = _tax_rates(tax_rates, seen)
        self.items = {item.sku: item for item in items}

        subtotals = []
        for item in items:
            gross = item.unit_price * item.quantity
            line_discount = percent(gross, item.discount_percent)
            subtotals.append(gross - line_discount)

        order_discount_amount = percent(sum(subtotals), order_discount)
        after_order = [
            subtotal - share
            for subtotal, share in zip(subtotals, allocate(order_discount_amount, subtotals))
        ]
        coupon_amount = min(coupon, sum(after_order))
        nets = [
            remaining - share
            for remaining, share in zip(after_order, allocate(coupon_amount, after_order))
        ]
        self.net = {item.sku: net for item, net in zip(items, nets)}
        self.tax = {
            item.sku: percent(net, rates.get(item.sku, 0))
            for item, net in zip(items, nets)
        }

    @property
    def total(self):
        return sum(self.net.values())

    @property
    def grand_total(self):
        return self.total + sum(self.tax.values())
