from .models import validate_amount, copy_entry
from .storage import Storage

class Ledger:
    def __init__(self):
        self._store = Storage()

    def open(self, account, initial=0):
        self._store.balances[account] = initial
        self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        validate_amount(amount)
        if self._store.balances[source] < amount:
            raise ValueError("Insufficient funds")
        self._store.balances[source] -= amount
        self._store.balances[target] += amount
        return self._store.append([(source, -amount), (target, amount)])

    def batch(self, transfers, key):
        result = None
        for source, target, amount in transfers:
            result = self.transfer(source, target, amount, key)
        return result

    def balance(self, account):
        return self._store.balances[account]

    def snapshot(self):
        return dict(self._store.balances)

    def journal(self):
        return [copy_entry(entry) for entry in self._store.entries]
