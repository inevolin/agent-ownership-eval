from threading import RLock

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    """Thread-safe double-entry ledger with idempotent writes."""

    def __init__(self):
        self._store = Storage()
        self._lock = RLock()

    def _check_account_exists(self, account):
        if account not in self._store.balances:
            raise KeyError(account)

    def _check_entry_exists(self, entry_id):
        if not isinstance(entry_id, int) or isinstance(entry_id, bool) or entry_id < 1 or entry_id > len(self._store.entries):
            raise ValueError("Unknown entry id")
        return self._store.entries[entry_id - 1]

    def _request_entry(self, operation, key, payload):
        existing = self._store.requests.get(key)
        if existing is not None:
            if existing[0] != operation or existing[1] != payload:
                raise ValueError("Idempotency key already used")
            return existing[2]
        return None

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        with self._lock:
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            postings = [(account, initial), (None, -initial)]
            entry_id = self._store.append(postings)
            self._store.balances[account] = initial
            return entry_id

    def transfer(self, source, target, amount, key):
        validate_amount(amount)
        with self._lock:
            self._check_account_exists(source)
            self._check_account_exists(target)
            if source == target:
                raise ValueError("Source and target must differ")
            payload = (source, target, amount)
            existing = self._request_entry("transfer", key, payload)
            if existing is not None:
                return existing
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append([(source, -amount), (target, amount)])
            self._store.requests[key] = ("transfer", payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        with self._lock:
            transfers = list(transfers)
            if not transfers:
                raise ValueError("Empty batch")
            normalized = []
            deltas = {}
            for source, target, amount in transfers:
                validate_amount(amount)
                self._check_account_exists(source)
                self._check_account_exists(target)
                if source == target:
                    raise ValueError("Source and target must differ")
                deltas.setdefault(source, 0)
                deltas.setdefault(target, 0)
                if self._store.balances[source] + deltas[source] < amount:
                    raise ValueError("Insufficient funds")
                deltas[source] -= amount
                deltas[target] += amount
                normalized.append((source, target, amount))
            payload = tuple(normalized)
            existing = self._request_entry("batch", key, payload)
            if existing is not None:
                return existing
            for account, delta in deltas.items():
                self._store.balances[account] += delta
            postings = [(source, -amount) for source, target, amount in normalized] + [
                (target, amount) for source, target, amount in normalized
            ]
            entry_id = self._store.append(postings)
            self._store.requests[key] = ("batch", payload, entry_id)
            return entry_id

    def reverse(self, entry_id, key):
        with self._lock:
            original = self._check_entry_exists(entry_id)
            original_postings = original["postings"]
            if len(original_postings) == 2 and original_postings[0][0] is not None and original_postings[1][0] is None:
                raise ValueError("Opening entries cannot be reversed")
            if original["id"] in {entry[2] for entry in self._store.requests.values() if entry[0] == "reverse"}:
                raise ValueError("Entry already reversed")
            payload = entry_id
            existing = self._request_entry("reverse", key, payload)
            if existing is not None:
                return existing
            postings = []
            deltas = {}
            for account, delta in reversed(original_postings):
                if account is None:
                    continue
                postings.append((account, -delta))
                deltas[account] = deltas.get(account, 0) - delta
            for account, delta in deltas.items():
                if self._store.balances.get(account, 0) + delta < 0:
                    raise ValueError("Insufficient funds")
            for account, delta in deltas.items():
                self._store.balances[account] += delta
            entry_id_new = self._store.append(postings)
            self._store.requests[key] = ("reverse", payload, entry_id_new)
            return entry_id_new

    def balance(self, account):
        with self._lock:
            self._check_account_exists(account)
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]
