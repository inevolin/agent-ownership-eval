from billing.discounts import allocate
from billing.models import check_int, percent


class Invoice:
    def __init__(self, items, order_discount=0, coupon=0, tax_rates=None):
        order_discount = check_int(order_discount, 0, 100)
        coupon = check_int(coupon)
        items = list(items)
        seen = set()
        for item in items:
            if item.sku in seen:
                raise ValueError("Duplicate SKU")
            seen.add(item.sku)
        self.items = {item.sku: item for item in items}
        self._tax_rates = self._validated_tax_rates(tax_rates)

        subtotals = []
        for item in items:
            gross = item.unit_price * item.quantity
            subtotals.append(gross - percent(gross, item.discount_percent))

        after_order = [
            subtotal - share
            for subtotal, share in zip(subtotals, allocate(percent(sum(subtotals), order_discount), subtotals))
        ]
        applied_coupon = min(coupon, sum(after_order))
        self.net = {
            item.sku: remaining - share
            for item, remaining, share in zip(items, after_order, allocate(applied_coupon, after_order))
        }
        self.tax = {
            sku: percent(amount, self._tax_rates.get(sku, 0))
            for sku, amount in self.net.items()
        }

    def _validated_tax_rates(self, tax_rates):
        if tax_rates is None:
            return {}
        try:
            pairs = list(tax_rates.items())
        except AttributeError as exc:
            raise ValueError("Invalid tax rates") from exc
        rates = {}
        for sku, rate in pairs:
            if sku not in self.items:
                raise ValueError("Unknown SKU")
            rates[sku] = check_int(rate, 0, 100)
        return rates

    @property
    def total(self):
        return sum(self.net.values())

    @property
    def grand_total(self):
        return self.total + sum(self.tax.values())
