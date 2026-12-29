import threading

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.RLock()

    def open(self, account, initial=0):
        with self._lock:
            validate_amount(initial, allow_zero=True)
            if account is None or account in self._store.balances:
                raise ValueError("Invalid account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)], "open")

    def transfer(self, source, target, amount, key):
        with self._lock:
            payload = (source, target, amount)
            existing = self._existing("transfer", payload, key)
            if existing is not None:
                return existing
            entry_id = self._apply_transfers([payload], "transfer")
            self._store.requests[key] = ("transfer", payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        with self._lock:
            payload = tuple(self._as_transfer(item) for item in transfers)
            existing = self._existing("batch", payload, key)
            if existing is not None:
                return existing
            if not payload:
                raise ValueError("Empty batch")
            entry_id = self._apply_transfers(payload, "batch")
            self._store.requests[key] = ("batch", payload, entry_id)
            return entry_id

    def reverse(self, entry_id, key):
        with self._lock:
            payload = entry_id
            existing = self._existing("reverse", payload, key)
            if existing is not None:
                return existing
            transfers = self._reversal_transfers(entry_id)
            new_id = self._apply_transfers(transfers, "reversal")
            self._store.requests[key] = ("reverse", payload, new_id)
            self._store.reversed.add(entry_id)
            return new_id

    def balance(self, account):
        with self._lock:
            if account is None:
                raise KeyError(None)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return {
                account: balance
                for account, balance in self._store.balances.items()
                if account is not None
            }

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def _existing(self, operation, payload, key):
        if key not in self._store.requests:
            return None
        prev_op, prev_payload, entry_id = self._store.requests[key]
        if prev_op != operation or prev_payload != payload:
            raise ValueError("Idempotency key reused")
        return entry_id

    @staticmethod
    def _as_transfer(item):
        source, target, amount = item
        return (source, target, amount)

    def _reversal_transfers(self, entry_id):
        if isinstance(entry_id, bool) or not isinstance(entry_id, int):
            raise ValueError("Unknown entry")
        index = entry_id - 1
        if index < 0 or index >= len(self._store.entries):
            raise ValueError("Unknown entry")
        kind = self._store.kinds[index]
        if kind not in ("transfer", "batch") or entry_id in self._store.reversed:
            raise ValueError("Entry cannot be reversed")
        postings = self._store.entries[index]["postings"]
        original = []
        for i in range(0, len(postings), 2):
            source, delta_s = postings[i]
            target, delta_t = postings[i + 1]
            original.append((source, target, delta_t if delta_t > 0 else -delta_s))
        return [(target, source, amount) for source, target, amount in reversed(original)]

    def _apply_transfers(self, transfers, kind):
        working = dict(self._store.balances)
        postings = []
        for source, target, amount in transfers:
            validate_amount(amount)
            if source not in working:
                raise KeyError(source)
            if target not in working:
                raise KeyError(target)
            if source == target:
                raise ValueError("Identical accounts")
            if working[source] < amount:
                raise ValueError("Insufficient funds")
            working[source] -= amount
            working[target] += amount
            postings.append((source, -amount))
            postings.append((target, amount))
        self._store.balances.update(working)
        return self._store.append(postings, kind)
