from decimal import Decimal
from .money import parse_amount, round_money, currency_unit, UNITS

class Ledger:
    def __init__(self, currency="EUR"):
        currency_unit(currency)
        self.currency = currency
        self.entries = []

    def add(self, value):
        self.entries.append(parse_amount(value))

    def total(self):
        return round_money(sum(self.entries, Decimal("0")), self.currency)

    def export(self):
        return format(self.total(), f".{UNITS[self.currency]}f")
