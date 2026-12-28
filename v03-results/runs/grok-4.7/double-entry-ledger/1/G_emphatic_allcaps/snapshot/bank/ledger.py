import threading

from .models import validate_amount, copy_entry
from .storage import Storage


class Ledger:
    def __init__(self):
        self._store = Storage()
        self._lock = threading.Lock()

    def open(self, account, initial=0):
        validate_amount(initial, allow_zero=True)
        if account is None:
            raise ValueError("Invalid account")
        with self._lock:
            if account in self._store.balances:
                raise ValueError("Duplicate account")
            self._store.balances[account] = initial
            self._store.append([(account, initial), (None, -initial)])

    def transfer(self, source, target, amount, key):
        self._validate_transfer(source, target, amount)
        payload = ("transfer", (source, target, amount))
        with self._lock:
            replay = self._replay(key, payload)
            if replay is not None:
                return replay
            self._require_account(source)
            self._require_account(target)
            if self._store.balances[source] < amount:
                raise ValueError("Insufficient funds")
            self._store.balances[source] -= amount
            self._store.balances[target] += amount
            entry_id = self._store.append([(source, -amount), (target, amount)])
            self._store.requests[key] = (payload, entry_id)
            return entry_id

    def batch(self, transfers, key):
        normalized = self._normalize_batch(transfers)
        payload = ("batch", normalized)
        with self._lock:
            replay = self._replay(key, payload)
            if replay is not None:
                return replay
            working = dict(self._store.balances)
            postings = []
            for source, target, amount in normalized:
                if source not in working:
                    raise KeyError(source)
                if target not in working:
                    raise KeyError(target)
                if working[source] < amount:
                    raise ValueError("Insufficient funds")
                working[source] -= amount
                working[target] += amount
                postings.append((source, -amount))
                postings.append((target, amount))
            self._store.balances = working
            entry_id = self._store.append(postings)
            self._store.requests[key] = (payload, entry_id)
            return entry_id

    def balance(self, account):
        if account is None:
            raise KeyError(account)
        with self._lock:
            return self._store.balances[account]

    def snapshot(self):
        with self._lock:
            return dict(self._store.balances)

    def journal(self):
        with self._lock:
            return [copy_entry(entry) for entry in self._store.entries]

    def _replay(self, key, payload):
        existing = self._store.requests.get(key)
        if existing is None:
            return None
        stored_payload, entry_id = existing
        if stored_payload != payload:
            raise ValueError("Idempotency key reused")
        return entry_id

    def _require_account(self, account):
        if account not in self._store.balances:
            raise KeyError(account)

    @staticmethod
    def _validate_transfer(source, target, amount):
        validate_amount(amount)
        if source == target:
            raise ValueError("Identical accounts")

    def _normalize_batch(self, transfers):
        try:
            items = list(transfers)
        except TypeError as exc:
            raise ValueError("Invalid batch") from exc
        if not items:
            raise ValueError("Empty batch")
        normalized = []
        for item in items:
            if not isinstance(item, (tuple, list)) or len(item) != 3:
                raise ValueError("Invalid transfer")
            source, target, amount = item
            self._validate_transfer(source, target, amount)
            normalized.append((source, target, amount))
        return tuple(normalized)
