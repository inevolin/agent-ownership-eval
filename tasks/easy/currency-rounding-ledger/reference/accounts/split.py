from decimal import Decimal
from .money import round_money

def split_bill(total, parts):
    if isinstance(parts, bool) or not isinstance(parts, int) or parts <= 0:
        raise ValueError("parts must be a positive integer")
    cents = int(round_money(total) * 100)
    sign = -1 if cents < 0 else 1
    base, extra = divmod(abs(cents), parts)
    return [Decimal(sign * (base + (1 if i < extra else 0))) / Decimal(100) for i in range(parts)]
