from billing.discounts import allocate
from billing.models import check_int, percent


class Invoice:
    def __init__(self, items, order_discount=0, coupon=0):
        order_discount = check_int(order_discount, 0, 100)
        coupon = check_int(coupon, 0)
        items = list(items)
        seen = set()
        for item in items:
            if item.sku in seen:
                raise ValueError("Duplicate SKU")
            seen.add(item.sku)
        self.items = {item.sku: item for item in items}

        skus = [item.sku for item in items]
        subtotals = []
        for item in items:
            gross = item.unit_price * item.quantity
            line_discount = percent(gross, item.discount_percent)
            subtotals.append(gross - line_discount)

        order_amount = percent(sum(subtotals), order_discount)
        after_order = [
            subtotal - discount
            for subtotal, discount in zip(subtotals, allocate(order_amount, subtotals))
        ]
        coupon_amount = min(coupon, sum(after_order))
        nets = [
            remaining - discount
            for remaining, discount in zip(after_order, allocate(coupon_amount, after_order))
        ]
        self.net = {sku: net for sku, net in zip(skus, nets)}

    @property
    def total(self):
        return sum(self.net.values())
