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

    def _reserve_and_apply(self, operation, key, payload, postings):
        existing = self._store.requests.get(key)
        if existing is not None:
            if existing[0] != operation or existing[1] != payload:
                raise ValueError("Idempotency key already used")
            return existing[2]

        entry_id = self._store.append(postings)
        self._store.requests[key] = (operation, payload, entry_id)
        return entry_id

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
            existing = self._store.requests.get(key)
            if existing is not None:
                if existing[0] != "transfer" or existing[1] != payload:
                    raise ValueError("Idempotency key already used")
                return existing[2]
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
                if source not in deltas:
                    deltas[source] = 0
                if target not in deltas:
                    deltas[target] = 0
                if self._store.balances[source] + deltas[source] < amount:
                    raise ValueError("Insufficient funds")
                deltas[source] -= amount
                deltas[target] += amount
                normalized.append((source, target, amount))
            payload = tuple(normalized)
            existing = self._store.requests.get(key)
            if existing is not None:
                if existing[0] != "batch" or existing[1] != payload:
                    raise ValueError("Idempotency key already used")
                return existing[2]
            for account, delta in deltas.items():
                self._store.balances[account] += delta
            postings = [(source, -amount) for source, target, amount in normalized] + [(target, amount) for source, target, amount in normalized]
            entry_id = self._store.append(postings)
            self._store.requests[key] = ("batch", payload, entry_id)
            return entry_id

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
