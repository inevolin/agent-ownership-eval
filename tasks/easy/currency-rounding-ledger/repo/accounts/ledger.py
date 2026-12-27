from .money import parse_amount, round_money

class Ledger:
    def __init__(self):
        self.entries = []

    def add(self, value):
        self.entries.append(round_money(parse_amount(value)))

    def total(self):
        return round(sum(self.entries), 2)

    def export(self):
        return str(self.total())
