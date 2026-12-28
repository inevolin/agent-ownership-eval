class Invoice:
    def __init__(self, items, order_discount=0, coupon=0):
        items = list(items)
        self.items = {item.sku: item for item in items}
        self.net = {}
        for item in items:
            gross = item.unit_price * item.quantity
            discount = min(100, item.discount_percent + order_discount)
            self.net[item.sku] = round(gross * (100 - discount) / 100)
        if self.net:
            first = next(iter(self.net))
            self.net[first] = max(0, self.net[first] - coupon)

    @property
    def total(self):
        return sum(self.net.values())
