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

UNITS = {"EUR": 2, "USD": 2, "JPY": 0, "KWD": 3}

def currency_unit(currency):
    if currency not in UNITS:
        raise ValueError("Unknown currency")
    return Decimal(1).scaleb(-UNITS[currency])

def round_money(value, currency="EUR"):
    unit = currency_unit(currency)
    amount = parse_amount(value).quantize(unit, rounding=ROUND_HALF_UP)
    return Decimal(0).quantize(unit) if amount == 0 else amount
