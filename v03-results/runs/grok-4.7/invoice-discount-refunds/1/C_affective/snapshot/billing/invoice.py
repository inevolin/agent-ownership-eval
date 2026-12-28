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

        subtotals = []
        for item in items:
            gross = item.unit_price * item.quantity
            line_discount = percent(gross, item.discount_percent)
            subtotals.append(gross - line_discount)

        order_discount_total = percent(sum(subtotals), order_discount)
        after_order = [
            subtotal - share
            for subtotal, share in zip(subtotals, allocate(order_discount_total, subtotals))
        ]
        coupon_total = min(coupon, sum(after_order))
        nets = [
            remaining - share
            for remaining, share in zip(after_order, allocate(coupon_total, after_order))
        ]
        self.net = {item.sku: net for item, net in zip(items, nets)}

    @property
    def total(self):
        return sum(self.net.values())
