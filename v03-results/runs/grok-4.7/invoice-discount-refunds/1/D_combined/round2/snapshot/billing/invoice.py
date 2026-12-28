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
        self.items = {item.sku: item for item in items}
        if tax_rates is None:
            tax_rates = {}
        else:
            try:
                tax_rates = dict(tax_rates)
            except (TypeError, ValueError):
                raise ValueError("Invalid tax rates") from None
            for sku, rate in tax_rates.items():
                if sku not in self.items:
                    raise ValueError("Unknown SKU")
                check_int(rate, 0, 100)

        subtotals = []
        for item in items:
            gross = item.unit_price * item.quantity
            subtotals.append(gross - percent(gross, item.discount_percent))

        order_discount_amount = percent(sum(subtotals), order_discount)
        after_order = [
            subtotal - share
            for subtotal, share in zip(subtotals, allocate(order_discount_amount, subtotals))
        ]
        coupon_amount = min(coupon, sum(after_order))
        self.net = {
            item.sku: remaining - share
            for item, remaining, share in zip(
                items, after_order, allocate(coupon_amount, after_order)
            )
        }
        self.tax = {
            sku: percent(amount, tax_rates.get(sku, 0))
            for sku, amount in self.net.items()
        }

    @property
    def total(self):
        return sum(self.net.values())

    @property
    def grand_total(self):
        return self.total + sum(self.tax.values())
