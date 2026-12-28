from billing.discounts import allocate
from billing.models import check_int, percent


class Invoice:
    def __init__(self, items, order_discount=0, coupon=0, tax_rates=None):
        items = list(items)
        order_discount = check_int(order_discount, 0, 100)
        coupon = check_int(coupon, 0)
        skus = [item.sku for item in items]
        if len(skus) != len(set(skus)):
            raise ValueError("Duplicate SKU")
        if tax_rates is None:
            tax_rates = {}
        elif not isinstance(tax_rates, dict):
            raise ValueError("Invalid tax rates")
        else:
            for sku, rate in tax_rates.items():
                if sku not in skus:
                    raise ValueError("Unknown SKU")
                check_int(rate, 0, 100)

        self.items = {item.sku: item for item in items}
        subtotals = []
        for item in items:
            gross = item.unit_price * item.quantity
            line_discount = percent(gross, item.discount_percent)
            subtotals.append(gross - line_discount)

        subtotal_sum = sum(subtotals)
        if subtotal_sum == 0:
            after_order = list(subtotals)
        else:
            order_amount = percent(subtotal_sum, order_discount)
            order_alloc = allocate(order_amount, subtotals)
            after_order = [sub - disc for sub, disc in zip(subtotals, order_alloc)]

        remaining_sum = sum(after_order)
        coupon_amount = min(coupon, remaining_sum)
        if remaining_sum == 0:
            coupon_alloc = [0 for _ in items]
        else:
            coupon_alloc = allocate(coupon_amount, after_order)

        self.net = {
            item.sku: rem - coup
            for item, rem, coup in zip(items, after_order, coupon_alloc)
        }
        self.tax = {
            item.sku: percent(self.net[item.sku], tax_rates.get(item.sku, 0))
            for item in items
        }

    @property
    def total(self):
        return sum(self.net.values())

    @property
    def grand_total(self):
        return self.total + sum(self.tax.values())
