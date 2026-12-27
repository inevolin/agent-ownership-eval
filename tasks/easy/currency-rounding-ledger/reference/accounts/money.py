from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CENT = Decimal("0.01")

def parse_amount(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError("Amount must be a decimal string, integer, or Decimal")
    try:
        amount = Decimal(value)
    except (InvalidOperation, ValueError):
        raise ValueError("Invalid amount") from None
    if not amount.is_finite():
        raise ValueError("Amount must be finite")
    return amount

def round_money(value):
    amount = parse_amount(value).quantize(CENT, rounding=ROUND_HALF_UP)
    return Decimal("0.00") if amount == 0 else amount
