from decimal import Decimal
from .money import parse_amount, round_money

class Ledger:
    def __init__(self):
        self.entries = []

    def add(self, value):
        self.entries.append(parse_amount(value))

    def total(self):
        return round_money(sum(self.entries, Decimal("0")))

    def export(self):
        return format(self.total(), ".2f")
