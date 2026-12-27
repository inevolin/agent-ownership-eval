from decimal import Decimal
from .money import round_money, currency_unit

def split_bill(total, parts, currency="EUR"):
    if isinstance(parts, bool) or not isinstance(parts, int) or parts <= 0:
        raise ValueError("parts must be a positive integer")
    unit = currency_unit(currency)
    cents = int(round_money(total, currency) / unit)
    sign = -1 if cents < 0 else 1
    base, extra = divmod(abs(cents), parts)
    return [Decimal(sign * (base + (1 if i < extra else 0))) * unit for i in range(parts)]
