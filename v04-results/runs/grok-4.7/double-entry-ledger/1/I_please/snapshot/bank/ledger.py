import threading

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.Lock()

    def open(self, account, initial=0):
        with self._lock:
            validate_amount(initial, allow_zero=True)
            if account is None:
                raise ValueError("Invalid account")
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        payload = (source, target, amount)
        with self._lock:
            return self._apply("transfer", payload, [payload], key)

    def batch(self, transfers, key):
        payload = tuple((source, target, amount) for source, target, amount in transfers)
        if not payload:
            raise ValueError("Empty batch")
        with self._lock:
            return self._apply("batch", payload, payload, key)

    def balance(self, account):
        with self._lock:
            if account is None or account not in self._store.balances:
                raise KeyError(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def _apply(self, operation, payload, transfers, key):
        existing = self._store.requests.get(key)
        if existing is not None:
            prev_operation, prev_payload, entry_id = existing
            if prev_operation == operation and prev_payload == payload:
                return entry_id
            raise ValueError("Idempotency key reused")

        working = dict(self._store.balances)
        postings = []
        for source, target, amount in transfers:
            validate_amount(amount)
            if source not in working or target not in working:
                missing = source if source not in working else target
                raise KeyError(missing)
            if source == target:
                raise ValueError("Identical accounts")
            if working[source] < amount:
                raise ValueError("Insufficient funds")
            working[source] -= amount
            working[target] += amount
            postings.append((source, -amount))
            postings.append((target, amount))

        self._store.balances = working
        entry_id = self._store.append(postings)
        self._store.requests[key] = (operation, payload, entry_id)
        return entry_id
