from threading import RLock

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = RLock()

    def _record_request(self, key, op, payload, entry_id):
        existing = self._store.requests.get(key)
        if existing is not None:
            if existing[0] != op or existing[1] != payload:
                raise ValueError("Idempotency key reuse")
            return existing[2]
        self._store.requests[key] = (op, payload, entry_id)
        return entry_id

    def _reverse_postings(self, postings):
        reversed_postings = []
        for account, delta in reversed(postings):
            reversed_postings.append((account, -delta))
        return reversed_postings

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        with self._lock:
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            return self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        validate_amount(amount)
        payload = (source, target, amount)
        with self._lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                if existing[0] != "transfer" or existing[1] != payload:
                    raise ValueError("Idempotency key reuse")
                return existing[2]
            if source == target:
                raise ValueError("Source and target must differ")
            if source not in self._store.balances or target not in self._store.balances:
                raise KeyError("Unknown account")
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append([(source, -amount), (target, amount)])
            self._store.requests[key] = ("transfer", payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        transfers = tuple(tuple(t) for t in transfers)
        if not transfers:
            raise ValueError("Empty batch")
        with self._lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                if existing[0] != "batch" or existing[1] != transfers:
                    raise ValueError("Idempotency key reuse")
                return existing[2]
            balances = dict(self._store.balances)
            postings = []
            for source, target, amount in transfers:
                validate_amount(amount)
                if source == target:
                    raise ValueError("Source and target must differ")
                if source not in balances or target not in balances:
                    raise KeyError("Unknown account")
                if balances[source] < amount:
                    raise ValueError("Insufficient funds")
                balances[source] -= amount
                balances[target] += amount
                postings.append((source, -amount))
                postings.append((target, amount))
            self._store.balances = balances
            entry_id = self._store.append(postings)
            self._store.requests[key] = ("batch", transfers, entry_id)
            return entry_id

    def reverse(self, entry_id, key):
        with self._lock:
            existing = self._store.requests.get(key)
            if existing is not None:
                if existing[0] != "reverse" or existing[1] != entry_id:
                    raise ValueError("Idempotency key reuse")
                return existing[2]
            if not isinstance(entry_id, int) or entry_id < 1 or entry_id > len(self._store.entries):
                raise ValueError("Unknown entry")
            original = self._store.entries[entry_id - 1]
            if any(account is None for account, _ in original["postings"]):
                raise ValueError("Cannot reverse opening entry")
            if any(entry.get("reversal_of") == entry_id for entry in self._store.entries):
                raise ValueError("Entry already reversed")
            reversed_postings = self._reverse_postings(original["postings"])
            balances = dict(self._store.balances)
            for account, delta in reversed_postings:
                if account is not None:
                    if delta < 0 and balances.get(account, 0) < -delta:
                        raise ValueError("Insufficient funds")
                    balances[account] = balances.get(account, 0) + delta
            self._store.balances = balances
            entry = {"id": len(self._store.entries) + 1, "postings": list(reversed_postings), "reversal_of": entry_id}
            self._store.entries.append(entry)
            self._store.requests[key] = ("reverse", entry_id, entry["id"])
            return entry["id"]

    def balance(self, account):
        with self._lock:
            if account not in self._store.balances:
                raise KeyError("Unknown account")
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
