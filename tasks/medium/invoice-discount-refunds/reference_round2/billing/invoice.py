from .models import check_int, percent
from .discounts import allocate

class Invoice:
    def __init__(self, items, order_discount=0, coupon=0, tax_rates=None):
        items = list(items)
        check_int(order_discount, 0, 100)
        check_int(coupon)
        if len({item.sku for item in items}) != len(items):
            raise ValueError("Duplicate SKU")
        self.items = {item.sku: item for item in items}
        subtotal = []
        for item in items:
            gross = item.unit_price * item.quantity
            subtotal.append(gross - percent(gross, item.discount_percent))
        discount = allocate(percent(sum(subtotal), order_discount), subtotal)
        after = [a - b for a, b in zip(subtotal, discount)]
        coupons = allocate(min(coupon, sum(after)), after)
        self.net = {item.sku: a - b for item, a, b in zip(items, after, coupons)}

        rates = dict(tax_rates or {})
        if set(rates) - set(self.items):
            raise ValueError("Unknown tax SKU")
        for rate in rates.values():
            check_int(rate, 0, 100)
        self.tax = {sku: percent(amount, rates.get(sku, 0)) for sku, amount in self.net.items()}

    @property
    def grand_total(self):
        return self.total + sum(self.tax.values())

    @property
    def total(self):
        return sum(self.net.values())
