from billing.discounts import allocate
from billing.models import check_int, percent


class Invoice:
    def __init__(self, items, order_discount=0, coupon=0, tax_rates=None):
        items = list(items)
        skus = [item.sku for item in items]
        if len(skus) != len(set(skus)):
            raise ValueError("Duplicate SKU")
        order_discount = check_int(order_discount, 0, 100)
        coupon = check_int(coupon)
        rates = {}
        if tax_rates is not None:
            for sku, rate in tax_rates.items():
                if sku not in skus:
                    raise ValueError("Unknown SKU")
                rates[sku] = check_int(rate, 0, 100)

        self.items = {item.sku: item for item in items}
        subtotals = []
        for item in items:
            gross = item.unit_price * item.quantity
            line_discount = percent(gross, item.discount_percent)
            subtotals.append(gross - line_discount)

        order_amount = percent(sum(subtotals), order_discount)
        after_order = [
            subtotal - share
            for subtotal, share in zip(subtotals, allocate(order_amount, subtotals))
        ]
        coupon_amount = min(coupon, sum(after_order))
        self.net = {
            item.sku: remaining - share
            for item, remaining, share in zip(
                items, after_order, allocate(coupon_amount, after_order)
            )
        }
        self.tax = {
            sku: percent(amount, rates.get(sku, 0)) for sku, amount in self.net.items()
        }

    @property
    def total(self):
        return sum(self.net.values())

    @property
    def grand_total(self):
        return self.total + sum(self.tax.values())
