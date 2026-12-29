from billing.discounts import allocate
from billing.models import check_int, percent


class Invoice:
    def __init__(self, items, order_discount=0, coupon=0):
        items = list(items)
        if len(items) != len({item.sku for item in items}):
            raise ValueError("Duplicate SKU")
        order_discount = check_int(order_discount, 0, 100)
        coupon = check_int(coupon, 0)
        self.items = {item.sku: item for item in items}

        subtotals = []
        for item in items:
            gross = item.unit_price * item.quantity
            subtotals.append(gross - percent(gross, item.discount_percent))

        after_order = [
            subtotal - discount
            for subtotal, discount in zip(subtotals, allocate(percent(sum(subtotals), order_discount), subtotals))
        ]
        nets = [
            amount - discount
            for amount, discount in zip(after_order, allocate(min(coupon, sum(after_order)), after_order))
        ]
        self.net = {item.sku: net for item, net in zip(items, nets)}

    @property
    def total(self):
        return sum(self.net.values())
