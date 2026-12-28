from threading import RLock
from .models import validate_amount, copy_entry
from .storage import Storage

class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = RLock()

    def open(self, account, initial=0):
        with self._lock:
            validate_amount(initial, allow_zero=True)
            if account is None or account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        with self._lock:
            if key in self._store.requests:
                op, payload, eid = self._store.requests[key]
                if op == "transfer" and payload == (source, target, amount):
                    return eid
                raise ValueError("Idempotency key reuse")
            validate_amount(amount)
            if source == target:
                raise ValueError("Identical source and target")
            if source not in self._store.balances or target not in self._store.balances:
                raise KeyError(source if source not in self._store.balances else target)
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            eid = self._store.append([(source, -amount), (target, amount)])
            self._store.requests[key] = ("transfer", (source, target, amount), eid)
            return eid

    def batch(self, transfers, key):
        with self._lock:
            if not transfers:
                raise ValueError("Empty batch")
            if key in self._store.requests:
                op, payload, eid = self._store.requests[key]
                if op == "batch" and payload == transfers:
                    return eid
                raise ValueError("Idempotency key reuse")
            temp_balances = dict(self._store.balances)
            postings = []
            for source, target, amount in transfers:
                validate_amount(amount)
                if source == target:
                    raise ValueError("Identical source and target")
                if source not in temp_balances or target not in temp_balances:
                    raise KeyError(source if source not in temp_balances else target)
                if temp_balances[source] < amount:
                    raise ValueError("Insufficient funds")
                temp_balances[source] -= amount
                temp_balances[target] += amount
                postings.extend([(source, -amount), (target, amount)])
            for account in temp_balances:
                self._store.balances[account] = temp_balances[account]
            eid = self._store.append(postings)
            self._store.requests[key] = ("batch", list(transfers), eid)
            return eid

    def balance(self, account):
        with self._lock:
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
