"""Invoice totals with stacked line, order, and coupon discounts.

Money is stored as integer cents. Percentage discounts are rounded half up
to the nearest cent before they are subtracted. Order and coupon discounts
are computed on the invoice total, then allocated back to lines.
"""

from billing.discounts import allocate
from billing.models import Item, check_int, percent


class Invoice:
    """Priced lines after line, order-level, and coupon discounts.

    Assumptions:
    - ``items`` is an iterable of ``Item`` values with unique SKUs, in the
      order used to break allocation ties.
    - ``order_discount`` is an integer percent in ``[0, 100]``.
    - ``coupon`` is a nonnegative integer number of cents and is capped at
      the amount remaining after percentage discounts.
    - ``tax_rates`` maps SKU to an integer percent in ``[0, 100]``. Missing
      SKUs are taxed at zero. Unknown SKUs or invalid rates raise
      ``ValueError``. Tax is half-up on each line's final discounted amount
      and does not change ``net``.
    - A zero subtotal (or zero remaining total) allocates a zero discount.
    """

    def __init__(self, items, order_discount=0, coupon=0, tax_rates=None):
        order_discount = check_int(order_discount, 0, 100)
        coupon = check_int(coupon, 0)
        items = self._validated_items(items)
        tax_rates = self._validated_tax_rates(tax_rates, {item.sku for item in items})

        self.items = {item.sku: item for item in items}
        subtotals = [self._line_subtotal(item) for item in items]

        # Order discount is one half-up amount on the sum, then split.
        order_base = sum(subtotals)
        order_off = percent(order_base, order_discount) if order_base else 0
        after_order = [
            subtotal - share
            for subtotal, share in zip(subtotals, allocate(order_off, subtotals))
        ]

        # Coupon cannot reduce any line, or the invoice, below zero.
        remaining = sum(after_order)
        coupon_applied = min(coupon, remaining)
        nets = [
            amount - share
            for amount, share in zip(after_order, allocate(coupon_applied, after_order))
        ]
        self.net = {item.sku: net for item, net in zip(items, nets)}
        # Tax is half-up on each line's final discounted amount, independently.
        self.tax = {
            item.sku: percent(self.net[item.sku], tax_rates.get(item.sku, 0))
            for item in items
        }

    @staticmethod
    def _validated_items(items):
        if items is None:
            raise ValueError("Invalid items")
        try:
            items = list(items)
        except TypeError as exc:
            raise ValueError("Invalid items") from exc

        seen = set()
        for item in items:
            if not isinstance(item, Item):
                raise ValueError("Invalid item")
            try:
                if item.sku in seen:
                    raise ValueError("Duplicate SKU")
                seen.add(item.sku)
            except TypeError as exc:
                raise ValueError("Invalid SKU") from exc
        return items

    @staticmethod
    def _validated_tax_rates(tax_rates, skus):
        """Map of known SKUs to integer percents in ``[0, 100]``.

        ``None`` means no tax. SKUs absent from the map are taxed at zero.
        Keys that are not invoice SKUs, and rates outside ``[0, 100]``, raise
        ``ValueError``.
        """
        if tax_rates is None:
            return {}
        try:
            pairs = list(tax_rates.items())
        except (AttributeError, TypeError) as exc:
            raise ValueError("Invalid tax rates") from exc

        rates = {}
        for sku, rate in pairs:
            try:
                known = sku in skus
            except TypeError as exc:
                raise ValueError("Unknown SKU") from exc
            if not known:
                raise ValueError("Unknown SKU")
            rates[sku] = check_int(rate, 0, 100)
        return rates

    @staticmethod
    def _line_subtotal(item):
        """Gross cents minus a half-up line-percentage discount."""
        gross = item.unit_price * item.quantity
        # ``percent`` rounds half up for nonnegative cents.
        return gross - percent(gross, item.discount_percent)

    @property
    def total(self):
        """Sum of final per-line net amounts, in cents."""
        return sum(self.net.values())

    @property
    def grand_total(self):
        """Pre-tax net plus per-line tax, in cents."""
        return self.total + sum(self.tax.values())
